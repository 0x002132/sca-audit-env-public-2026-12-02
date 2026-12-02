package store

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

// SymbolRecord is the JSON-serializable symbol view returned by queries.
type SymbolRecord struct {
	SymbolID               int64    `json:"symbol_id"`
	FQN                    string   `json:"fqn"`
	Name                   string   `json:"name"`
	Kind                   string   `json:"kind"`
	Language               string   `json:"language"`
	VMFamily               string   `json:"vm_family"`
	Repo                   string   `json:"repo"`
	FileID                 int64    `json:"file_id"`
	RelPath                string   `json:"rel_path"`
	AbsPath                string   `json:"abs_path"`
	ParentName             string   `json:"parent_name"`
	Visibility             string   `json:"visibility"`
	Signature              string   `json:"signature"`
	Decorators             []string `json:"decorators"`
	Bases                  []string `json:"bases"`
	StartLine              int      `json:"start_line"`
	EndLine                int      `json:"end_line"`
	IsEntrypoint           bool     `json:"is_entrypoint"`
	IsUnprivilegedCallable bool     `json:"is_unprivileged_callable"`
}

type HopNode struct {
	Hop                    int      `json:"hop"`
	SymbolID               int64    `json:"symbol_id"`
	FQN                    string   `json:"fqn"`
	Name                   string   `json:"name"`
	Kind                   string   `json:"kind"`
	Repo                   string   `json:"repo"`
	RelPath                string   `json:"rel_path"`
	Line                   int      `json:"line"`
	EdgeKind               string   `json:"edge_kind"`
	ResolutionStatus       string   `json:"resolution_status"`
	IsEntrypoint           bool     `json:"is_entrypoint"`
	IsUnprivilegedCallable bool     `json:"is_unprivileged_callable"`
	IsInTryCatch           bool     `json:"is_in_try_catch"`
	Path                   []string `json:"path"`
}

type UnresolvedEdge struct {
	SrcSymbolID      int64  `json:"src_symbol_id"`
	SrcFQN           string `json:"src_fqn"`
	DstName          string `json:"dst_name"`
	DstQualifier     string `json:"dst_qualifier"`
	EdgeKind         string `json:"edge_kind"`
	ResolutionStatus string `json:"resolution_status"`
	Line             int    `json:"line"`
	CallExpr         string `json:"call_expr"`
	IsInTryCatch     bool   `json:"is_in_try_catch"`
}

type CallgraphResult struct {
	RootSymbols           []SymbolRecord   `json:"root_symbols"`
	Callers               []HopNode        `json:"callers"`
	Callees               []HopNode        `json:"callees"`
	Entrypoints           []SymbolRecord   `json:"entrypoints"`
	UnprivilegedReachable bool             `json:"unprivileged_reachable"`
	UnresolvedEdges       []UnresolvedEdge `json:"unresolved_edges"`
	PeakRSSKB             int64            `json:"peak_rss_kb"`
}

type StateFlowRecord struct {
	FlowID        int64  `json:"flow_id"`
	FunctionFQN   string `json:"function_fqn"`
	FunctionName  string `json:"function_name"`
	Repo          string `json:"repo"`
	StateName     string `json:"state_name"`
	ContainerName string `json:"container_name"`
	OpKind        string `json:"op_kind"`
	ValueSource   string `json:"value_source"`
	ValueSink     string `json:"value_sink"`
	IsGuarded     bool   `json:"is_guarded"`
	GuardSummary  string `json:"guard_summary"`
	RelPath       string `json:"rel_path"`
	Line          int    `json:"line"`
	Snippet       string `json:"snippet"`
}

type GuardRecord struct {
	GuardID         int64  `json:"guard_id"`
	FunctionFQN     string `json:"function_fqn"`
	GuardKind       string `json:"guard_kind"`
	GuardName       string `json:"guard_name"`
	ConditionExpr   string `json:"condition_expr"`
	RoleOrAuthority string `json:"role_or_authority"`
	ErrorName       string `json:"error_name"`
	Line            int    `json:"line"`
}

type StorageSlotRecord struct {
	VarName            string `json:"var_name"`
	VarType            string `json:"var_type"`
	SlotIndex          int    `json:"slot_index"`
	ByteOffset         int    `json:"byte_offset"`
	ByteSize           int    `json:"byte_size"`
	IsPacked           bool   `json:"is_packed"`
	IsMappingOrDynamic bool   `json:"is_mapping_or_dynamic"`
	StorageNamespace   string `json:"storage_namespace"`
	CollisionWarning   string `json:"collision_warning,omitempty"`
	Line               int    `json:"line"`
}

type StorageLayoutGroup struct {
	ContractSymbolID int64               `json:"contract_symbol_id,omitempty"`
	ContractFQN      string              `json:"contract_fqn,omitempty"`
	FilePath         string              `json:"file_path,omitempty"`
	Contract         string              `json:"contract"`
	Language         string              `json:"language"`
	VMFamily         string              `json:"vm_family"`
	C3MRO            []string            `json:"c3_mro"`
	Slots            []StorageSlotRecord `json:"slots"`
	Collisions       []string            `json:"collisions"`
}

type StorageResult struct {
	Layouts   []StorageLayoutGroup `json:"layouts"`
	PeakRSSKB int64                `json:"peak_rss_kb"`
}

type RecoveryRecord struct {
	RecoveryID                 int64    `json:"recovery_id"`
	FunctionSymbolID           int64    `json:"function_symbol_id"`
	FQN                        string   `json:"fqn"`
	RecoveryKind               string   `json:"recovery_kind"`
	Authority                  string   `json:"authority"`
	DependsOnState             []string `json:"depends_on_state"`
	WritesState                []string `json:"writes_state"`
	BlockedWhenPaused          bool     `json:"blocked_when_paused"`
	IndependentOfCorruptedState bool     `json:"independent_of_corrupted_state"`
	RelPath                    string   `json:"rel_path"`
	Line                       int      `json:"line"`
}

type RecoveryResult struct {
	RecoveryPaths       []RecoveryRecord `json:"recovery_paths"`
	IndependentCount    int              `json:"independent_count"`
	StateDependentCount int              `json:"state_dependent_count"`
	PausedBlockedCount  int              `json:"paused_blocked_count"`
	PeakRSSKB           int64            `json:"peak_rss_kb"`
}

type SeamRecord struct {
	SeamID           int64          `json:"seam_id"`
	SeamKind         string         `json:"seam_kind"`
	ProducerSymbolID int64          `json:"producer_symbol_id,omitempty"`
	ProducerRepo     string         `json:"producer_repo"`
	ProducerLang     string         `json:"producer_lang"`
	ProducerVM       string         `json:"producer_vm"`
	ProducerName     string         `json:"producer_name"`
	ConsumerSymbolID int64          `json:"consumer_symbol_id,omitempty"`
	ConsumerRepo     string         `json:"consumer_repo"`
	ConsumerLang     string         `json:"consumer_lang"`
	ConsumerVM       string         `json:"consumer_vm"`
	ConsumerName     string         `json:"consumer_name"`
	SharedKey        string         `json:"shared_key"`
	Confidence       float64        `json:"confidence"`
	Evidence         map[string]any `json:"evidence"`
}

type SeamsResult struct {
	Seams     []SeamRecord   `json:"seams"`
	ByKind    map[string]int `json:"by_kind"`
	Total     int            `json:"total"`
	PeakRSSKB int64          `json:"peak_rss_kb"`
}

type CoupledWriterGroup struct {
	StateName       string   `json:"state_name"`
	Writers         []string `json:"writers"`
	GuardedWriters  []string `json:"guarded_writers"`
	UnguardedWriters []string `json:"unguarded_writers"`
	OpKinds         []string `json:"op_kinds"`
}

type StateflowResult struct {
	States           []string             `json:"states"`
	Transitions      []StateFlowRecord    `json:"transitions"`
	CoupledWriters   []CoupledWriterGroup `json:"coupled_writers"`
	ValueFlows       []StateFlowRecord    `json:"value_flows"`
	UnguardedWriters []StateFlowRecord    `json:"unguarded_writers"`
	PeakRSSKB        int64                `json:"peak_rss_kb"`
}

type SliceResult struct {
	Definition     *SymbolRecord        `json:"definition"`
	Matches        []SymbolRecord       `json:"matches,omitempty"`
	SourceExcerpt  string               `json:"source_excerpt"`
	Callers        []HopNode            `json:"callers"`
	Callees        []HopNode            `json:"callees"`
	StateFlows     []StateFlowRecord    `json:"state_flows"`
	Guards         []GuardRecord        `json:"guards"`
	RecoveryPaths  []RecoveryRecord     `json:"recovery_paths"`
	Seams          []SeamRecord         `json:"seams"`
	StorageContext []StorageLayoutGroup `json:"storage_context"`
	BudgetLines    int                  `json:"budget_lines"`
	OmittedItems   int                  `json:"omitted_items"`
	PeakRSSKB      int64                `json:"peak_rss_kb"`
}

type StatsResult struct {
	DBPath          string         `json:"db_path"`
	FilesCount      int            `json:"files_count"`
	TotalLOC        int            `json:"total_loc"`
	TotalBytes      int64          `json:"total_bytes"`
	Languages       map[string]int `json:"languages"`
	LanguageLOC     map[string]int `json:"language_loc"`
	Repos           map[string]int `json:"repos"`
	SymbolsCount    int            `json:"symbols_count"`
	EdgesCount      int            `json:"edges_count"`
	ResolvedEdges   int            `json:"resolved_edges"`
	StateFlowsCount int            `json:"state_flows_count"`
	GuardsCount     int            `json:"guards_count"`
	StorageCount    int            `json:"storage_slots_count"`
	RecoveryCount   int            `json:"recovery_paths_count"`
	SeamsCount      int            `json:"seams_count"`
	DBFileBytes     int64          `json:"db_file_bytes"`
	PeakRSSKB       int64          `json:"peak_rss_kb"`
}

// ReadPeakRSSKB reads VmHWM from /proc/self/status.
func ReadPeakRSSKB() int64 {
	f, err := os.Open("/proc/self/status")
	if err != nil {
		return 0
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := sc.Text()
		if strings.HasPrefix(line, "VmHWM:") || strings.HasPrefix(line, "VmRSS:") {
			fields := strings.Fields(line)
			if len(fields) >= 2 {
				if v, err := strconv.ParseInt(fields[1], 10, 64); err == nil && strings.HasPrefix(line, "VmHWM:") {
					return v
				}
			}
		}
	}
	return 0
}

func (d *DB) resolveSymbols(query, repo string) ([]SymbolRecord, error) {
	baseSel := `
SELECT s.symbol_id, s.fqn, s.name, s.kind, s.language, s.vm_family, s.repo, s.file_id,
       f.rel_path, f.abs_path, s.parent_name, s.visibility, s.signature, s.decorators_json,
       s.bases_json, s.start_line, s.end_line, s.is_entrypoint, s.is_unprivileged_callable
FROM symbols s
JOIN files f ON f.file_id = s.file_id
`
	scanRows := func(st *Stmt) ([]SymbolRecord, error) {
		out := []SymbolRecord{}
		for {
			ok, err := st.Step()
			if err != nil {
				return out, err
			}
			if !ok {
				break
			}
			var decs, bases []string
			_ = json.Unmarshal([]byte(st.ColText(13)), &decs)
			_ = json.Unmarshal([]byte(st.ColText(14)), &bases)
			if decs == nil {
				decs = []string{}
			}
			if bases == nil {
				bases = []string{}
			}
			out = append(out, SymbolRecord{
				SymbolID:               st.ColInt64(0),
				FQN:                    st.ColText(1),
				Name:                   st.ColText(2),
				Kind:                   st.ColText(3),
				Language:               st.ColText(4),
				VMFamily:               st.ColText(5),
				Repo:                   st.ColText(6),
				FileID:                 st.ColInt64(7),
				RelPath:                st.ColText(8),
				AbsPath:                st.ColText(9),
				ParentName:             st.ColText(10),
				Visibility:             st.ColText(11),
				Signature:              st.ColText(12),
				Decorators:             decs,
				Bases:                  bases,
				StartLine:              st.ColInt(15),
				EndLine:                st.ColInt(16),
				IsEntrypoint:           st.ColInt(17) != 0,
				IsUnprivilegedCallable: st.ColInt(18) != 0,
			})
		}
		return out, nil
	}

	// 1. Numeric symbol_id
	if id, err := strconv.ParseInt(query, 10, 64); err == nil && id > 0 {
		st, err := d.Prepare(baseSel + ` WHERE s.symbol_id = ?`)
		if err != nil {
			return nil, err
		}
		st.BindInt64(1, id)
		res, err := scanRows(st)
		_ = st.Finalize()
		return res, err
	}

	// 2. Exact FQN or exact name (prefer functions/contracts over state_var if multiple)
	q := baseSel + ` WHERE (s.fqn = ? OR s.name = ?)`
	if repo != "" {
		q += ` AND s.repo = ?`
	}
	q += ` ORDER BY CASE WHEN s.fqn = ? THEN 0 ELSE 1 END, CASE WHEN s.kind = 'function' THEN 0 ELSE 1 END, s.symbol_id ASC`
	st, err := d.Prepare(q)
	if err != nil {
		return nil, err
	}
	st.BindText(1, query)
	st.BindText(2, query)
	if repo != "" {
		st.BindText(3, repo)
		st.BindText(4, query)
	} else {
		st.BindText(3, query)
	}
	res, err := scanRows(st)
	_ = st.Finalize()
	if err != nil || len(res) > 0 {
		return res, err
	}

	// 3. FTS5 fallback
	ftsQuery := `"` + strings.ReplaceAll(query, `"`, `""`) + `"`
	fq := baseSel + ` JOIN symbols_fts fts ON fts.rowid = s.symbol_id WHERE symbols_fts MATCH ?`
	if repo != "" {
		fq += ` AND s.repo = ?`
	}
	fq += ` LIMIT 25`
	fst, err := d.Prepare(fq)
	if err != nil {
		return nil, err
	}
	fst.BindText(1, ftsQuery)
	if repo != "" {
		fst.BindText(2, repo)
	}
	res, err = scanRows(fst)
	_ = fst.Finalize()
	return res, err
}

type adjEdge struct {
	src, dst int64
	dstName  string
	dstQual  string
	kind     string
	status   string
	line     int
	expr     string
	tryCatch bool
}

func (d *DB) fetchSymbolsByIDs(ids []int64, symMap map[int64]SymbolRecord) error {
	var missing []int64
	seen := make(map[int64]bool, len(ids))
	for _, id := range ids {
		if id <= 0 || seen[id] {
			continue
		}
		seen[id] = true
		if _, ok := symMap[id]; !ok {
			missing = append(missing, id)
		}
	}
	if len(missing) == 0 {
		return nil
	}
	const chunkSize = 400
	for start := 0; start < len(missing); start += chunkSize {
		end := start + chunkSize
		if end > len(missing) {
			end = len(missing)
		}
		chunk := missing[start:end]
		ph := strings.Repeat(",?", len(chunk))[1:]
		q := fmt.Sprintf(`
SELECT s.symbol_id, s.fqn, s.name, s.kind, s.language, s.vm_family, s.repo, s.file_id,
       f.rel_path, f.abs_path, s.parent_name, s.visibility, s.signature, s.decorators_json,
       s.bases_json, s.start_line, s.end_line, s.is_entrypoint, s.is_unprivileged_callable
FROM symbols s
JOIN files f ON f.file_id = s.file_id
WHERE s.symbol_id IN (%s)`, ph)
		st, err := d.Prepare(q)
		if err != nil {
			return err
		}
		for idx, id := range chunk {
			st.BindInt64(idx+1, id)
		}
		for {
			ok, err := st.Step()
			if err != nil {
				_ = st.Finalize()
				return err
			}
			if !ok {
				break
			}
			var decs, bases []string
			_ = json.Unmarshal([]byte(st.ColText(13)), &decs)
			_ = json.Unmarshal([]byte(st.ColText(14)), &bases)
			if decs == nil {
				decs = []string{}
			}
			if bases == nil {
				bases = []string{}
			}
			id := st.ColInt64(0)
			symMap[id] = SymbolRecord{
				SymbolID:               id,
				FQN:                    st.ColText(1),
				Name:                   st.ColText(2),
				Kind:                   st.ColText(3),
				Language:               st.ColText(4),
				VMFamily:               st.ColText(5),
				Repo:                   st.ColText(6),
				FileID:                 st.ColInt64(7),
				RelPath:                st.ColText(8),
				AbsPath:                st.ColText(9),
				ParentName:             st.ColText(10),
				Visibility:             st.ColText(11),
				Signature:              st.ColText(12),
				Decorators:             decs,
				Bases:                  bases,
				StartLine:              st.ColInt(15),
				EndLine:                st.ColInt(16),
				IsEntrypoint:           st.ColInt(17) != 0,
				IsUnprivilegedCallable: st.ColInt(18) != 0,
			}
		}
		_ = st.Finalize()
	}
	return nil
}

func (d *DB) fetchFrontierEdges(frontier []int64, forward bool) ([]adjEdge, error) {
	if len(frontier) == 0 {
		return nil, nil
	}
	col := "src_symbol_id"
	if !forward {
		col = "dst_symbol_id"
	}
	const chunkSize = 400
	var out []adjEdge
	for start := 0; start < len(frontier); start += chunkSize {
		end := start + chunkSize
		if end > len(frontier) {
			end = len(frontier)
		}
		chunk := frontier[start:end]
		ph := strings.Repeat(",?", len(chunk))[1:]
		q := fmt.Sprintf(`
SELECT src_symbol_id, COALESCE(dst_symbol_id, 0), dst_name, dst_qualifier, edge_kind, resolution_status, line, call_expr, is_in_try_catch
FROM edges
WHERE %s IN (%s)
  AND edge_kind IN ('calls', 'calls_external', 'calls_interface', 'cpi', 'near_promise', 'syscall')
ORDER BY edge_id ASC`, col, ph)
		est, err := d.Prepare(q)
		if err != nil {
			return nil, err
		}
		for idx, id := range chunk {
			est.BindInt64(idx+1, id)
		}
		for {
			ok, err := est.Step()
			if err != nil {
				_ = est.Finalize()
				return nil, err
			}
			if !ok {
				break
			}
			out = append(out, adjEdge{
				src:      est.ColInt64(0),
				dst:      est.ColInt64(1),
				dstName:  est.ColText(2),
				dstQual:  est.ColText(3),
				kind:     est.ColText(4),
				status:   est.ColText(5),
				line:     est.ColInt(6),
				expr:     est.ColText(7),
				tryCatch: est.ColInt(8) != 0,
			})
		}
		_ = est.Finalize()
	}
	return out, nil
}

// QueryCallgraph performs indexed multi-hop frontier BFS traversal over edges without [:8] truncation.
func (d *DB) QueryCallgraph(symbol, direction string, depth int, repo string) (*CallgraphResult, error) {
	if direction == "" {
		direction = "both"
	}
	if direction != "callers" && direction != "callees" && direction != "both" {
		return nil, fmt.Errorf("invalid --direction %q: must be callers, callees, or both", direction)
	}
	if depth <= 0 {
		depth = 5
	}
	roots, err := d.resolveSymbols(symbol, repo)
	if err != nil {
		return nil, err
	}
	if roots == nil {
		roots = []SymbolRecord{}
	}
	res := &CallgraphResult{
		RootSymbols:     roots,
		Callers:         []HopNode{},
		Callees:         []HopNode{},
		Entrypoints:     []SymbolRecord{},
		UnresolvedEdges: []UnresolvedEdge{},
	}
	if len(roots) == 0 {
		res.PeakRSSKB = ReadPeakRSSKB()
		return res, nil
	}

	symMap := make(map[int64]SymbolRecord, len(roots)*4)
	for _, r := range roots {
		symMap[r.SymbolID] = r
	}

	seenEntry := make(map[int64]bool)
	for _, r := range roots {
		if r.IsEntrypoint && !seenEntry[r.SymbolID] {
			seenEntry[r.SymbolID] = true
			res.Entrypoints = append(res.Entrypoints, r)
			if r.IsUnprivilegedCallable {
				res.UnprivilegedReachable = true
			}
		}
	}

	type qItem struct {
		id   int64
		hop  int
		path []string
	}

	// Indexed frontier BFS forward (callees)
	if direction == "callees" || direction == "both" {
		visited := make(map[int64]bool, len(roots))
		frontier := make([]qItem, 0, len(roots))
		for _, r := range roots {
			visited[r.SymbolID] = true
			frontier = append(frontier, qItem{id: r.SymbolID, hop: 0, path: []string{r.FQN}})
		}
		for hop := 1; hop <= depth && len(frontier) > 0; hop++ {
			frontierIDs := make([]int64, len(frontier))
			for idx, item := range frontier {
				frontierIDs[idx] = item.id
			}
			edges, err := d.fetchFrontierEdges(frontierIDs, true)
			if err != nil {
				return nil, err
			}
			if len(edges) == 0 {
				break
			}
			bySrc := make(map[int64][]adjEdge, len(frontier))
			dstIDs := make([]int64, 0, len(edges))
			for _, e := range edges {
				bySrc[e.src] = append(bySrc[e.src], e)
				if e.dst > 0 {
					dstIDs = append(dstIDs, e.dst)
				}
			}
			if err := d.fetchSymbolsByIDs(dstIDs, symMap); err != nil {
				return nil, err
			}

			var nextFrontier []qItem
			for _, cur := range frontier {
				for _, e := range bySrc[cur.id] {
					dstSym, ok := symMap[e.dst]
					if e.dst == 0 || !ok {
						res.UnresolvedEdges = append(res.UnresolvedEdges, UnresolvedEdge{
							SrcSymbolID:      e.src,
							SrcFQN:           symMap[e.src].FQN,
							DstName:          e.dstName,
							DstQualifier:     e.dstQual,
							EdgeKind:         e.kind,
							ResolutionStatus: e.status,
							Line:             e.line,
							CallExpr:         e.expr,
							IsInTryCatch:     e.tryCatch,
						})
						continue
					}
					newPath := append(append([]string(nil), cur.path...), dstSym.FQN)
					res.Callees = append(res.Callees, HopNode{
						Hop:                    hop,
						SymbolID:               dstSym.SymbolID,
						FQN:                    dstSym.FQN,
						Name:                   dstSym.Name,
						Kind:                   dstSym.Kind,
						Repo:                   dstSym.Repo,
						RelPath:                dstSym.RelPath,
						Line:                   e.line,
						EdgeKind:               e.kind,
						ResolutionStatus:       e.status,
						IsEntrypoint:           dstSym.IsEntrypoint,
						IsUnprivilegedCallable: dstSym.IsUnprivilegedCallable,
						IsInTryCatch:           e.tryCatch,
						Path:                   newPath,
					})
					if !visited[e.dst] {
						visited[e.dst] = true
						nextFrontier = append(nextFrontier, qItem{id: e.dst, hop: hop, path: newPath})
					}
				}
			}
			frontier = nextFrontier
		}
	}

	// Indexed frontier BFS reverse (callers)
	if direction == "callers" || direction == "both" {
		visited := make(map[int64]bool, len(roots))
		frontier := make([]qItem, 0, len(roots))
		for _, r := range roots {
			visited[r.SymbolID] = true
			frontier = append(frontier, qItem{id: r.SymbolID, hop: 0, path: []string{r.FQN}})
		}
		for hop := 1; hop <= depth && len(frontier) > 0; hop++ {
			frontierIDs := make([]int64, len(frontier))
			for idx, item := range frontier {
				frontierIDs[idx] = item.id
			}
			edges, err := d.fetchFrontierEdges(frontierIDs, false)
			if err != nil {
				return nil, err
			}
			if len(edges) == 0 {
				break
			}
			byDst := make(map[int64][]adjEdge, len(frontier))
			srcIDs := make([]int64, 0, len(edges))
			for _, e := range edges {
				byDst[e.dst] = append(byDst[e.dst], e)
				if e.src > 0 {
					srcIDs = append(srcIDs, e.src)
				}
			}
			if err := d.fetchSymbolsByIDs(srcIDs, symMap); err != nil {
				return nil, err
			}

			var nextFrontier []qItem
			for _, cur := range frontier {
				for _, e := range byDst[cur.id] {
					srcSym, ok := symMap[e.src]
					if !ok {
						continue
					}
					newPath := append([]string{srcSym.FQN}, cur.path...)
					res.Callers = append(res.Callers, HopNode{
						Hop:                    hop,
						SymbolID:               srcSym.SymbolID,
						FQN:                    srcSym.FQN,
						Name:                   srcSym.Name,
						Kind:                   srcSym.Kind,
						Repo:                   srcSym.Repo,
						RelPath:                srcSym.RelPath,
						Line:                   e.line,
						EdgeKind:               e.kind,
						ResolutionStatus:       e.status,
						IsEntrypoint:           srcSym.IsEntrypoint,
						IsUnprivilegedCallable: srcSym.IsUnprivilegedCallable,
						IsInTryCatch:           e.tryCatch,
						Path:                   newPath,
					})
					if srcSym.IsEntrypoint && !seenEntry[srcSym.SymbolID] {
						seenEntry[srcSym.SymbolID] = true
						res.Entrypoints = append(res.Entrypoints, srcSym)
						if srcSym.IsUnprivilegedCallable {
							res.UnprivilegedReachable = true
						}
					}
					if !visited[e.src] {
						visited[e.src] = true
						nextFrontier = append(nextFrontier, qItem{id: e.src, hop: hop, path: newPath})
					}
				}
			}
			frontier = nextFrontier
		}
	}

	res.PeakRSSKB = ReadPeakRSSKB()
	return res, nil
}

// QuerySlice returns a holographic causal slice within budgetLines.
func (d *DB) QuerySlice(symbol string, depth, budgetLines int, repo string) (*SliceResult, error) {
	if depth <= 0 {
		depth = 4
	}
	if budgetLines <= 0 {
		budgetLines = 250
	}
	cg, err := d.QueryCallgraph(symbol, "both", depth, repo)
	if err != nil {
		return nil, err
	}
	res := &SliceResult{
		Callers:        cg.Callers,
		Callees:        cg.Callees,
		StateFlows:     []StateFlowRecord{},
		Guards:         []GuardRecord{},
		RecoveryPaths:  []RecoveryRecord{},
		Seams:          []SeamRecord{},
		StorageContext: []StorageLayoutGroup{},
		BudgetLines:    budgetLines,
	}
	if len(cg.RootSymbols) == 0 {
		res.PeakRSSKB = ReadPeakRSSKB()
		return res, nil
	}
	def := cg.RootSymbols[0]
	res.Definition = &def
	if len(cg.RootSymbols) > 1 {
		res.Matches = cg.RootSymbols[1:]
	}

	// Read source excerpt bounded by budgetLines
	excerpt, omittedLines := readLineRange(def.AbsPath, def.StartLine, def.EndLine, budgetLines)
	res.SourceExcerpt = excerpt
	res.OmittedItems += omittedLines

	// Collect symbol IDs in the neighborhood (root + callers + callees)
	idSet := map[int64]bool{def.SymbolID: true}
	for _, c := range cg.Callers {
		idSet[c.SymbolID] = true
	}
	for _, c := range cg.Callees {
		idSet[c.SymbolID] = true
	}

	// Guards for root + neighborhood
	gst, err := d.Prepare(`
SELECT g.guard_id, s.fqn, g.guard_kind, g.guard_name, g.condition_expr, g.role_or_authority, g.error_name, g.line
FROM guards g JOIN symbols s ON s.symbol_id = g.function_symbol_id
WHERE g.function_symbol_id = ?`)
	if err == nil {
		gst.BindInt64(1, def.SymbolID)
		for {
			ok, err := gst.Step()
			if err != nil || !ok {
				break
			}
			res.Guards = append(res.Guards, GuardRecord{
				GuardID:         gst.ColInt64(0),
				FunctionFQN:     gst.ColText(1),
				GuardKind:       gst.ColText(2),
				GuardName:       gst.ColText(3),
				ConditionExpr:   gst.ColText(4),
				RoleOrAuthority: gst.ColText(5),
				ErrorName:       gst.ColText(6),
				Line:            gst.ColInt(7),
			})
		}
		_ = gst.Finalize()
	}

	// State flows for root (indexed lookup via idx_sf_fn)
	sfSt, err := d.Prepare(`
SELECT sf.flow_id, s.fqn, s.name, s.repo, sf.state_name, sf.container_name, sf.op_kind,
       sf.value_source, sf.value_sink, sf.is_guarded, sf.guard_summary, f.rel_path, sf.line, sf.snippet
FROM state_flows sf
JOIN symbols s ON s.symbol_id = sf.function_symbol_id
JOIN files f ON f.file_id = sf.file_id
WHERE sf.function_symbol_id = ?
ORDER BY sf.flow_id ASC`)
	if err == nil {
		sfSt.BindInt64(1, def.SymbolID)
		for {
			ok, err := sfSt.Step()
			if err != nil || !ok {
				break
			}
			res.StateFlows = append(res.StateFlows, StateFlowRecord{
				FlowID:        sfSt.ColInt64(0),
				FunctionFQN:   sfSt.ColText(1),
				FunctionName:  sfSt.ColText(2),
				Repo:          sfSt.ColText(3),
				StateName:     sfSt.ColText(4),
				ContainerName: sfSt.ColText(5),
				OpKind:        sfSt.ColText(6),
				ValueSource:   sfSt.ColText(7),
				ValueSink:     sfSt.ColText(8),
				IsGuarded:     sfSt.ColInt(9) != 0,
				GuardSummary:  sfSt.ColText(10),
				RelPath:       sfSt.ColText(11),
				Line:          sfSt.ColInt(12),
				Snippet:       sfSt.ColText(13),
			})
		}
		_ = sfSt.Finalize()
	}

	// Recovery paths
	targetRepo := repo
	if targetRepo == "" {
		targetRepo = def.Repo
	}
	rec, err := d.QueryRecovery(def.Name, targetRepo)
	if err == nil {
		for _, rp := range rec.RecoveryPaths {
			if idSet[rp.FunctionSymbolID] || rp.FQN == def.FQN {
				res.RecoveryPaths = append(res.RecoveryPaths, rp)
			}
		}
	}

	// Seams (scoped to targetRepo as producer or consumer, prioritizing direct symbol matches)
	seams, err := d.QuerySeams("", targetRepo, def.Name)
	if err == nil && len(seams.Seams) > 0 {
		var exactSeams []SeamRecord
		for _, sm := range seams.Seams {
			if sm.ProducerSymbolID == def.SymbolID || sm.ConsumerSymbolID == def.SymbolID ||
				sm.ProducerName == def.FQN || sm.ConsumerName == def.FQN ||
				strings.EqualFold(sm.SharedKey, def.Name) {
				exactSeams = append(exactSeams, sm)
			}
		}
		if len(exactSeams) > 0 {
			res.Seams = exactSeams
		} else {
			res.Seams = seams.Seams
		}
	}

	// Storage context for parent contract (exact file + contract match preferred)
	if def.ParentName != "" {
		stor, err := d.QueryStorage(def.ParentName, targetRepo)
		if err == nil && len(stor.Layouts) > 0 {
			var sameFileLayouts []StorageLayoutGroup
			var exactLayouts []StorageLayoutGroup
			for _, lay := range stor.Layouts {
				if lay.Contract == def.ParentName {
					exactLayouts = append(exactLayouts, lay)
					if def.RelPath != "" && lay.FilePath == def.RelPath {
						sameFileLayouts = append(sameFileLayouts, lay)
					}
				}
			}
			if len(sameFileLayouts) > 0 {
				res.StorageContext = sameFileLayouts
			} else if len(exactLayouts) > 0 {
				res.StorageContext = exactLayouts
			} else {
				res.StorageContext = stor.Layouts
			}
		}
	}

	enforceSliceBudget(res, budgetLines)
	res.PeakRSSKB = ReadPeakRSSKB()
	return res, nil
}

const maxSlicePayloadBytes = 40960

func enforceSliceBudget(res *SliceResult, budgetLines int) {
	maxItems := budgetLines
	if maxItems < 16 {
		maxItems = 16
	}
	if maxItems > 50 {
		maxItems = 50
	}

	if len(res.Matches) > 10 {
		res.OmittedItems += len(res.Matches) - 10
		res.Matches = res.Matches[:10]
	}
	if len(res.Callers) > maxItems {
		res.OmittedItems += len(res.Callers) - maxItems
		res.Callers = res.Callers[:maxItems]
	}
	if len(res.Callees) > maxItems {
		res.OmittedItems += len(res.Callees) - maxItems
		res.Callees = res.Callees[:maxItems]
	}
	if len(res.StateFlows) > maxItems {
		res.OmittedItems += len(res.StateFlows) - maxItems
		res.StateFlows = res.StateFlows[:maxItems]
	}
	if len(res.Guards) > maxItems {
		res.OmittedItems += len(res.Guards) - maxItems
		res.Guards = res.Guards[:maxItems]
	}
	if len(res.RecoveryPaths) > maxItems {
		res.OmittedItems += len(res.RecoveryPaths) - maxItems
		res.RecoveryPaths = res.RecoveryPaths[:maxItems]
	}
	if len(res.Seams) > maxItems {
		res.OmittedItems += len(res.Seams) - maxItems
		res.Seams = res.Seams[:maxItems]
	}
	if len(res.StorageContext) > 4 {
		for _, lay := range res.StorageContext[4:] {
			res.OmittedItems += max(1, len(lay.Slots))
		}
		res.StorageContext = res.StorageContext[:4]
	}
	for i := range res.StorageContext {
		if len(res.StorageContext[i].Slots) > maxItems {
			res.OmittedItems += len(res.StorageContext[i].Slots) - maxItems
			res.StorageContext[i].Slots = res.StorageContext[i].Slots[:maxItems]
		}
	}

	trimHalf := func(n int) int {
		if n <= 1 {
			return 0
		}
		return n / 2
	}

	for iter := 0; iter < 32; iter++ {
		b, err := json.MarshalIndent(res, "", "  ")
		if err != nil || len(b) <= maxSlicePayloadBytes {
			break
		}

		trimmed := false
		if len(res.Matches) > 0 {
			res.OmittedItems += len(res.Matches)
			res.Matches = nil
			trimmed = true
		} else if len(res.StorageContext) > 1 {
			last := res.StorageContext[len(res.StorageContext)-1]
			res.OmittedItems += max(1, len(last.Slots))
			res.StorageContext = res.StorageContext[:len(res.StorageContext)-1]
			trimmed = true
		} else if len(res.StorageContext) == 1 && len(res.StorageContext[0].Slots) > 0 {
			keep := trimHalf(len(res.StorageContext[0].Slots))
			res.OmittedItems += len(res.StorageContext[0].Slots) - keep
			res.StorageContext[0].Slots = res.StorageContext[0].Slots[:keep]
			if keep == 0 {
				res.StorageContext = []StorageLayoutGroup{}
			}
			trimmed = true
		} else if len(res.Seams) > 0 && len(res.Seams) >= len(res.Callers) && len(res.Seams) >= len(res.Callees) {
			keep := trimHalf(len(res.Seams))
			res.OmittedItems += len(res.Seams) - keep
			res.Seams = res.Seams[:keep]
			trimmed = true
		} else if len(res.Callees) > 0 && len(res.Callees) >= len(res.Callers) {
			keep := trimHalf(len(res.Callees))
			res.OmittedItems += len(res.Callees) - keep
			res.Callees = res.Callees[:keep]
			trimmed = true
		} else if len(res.Callers) > 0 {
			keep := trimHalf(len(res.Callers))
			res.OmittedItems += len(res.Callers) - keep
			res.Callers = res.Callers[:keep]
			trimmed = true
		} else if len(res.Seams) > 0 {
			keep := trimHalf(len(res.Seams))
			res.OmittedItems += len(res.Seams) - keep
			res.Seams = res.Seams[:keep]
			trimmed = true
		} else if len(res.StateFlows) > 0 {
			keep := trimHalf(len(res.StateFlows))
			res.OmittedItems += len(res.StateFlows) - keep
			res.StateFlows = res.StateFlows[:keep]
			trimmed = true
		} else if len(res.RecoveryPaths) > 0 {
			keep := trimHalf(len(res.RecoveryPaths))
			res.OmittedItems += len(res.RecoveryPaths) - keep
			res.RecoveryPaths = res.RecoveryPaths[:keep]
			trimmed = true
		} else if len(res.Guards) > 0 {
			keep := trimHalf(len(res.Guards))
			res.OmittedItems += len(res.Guards) - keep
			res.Guards = res.Guards[:keep]
			trimmed = true
		} else if len(res.SourceExcerpt) > 0 {
			lines := strings.Split(strings.TrimSuffix(res.SourceExcerpt, "\n"), "\n")
			if len(lines) > 1 {
				keep := len(lines) / 2
				res.OmittedItems += len(lines) - keep
				res.SourceExcerpt = strings.Join(lines[:keep], "\n") + "\n"
			} else {
				res.OmittedItems++
				res.SourceExcerpt = ""
			}
			trimmed = true
		}
		if !trimmed {
			break
		}
	}
}

func readLineRange(absPath string, startLine, endLine, maxLines int) (string, int) {
	if absPath == "" || startLine <= 0 {
		return "", 0
	}
	f, err := os.Open(absPath)
	if err != nil {
		return "", 0
	}
	defer f.Close()
	if endLine < startLine {
		endLine = startLine
	}
	totalSpan := endLine - startLine + 1
	omitted := 0
	limitEnd := endLine
	if maxLines > 0 && totalSpan > maxLines {
		limitEnd = startLine + maxLines - 1
		omitted = totalSpan - maxLines
	}

	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 0, 64*1024), 2*1024*1024)
	var sb strings.Builder
	ln := 0
	for sc.Scan() {
		ln++
		if ln < startLine {
			continue
		}
		if ln > limitEnd {
			break
		}
		fmt.Fprintf(&sb, "%d: %s\n", ln, sc.Text())
	}
	return sb.String(), omitted
}

// QueryStateflow queries state transitions, coupled writers, value flows, and unguarded writers.
func (d *DB) QueryStateflow(state, repo string, unguardedOnly bool) (*StateflowResult, error) {
	q := `
SELECT sf.flow_id, s.fqn, s.name, s.repo, sf.state_name, sf.container_name, sf.op_kind,
       sf.value_source, sf.value_sink, sf.is_guarded, sf.guard_summary, f.rel_path, sf.line, sf.snippet
FROM state_flows sf
JOIN symbols s ON s.symbol_id = sf.function_symbol_id
JOIN files f ON f.file_id = sf.file_id
WHERE 1=1`
	var binds []string
	if state != "" {
		q += ` AND (sf.state_name = ? OR sf.state_name LIKE ? OR s.name = ? OR s.fqn = ?)`
		binds = append(binds, state, "%"+state+"%", state, state)
	}
	if repo != "" {
		q += ` AND s.repo = ?`
		binds = append(binds, repo)
	}
	if unguardedOnly {
		q += ` AND sf.is_guarded = 0`
	}
	q += ` ORDER BY sf.flow_id ASC`

	st, err := d.Prepare(q)
	if err != nil {
		return nil, err
	}
	defer st.Finalize()
	for idx, b := range binds {
		st.BindText(idx+1, b)
	}

	res := &StateflowResult{
		States:           []string{},
		Transitions:      []StateFlowRecord{},
		CoupledWriters:   []CoupledWriterGroup{},
		ValueFlows:       []StateFlowRecord{},
		UnguardedWriters: []StateFlowRecord{},
	}
	stateSet := make(map[string]bool)
	coupledMap := make(map[string]*CoupledWriterGroup)
	var orderedStates []string

	for {
		ok, err := st.Step()
		if err != nil {
			return nil, err
		}
		if !ok {
			break
		}
		rec := StateFlowRecord{
			FlowID:        st.ColInt64(0),
			FunctionFQN:   st.ColText(1),
			FunctionName:  st.ColText(2),
			Repo:          st.ColText(3),
			StateName:     st.ColText(4),
			ContainerName: st.ColText(5),
			OpKind:        st.ColText(6),
			ValueSource:   st.ColText(7),
			ValueSink:     st.ColText(8),
			IsGuarded:     st.ColInt(9) != 0,
			GuardSummary:  st.ColText(10),
			RelPath:       st.ColText(11),
			Line:          st.ColInt(12),
			Snippet:       st.ColText(13),
		}
		res.Transitions = append(res.Transitions, rec)
		if !stateSet[rec.StateName] {
			stateSet[rec.StateName] = true
			res.States = append(res.States, rec.StateName)
		}
		if rec.ValueSource != "" || rec.ValueSink != "" || strings.HasPrefix(rec.OpKind, "transfer_") || rec.OpKind == "mint" || rec.OpKind == "burn" || rec.OpKind == "lock" || rec.OpKind == "unlock" {
			res.ValueFlows = append(res.ValueFlows, rec)
		}
		if rec.OpKind != "read" {
			if !rec.IsGuarded {
				res.UnguardedWriters = append(res.UnguardedWriters, rec)
			}
			grp, exists := coupledMap[rec.StateName]
			if !exists {
				grp = &CoupledWriterGroup{
					StateName:        rec.StateName,
					Writers:          []string{},
					GuardedWriters:   []string{},
					UnguardedWriters: []string{},
					OpKinds:          []string{},
				}
				coupledMap[rec.StateName] = grp
				orderedStates = append(orderedStates, rec.StateName)
			}
			grp.Writers = appendStrUnique(grp.Writers, rec.FunctionFQN)
			grp.OpKinds = appendStrUnique(grp.OpKinds, rec.OpKind)
			if rec.IsGuarded {
				grp.GuardedWriters = appendStrUnique(grp.GuardedWriters, rec.FunctionFQN)
			} else {
				grp.UnguardedWriters = appendStrUnique(grp.UnguardedWriters, rec.FunctionFQN)
			}
		}
	}

	for _, s := range orderedStates {
		res.CoupledWriters = append(res.CoupledWriters, *coupledMap[s])
	}
	res.PeakRSSKB = ReadPeakRSSKB()
	return res, nil
}

// QueryStorage returns storage layouts and collisions across contracts/structs/tables.
func (d *DB) QueryStorage(contract, repo string) (*StorageResult, error) {
	q := `
SELECT ss.contract_symbol_id, COALESCE(cs.fqn, ''), COALESCE(cf.rel_path, f.rel_path),
       ss.contract_name, ss.language, ss.vm_family, ss.inheritance_c3_json, ss.var_name, ss.var_type,
       ss.slot_index, ss.byte_offset, ss.byte_size, ss.is_packed, ss.is_mapping_or_dynamic,
       ss.storage_namespace, ss.collision_warning, ss.line
FROM storage_slots ss
JOIN files f ON f.file_id = ss.file_id
LEFT JOIN symbols cs ON cs.symbol_id = ss.contract_symbol_id
LEFT JOIN files cf ON cf.file_id = cs.file_id
WHERE 1=1`
	var binds []string
	if contract != "" {
		q += ` AND (ss.contract_name = ? OR ss.contract_name LIKE ?)`
		binds = append(binds, contract, "%"+contract+"%")
	}
	if repo != "" {
		q += ` AND COALESCE(cf.repo, f.repo) = ?`
		binds = append(binds, repo)
	}
	q += ` ORDER BY ss.contract_name ASC, ss.contract_symbol_id ASC, ss.slot_index ASC, ss.byte_offset ASC, ss.layout_id ASC`

	st, err := d.Prepare(q)
	if err != nil {
		return nil, err
	}
	defer st.Finalize()
	for idx, b := range binds {
		st.BindText(idx+1, b)
	}

	groups := make(map[string]*StorageLayoutGroup)
	var order []string
	for {
		ok, err := st.Step()
		if err != nil {
			return nil, err
		}
		if !ok {
			break
		}
		cSymID := st.ColInt64(0)
		cFQN := st.ColText(1)
		filePath := st.ColText(2)
		cName := st.ColText(3)
		lang := st.ColText(4)
		vm := st.ColText(5)
		key := fmt.Sprintf("id:%d|%s", cSymID, lang)
		if cSymID <= 0 {
			key = cName + "|" + lang + "|" + filePath
		}
		grp, ok := groups[key]
		if !ok {
			var c3 []string
			_ = json.Unmarshal([]byte(st.ColText(6)), &c3)
			if c3 == nil {
				c3 = []string{}
			}
			grp = &StorageLayoutGroup{
				ContractSymbolID: cSymID,
				ContractFQN:      cFQN,
				FilePath:         filePath,
				Contract:         cName,
				Language:         lang,
				VMFamily:         vm,
				C3MRO:            c3,
				Slots:            []StorageSlotRecord{},
				Collisions:       []string{},
			}
			groups[key] = grp
			order = append(order, key)
		}
		warn := st.ColText(15)
		if warn != "" {
			grp.Collisions = appendStrUnique(grp.Collisions, warn)
		}
		grp.Slots = append(grp.Slots, StorageSlotRecord{
			VarName:            st.ColText(7),
			VarType:            st.ColText(8),
			SlotIndex:          st.ColInt(9),
			ByteOffset:         st.ColInt(10),
			ByteSize:           st.ColInt(11),
			IsPacked:           st.ColInt(12) != 0,
			IsMappingOrDynamic: st.ColInt(13) != 0,
			StorageNamespace:   st.ColText(14),
			CollisionWarning:   warn,
			Line:               st.ColInt(16),
		})
	}

	res := &StorageResult{Layouts: []StorageLayoutGroup{}, PeakRSSKB: ReadPeakRSSKB()}
	for _, k := range order {
		res.Layouts = append(res.Layouts, *groups[k])
	}
	return res, nil
}

// QuerySeams queries cross-file / cross-repo / cross-VM seams.
func (d *DB) QuerySeams(kind, repo, symbol string) (*SeamsResult, error) {
	q := `
SELECT seam_id, seam_kind, COALESCE(producer_symbol_id, 0), producer_repo, producer_lang, producer_vm, producer_name,
       COALESCE(consumer_symbol_id, 0), consumer_repo, consumer_lang, consumer_vm, consumer_name,
       shared_key, confidence, evidence_json
FROM seams WHERE 1=1`
	var binds []string
	if kind != "" {
		q += ` AND seam_kind = ?`
		binds = append(binds, kind)
	}
	if repo != "" {
		q += ` AND (producer_repo = ? OR consumer_repo = ?)`
		binds = append(binds, repo, repo)
	}
	if symbol != "" {
		q += ` AND (shared_key LIKE ? OR producer_name LIKE ? OR consumer_name LIKE ?)`
		pat := "%" + symbol + "%"
		binds = append(binds, pat, pat, pat)
	}
	q += ` ORDER BY confidence DESC, seam_id ASC`

	st, err := d.Prepare(q)
	if err != nil {
		return nil, err
	}
	defer st.Finalize()
	for idx, b := range binds {
		st.BindText(idx+1, b)
	}

	res := &SeamsResult{
		Seams:  []SeamRecord{},
		ByKind: make(map[string]int),
	}
	for {
		ok, err := st.Step()
		if err != nil {
			return nil, err
		}
		if !ok {
			break
		}
		var ev map[string]any
		_ = json.Unmarshal([]byte(st.ColText(14)), &ev)
		if ev == nil {
			ev = map[string]any{}
		}
		sk := st.ColText(1)
		res.ByKind[sk]++
		res.Seams = append(res.Seams, SeamRecord{
			SeamID:           st.ColInt64(0),
			SeamKind:         sk,
			ProducerSymbolID: st.ColInt64(2),
			ProducerRepo:     st.ColText(3),
			ProducerLang:     st.ColText(4),
			ProducerVM:       st.ColText(5),
			ProducerName:     st.ColText(6),
			ConsumerSymbolID: st.ColInt64(7),
			ConsumerRepo:     st.ColText(8),
			ConsumerLang:     st.ColText(9),
			ConsumerVM:       st.ColText(10),
			ConsumerName:     st.ColText(11),
			SharedKey:        st.ColText(12),
			Confidence:       st.ColDouble(13),
			Evidence:         ev,
		})
	}
	res.Total = len(res.Seams)
	res.PeakRSSKB = ReadPeakRSSKB()
	return res, nil
}

// QueryRecovery queries recovery & escape-hatch paths.
func (d *DB) QueryRecovery(symbol, repo string) (*RecoveryResult, error) {
	q := `
SELECT r.recovery_id, r.function_symbol_id, r.fqn, r.recovery_kind, r.authority,
       r.depends_on_state_json, r.writes_state_json, r.blocked_when_paused, r.independent_of_corrupted_state,
       f.rel_path, r.line
FROM recovery_paths r
JOIN files f ON f.file_id = r.file_id
WHERE 1=1`
	var binds []string
	if symbol != "" {
		if id, err := strconv.ParseInt(symbol, 10, 64); err == nil && id > 0 {
			q += fmt.Sprintf(` AND r.function_symbol_id = %d`, id)
		} else {
			q += ` AND (r.fqn = ? OR r.fqn LIKE ? OR r.recovery_kind = ?)`
			binds = append(binds, symbol, "%"+symbol+"%", symbol)
		}
	}
	if repo != "" {
		q += ` AND f.repo = ?`
		binds = append(binds, repo)
	}
	q += ` ORDER BY r.recovery_id ASC`

	st, err := d.Prepare(q)
	if err != nil {
		return nil, err
	}
	defer st.Finalize()
	for idx, b := range binds {
		st.BindText(idx+1, b)
	}

	res := &RecoveryResult{RecoveryPaths: []RecoveryRecord{}}
	for {
		ok, err := st.Step()
		if err != nil {
			return nil, err
		}
		if !ok {
			break
		}
		var deps, writes []string
		_ = json.Unmarshal([]byte(st.ColText(5)), &deps)
		_ = json.Unmarshal([]byte(st.ColText(6)), &writes)
		if deps == nil {
			deps = []string{}
		}
		if writes == nil {
			writes = []string{}
		}
		blocked := st.ColInt(7) != 0
		indep := st.ColInt(8) != 0
		if indep {
			res.IndependentCount++
		} else {
			res.StateDependentCount++
		}
		if blocked {
			res.PausedBlockedCount++
		}
		res.RecoveryPaths = append(res.RecoveryPaths, RecoveryRecord{
			RecoveryID:                  st.ColInt64(0),
			FunctionSymbolID:            st.ColInt64(1),
			FQN:                         st.ColText(2),
			RecoveryKind:                st.ColText(3),
			Authority:                   st.ColText(4),
			DependsOnState:              deps,
			WritesState:                 writes,
			BlockedWhenPaused:           blocked,
			IndependentOfCorruptedState: indep,
			RelPath:                     st.ColText(9),
			Line:                        st.ColInt(10),
		})
	}
	res.PeakRSSKB = ReadPeakRSSKB()
	return res, nil
}

// QueryStatsIfSnapshot returns materialized L0 stats from the meta table if present (in < 1 ms).
func (d *DB) QueryStatsIfSnapshot(dbPath string) (*StatsResult, error) {
	snap, err := d.GetMeta("stats_snapshot_json")
	if err != nil || snap == "" {
		return nil, err
	}
	var res StatsResult
	if err := json.Unmarshal([]byte(snap), &res); err != nil {
		return nil, err
	}
	res.DBPath = dbPath
	if res.Languages == nil {
		res.Languages = make(map[string]int)
	}
	if res.LanguageLOC == nil {
		res.LanguageLOC = make(map[string]int)
	}
	if res.Repos == nil {
		res.Repos = make(map[string]int)
	}
	res.DBFileBytes = 0
	if fi, err := os.Stat(dbPath); err == nil {
		res.DBFileBytes += fi.Size()
	}
	if fi, err := os.Stat(filepath.Clean(dbPath) + "-wal"); err == nil {
		res.DBFileBytes += fi.Size()
	}
	res.PeakRSSKB = ReadPeakRSSKB()
	return &res, nil
}

// ComputeAndSaveStats computes fresh corpus statistics and materializes them in meta.stats_snapshot_json.
func (d *DB) ComputeAndSaveStats(dbPath string) (*StatsResult, error) {
	res, err := d.ComputeStats(dbPath)
	if err != nil {
		return nil, err
	}
	if b, err := json.Marshal(res); err == nil {
		_ = d.SetMeta("stats_snapshot_json", string(b))
	}
	return res, nil
}

// QueryStats returns corpus and table statistics (using the materialized L0 snapshot when available).
func (d *DB) QueryStats(dbPath string) (*StatsResult, error) {
	if snap, err := d.QueryStatsIfSnapshot(dbPath); err == nil && snap != nil {
		return snap, nil
	}
	return d.ComputeStats(dbPath)
}

// ComputeStats executes aggregate SQL queries across all indexed tables.
func (d *DB) ComputeStats(dbPath string) (*StatsResult, error) {
	res := &StatsResult{
		DBPath:      dbPath,
		Languages:   make(map[string]int),
		LanguageLOC: make(map[string]int),
		Repos:       make(map[string]int),
	}

	st, err := d.Prepare(`SELECT language, repo, COUNT(*), COALESCE(SUM(loc), 0), COALESCE(SUM(byte_size), 0) FROM files GROUP BY language, repo`)
	if err != nil {
		return nil, err
	}
	for {
		ok, err := st.Step()
		if err != nil {
			_ = st.Finalize()
			return nil, err
		}
		if !ok {
			break
		}
		lang := st.ColText(0)
		repo := st.ColText(1)
		cnt := st.ColInt(2)
		loc := st.ColInt(3)
		bytes := st.ColInt64(4)
		res.FilesCount += cnt
		res.TotalLOC += loc
		res.TotalBytes += bytes
		res.Languages[lang] += cnt
		res.LanguageLOC[lang] += loc
		res.Repos[repo] += cnt
	}
	_ = st.Finalize()

	countOf := func(sql string) int {
		cst, err := d.Prepare(sql)
		if err != nil {
			return 0
		}
		defer cst.Finalize()
		ok, err := cst.Step()
		if err != nil || !ok {
			return 0
		}
		return cst.ColInt(0)
	}

	res.SymbolsCount = countOf(`SELECT COUNT(*) FROM symbols`)
	res.EdgesCount = countOf(`SELECT COUNT(*) FROM edges`)
	res.ResolvedEdges = countOf(`SELECT COUNT(*) FROM edges WHERE dst_symbol_id IS NOT NULL`)
	res.StateFlowsCount = countOf(`SELECT COUNT(*) FROM state_flows`)
	res.GuardsCount = countOf(`SELECT COUNT(*) FROM guards`)
	res.StorageCount = countOf(`SELECT COUNT(*) FROM storage_slots`)
	res.RecoveryCount = countOf(`SELECT COUNT(*) FROM recovery_paths`)
	res.SeamsCount = countOf(`SELECT COUNT(*) FROM seams`)

	if fi, err := os.Stat(dbPath); err == nil {
		res.DBFileBytes += fi.Size()
	}
	if fi, err := os.Stat(filepath.Clean(dbPath) + "-wal"); err == nil {
		res.DBFileBytes += fi.Size()
	}
	res.PeakRSSKB = ReadPeakRSSKB()
	return res, nil
}

func appendStrUnique(sl []string, v string) []string {
	for _, x := range sl {
		if x == v {
			return sl
		}
	}
	return append(sl, v)
}
