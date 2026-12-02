package indexer

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"time"

	"ase/analyze"
	"ase/ir"
	"ase/lexer"
	"ase/parsers"
	"ase/store"
)

type IndexOptions struct {
	Roots       []string
	RootsFile   string
	DBPath      string
	Workers     int
	Incremental bool
	IncludeDeps bool
}

type IndexSummary struct {
	DBPath                string         `json:"db_path"`
	FilesIndexed          int            `json:"files_indexed"`
	FilesSkippedUnchanged int            `json:"files_skipped_unchanged"`
	FilesDeleted          int            `json:"files_deleted"`
	TotalLines            int            `json:"total_lines"`
	Languages             map[string]int `json:"languages"`
	Symbols               int            `json:"symbols"`
	Edges                 int            `json:"edges"`
	StateFlows            int            `json:"state_flows"`
	Guards                int            `json:"guards"`
	StorageSlots          int            `json:"storage_slots"`
	RecoveryPaths         int            `json:"recovery_paths"`
	Seams                 int            `json:"seams"`
	ElapsedMs             int64          `json:"elapsed_ms"`
	PeakRSSKB             int64          `json:"peak_rss_kb"`
}

type fileJob struct {
	repo     string
	rootPath string
	relPath  string
	absPath  string
	byteSize int64
	mtimeNs  int64
	oldID    int64 // non-zero if replacing modified file in incremental mode
}

func LoadRootsFromFile(path string) ([]string, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	var roots []string
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := strings.TrimSpace(sc.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		roots = append(roots, line)
	}
	return roots, sc.Err()
}

func shouldSkipDir(name string, includeDeps bool) bool {
	switch name {
	case ".git", ".yarn", "node_modules", "target", "dist", "out", "cache", "artifacts",
		"build", ".venv", "venv", "__pycache__", "typechain-types", ".next", ".turbo":
		return true
	}
	if strings.HasPrefix(name, "out-") || strings.HasPrefix(name, "cache_") {
		return true
	}
	if !includeDeps && (name == "lib" || name == "_deps") {
		return true
	}
	return false
}

// RunIndex executes parallel polyglot indexing and global semantic analysis.
func RunIndex(opts IndexOptions) (*IndexSummary, error) {
	start := time.Now()
	allRoots := append([]string(nil), opts.Roots...)
	if opts.RootsFile != "" {
		rf, err := LoadRootsFromFile(opts.RootsFile)
		if err != nil {
			return nil, fmt.Errorf("read roots-file: %w", err)
		}
		allRoots = append(allRoots, rf...)
	}
	if len(allRoots) == 0 {
		return nil, fmt.Errorf("no roots specified")
	}

	// Normalize roots
	var cleanRoots []string
	for _, r := range allRoots {
		abs, err := filepath.Abs(r)
		if err != nil {
			return nil, err
		}
		cleanRoots = append(cleanRoots, abs)
	}

	db, err := store.Open(opts.DBPath, false)
	if err != nil {
		return nil, err
	}
	defer db.Close()

	if err := db.InitSchema(); err != nil {
		return nil, err
	}

	var existing map[string]store.ExistingFileRecord
	if opts.Incremental {
		existing, err = db.LoadExistingFiles()
		if err != nil {
			return nil, err
		}
	} else {
		if err := db.ResetAllData(); err != nil {
			return nil, err
		}
		existing = make(map[string]store.ExistingFileRecord)
	}

	workers := opts.Workers
	if workers <= 0 {
		workers = runtime.NumCPU()
		if workers < 2 {
			workers = 2
		}
	}

	// Walk all roots
	var jobs []fileJob
	seenAbs := make(map[string]bool)
	skippedUnchanged := 0
	var toDeleteIDs []int64

	for _, root := range cleanRoots {
		info, err := os.Stat(root)
		if err != nil {
			return nil, fmt.Errorf("stat root %s: %w", root, err)
		}
		repoName := filepath.Base(root)
		if !info.IsDir() {
			repoName = filepath.Base(filepath.Dir(root))
			lang, _ := parsers.ClassifyFile(root, nil)
			if lang != "" {
				seenAbs[root] = true
				var oldID int64
				if opts.Incremental {
					if rec, ok := existing[root]; ok {
						if rec.ByteSize == info.Size() && rec.MTimeNs == info.ModTime().UnixNano() {
							skippedUnchanged++
							continue
						}
						if sha, err := fileSHA256(root); err == nil && sha == rec.SHA256 {
							skippedUnchanged++
							continue
						}
						oldID = rec.FileID
					}
				}
				jobs = append(jobs, fileJob{
					repo:     repoName,
					rootPath: filepath.Dir(root),
					relPath:  filepath.Base(root),
					absPath:  root,
					byteSize: info.Size(),
					mtimeNs:  info.ModTime().UnixNano(),
					oldID:    oldID,
				})
			}
			continue
		}

		err = filepath.WalkDir(root, func(p string, d fs.DirEntry, walkErr error) error {
			if walkErr != nil {
				return nil
			}
			if d.IsDir() {
				if p != root && shouldSkipDir(d.Name(), opts.IncludeDeps) {
					return filepath.SkipDir
				}
				return nil
			}
			if d.Type()&fs.ModeSymlink != 0 {
				return nil
			}
			// Quick extension pre-filter without reading content unless .json
			ext := strings.ToLower(filepath.Ext(d.Name()))
			if ext == "" {
				return nil
			}
			if ext != ".json" {
				if lang, _ := parsers.ClassifyFile(p, nil); lang == "" {
					return nil
				}
			}
			fi, err := d.Info()
			if err != nil || fi.Size() > 8*1024*1024 {
				return nil
			}
			seenAbs[p] = true
			rel, _ := filepath.Rel(root, p)

			var oldID int64
			if opts.Incremental {
				if rec, ok := existing[p]; ok {
					if rec.ByteSize == fi.Size() && rec.MTimeNs == fi.ModTime().UnixNano() {
						skippedUnchanged++
						return nil
					}
					if sha, err := fileSHA256(p); err == nil && sha == rec.SHA256 {
						skippedUnchanged++
						return nil
					}
					oldID = rec.FileID
				}
			}

			jobs = append(jobs, fileJob{
				repo:     repoName,
				rootPath: root,
				relPath:  filepath.ToSlash(rel),
				absPath:  p,
				byteSize: fi.Size(),
				mtimeNs:  fi.ModTime().UnixNano(),
				oldID:    oldID,
			})
			return nil
		})
		if err != nil {
			return nil, fmt.Errorf("walk %s: %w", root, err)
		}
	}

	// In incremental mode, prune deleted files whose paths fall under the indexed roots
	if opts.Incremental {
		for abs, rec := range existing {
			if seenAbs[abs] {
				continue
			}
			for _, root := range cleanRoots {
				if abs == root || strings.HasPrefix(abs, root+string(filepath.Separator)) {
					toDeleteIDs = append(toDeleteIDs, rec.FileID)
					break
				}
			}
		}
	}

	// Delete modified/removed files before writing new versions
	hasReplacements := false
	for _, j := range jobs {
		if j.oldID > 0 {
			hasReplacements = true
			break
		}
	}
	if len(toDeleteIDs) > 0 || hasReplacements {
		if err := db.Exec(`BEGIN IMMEDIATE`); err != nil {
			return nil, err
		}
		for _, id := range toDeleteIDs {
			_ = db.DeleteFileCascade(id)
		}
		for _, j := range jobs {
			if j.oldID > 0 {
				_ = db.DeleteFileCascade(j.oldID)
			}
		}
		if err := db.Exec(`COMMIT`); err != nil {
			return nil, err
		}
	}

	filesWritten := 0
	if len(jobs) > 0 {
		// Parallel worker pool -> bounded channel (cap 256) -> single writer goroutine
		jobCh := make(chan fileJob, 256)
		resCh := make(chan *ir.FileIR, 256)

		var wg sync.WaitGroup
		for w := 0; w < workers; w++ {
			wg.Add(1)
			go func() {
				defer wg.Done()
				nowStr := time.Now().UTC().Format(time.RFC3339)
				for j := range jobCh {
					src, err := os.ReadFile(j.absPath)
					if err != nil {
						continue
					}
					lang, vm := parsers.ClassifyFile(j.absPath, src)
					if lang == "" {
						continue
					}
					sum := sha256.Sum256(src)
					meta := ir.FileMeta{
						Repo:      j.repo,
						RootPath:  j.rootPath,
						RelPath:   j.relPath,
						AbsPath:   j.absPath,
						Language:  lang,
						VMFamily:  vm,
						LOC:       lexer.CountLOC(src),
						ByteSize:  j.byteSize,
						SHA256:    hex.EncodeToString(sum[:]),
						MTimeNs:   j.mtimeNs,
						IndexedAt: nowStr,
					}
					fir := parsers.ParseFile(meta, src)
					if fir != nil && !fir.Skipped {
						resCh <- fir
					}
				}
			}()
		}

		// Single writer goroutine
		var writerErr error
		writerDone := make(chan struct{})
		go func() {
			defer close(writerDone)
			wb, err := store.NewWriterBatch(db)
			if err != nil {
				writerErr = err
				for range resCh {
				}
				return
			}
			defer wb.Close()

			inBatch := 0
			for fir := range resCh {
				if err := wb.WriteFileIR(fir); err != nil {
					if writerErr == nil {
						writerErr = err
					}
					continue
				}
				filesWritten++
				inBatch++
				if inBatch >= 1000 {
					if err := wb.Commit(); err != nil && writerErr == nil {
						writerErr = err
					}
					inBatch = 0
				}
			}
			if err := wb.Commit(); err != nil && writerErr == nil {
				writerErr = err
			}
		}()

		for _, j := range jobs {
			jobCh <- j
		}
		close(jobCh)
		wg.Wait()
		close(resCh)
		<-writerDone

		if writerErr != nil {
			return nil, writerErr
		}
	}

	// 0-change --incremental early exit: skip global re-linking/storage/recovery/seams/FTS rebuild
	if opts.Incremental && filesWritten == 0 && len(toDeleteIDs) == 0 {
		if stats, err := db.QueryStatsIfSnapshot(opts.DBPath); err == nil && stats != nil {
			return &IndexSummary{
				DBPath:                opts.DBPath,
				FilesIndexed:          0,
				FilesSkippedUnchanged: skippedUnchanged,
				FilesDeleted:          0,
				TotalLines:            stats.TotalLOC,
				Languages:             stats.Languages,
				Symbols:               stats.SymbolsCount,
				Edges:                 stats.EdgesCount,
				StateFlows:            stats.StateFlowsCount,
				Guards:                stats.GuardsCount,
				StorageSlots:          stats.StorageCount,
				RecoveryPaths:         stats.RecoveryCount,
				Seams:                 stats.SeamsCount,
				ElapsedMs:             time.Since(start).Milliseconds(),
				PeakRSSKB:             store.ReadPeakRSSKB(),
			}, nil
		}
	}

	// Global semantic passes & FTS5 rebuild
	if _, err := analyze.ResolveGlobalCallGraph(db); err != nil {
		return nil, fmt.Errorf("callgraph resolution: %w", err)
	}
	if _, err := analyze.PropagateAuthGuards(db); err != nil {
		return nil, fmt.Errorf("guard propagation: %w", err)
	}
	if _, err := analyze.AnalyzeGlobalStorage(db); err != nil {
		return nil, fmt.Errorf("storage analysis: %w", err)
	}
	if _, err := analyze.AnalyzeRecoveryPaths(db); err != nil {
		return nil, fmt.Errorf("recovery analysis: %w", err)
	}
	if _, err := analyze.ResolveSeams(db); err != nil {
		return nil, fmt.Errorf("seam linking: %w", err)
	}
	if err := db.RebuildFTS(); err != nil {
		return nil, fmt.Errorf("fts rebuild: %w", err)
	}
	_ = db.SetMeta("last_indexed_at", time.Now().UTC().Format(time.RFC3339))

	stats, err := db.ComputeAndSaveStats(opts.DBPath)
	if err != nil {
		return nil, err
	}

	return &IndexSummary{
		DBPath:                opts.DBPath,
		FilesIndexed:          filesWritten,
		FilesSkippedUnchanged: skippedUnchanged,
		FilesDeleted:          len(toDeleteIDs),
		TotalLines:            stats.TotalLOC,
		Languages:             stats.Languages,
		Symbols:               stats.SymbolsCount,
		Edges:                 stats.EdgesCount,
		StateFlows:            stats.StateFlowsCount,
		Guards:                stats.GuardsCount,
		StorageSlots:          stats.StorageCount,
		RecoveryPaths:         stats.RecoveryCount,
		Seams:                 stats.SeamsCount,
		ElapsedMs:             time.Since(start).Milliseconds(),
		PeakRSSKB:             store.ReadPeakRSSKB(),
	}, nil
}

func fileSHA256(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}
