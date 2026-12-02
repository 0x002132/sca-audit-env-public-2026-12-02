package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"strings"

	"ase/indexer"
	"ase/store"
)

func main() {
	if len(os.Args) < 2 {
		printUsage()
		os.Exit(2)
	}

	sub := os.Args[1]
	var err error
	switch sub {
	case "index":
		err = cmdIndex(os.Args[2:])
	case "query":
		if len(os.Args) < 3 {
			printUsage()
			os.Exit(2)
		}
		qsub := os.Args[2]
		switch qsub {
		case "callgraph":
			err = cmdQueryCallgraph(os.Args[3:])
		case "slice":
			err = cmdQuerySlice(os.Args[3:])
		case "stateflow":
			err = cmdQueryStateflow(os.Args[3:])
		case "storage":
			err = cmdQueryStorage(os.Args[3:])
		case "seams":
			err = cmdQuerySeams(os.Args[3:])
		case "recovery":
			err = cmdQueryRecovery(os.Args[3:])
		default:
			fmt.Fprintf(os.Stderr, "unknown query subcommand: %s\n", qsub)
			os.Exit(2)
		}
	case "stats":
		err = cmdStats(os.Args[2:])
	case "-h", "--help", "help":
		printUsage()
		return
	default:
		fmt.Fprintf(os.Stderr, "unknown subcommand: %s\n", sub)
		printUsage()
		os.Exit(2)
	}

	if err != nil {
		fmt.Fprintf(os.Stderr, "error: %v\n", err)
		os.Exit(1)
	}
}

func printUsage() {
	fmt.Fprintln(os.Stderr, `All-Seeing Eyes (ase) Polyglot Engine
Usage:
  ase index [<root_or_repo>...] --db <db_path> [--roots-file <file>] [--workers N] [--incremental] [--include-deps] [--json]
  ase query callgraph --db <db_path> --symbol <name_or_id> [--direction callers|callees|both] [--depth N] [--repo <name>] [--json]
  ase query slice     --db <db_path> --symbol <name_or_id> [--depth N] [--budget-lines N] [--repo <name>] [--json]
  ase query stateflow --db <db_path> [--state <var_or_symbol>] [--repo <name>] [--unguarded-only] [--json]
  ase query storage   --db <db_path> [--contract <name>] [--repo <name>] [--json]
  ase query seams     --db <db_path> [--kind <seam_kind>] [--repo <name>] [--symbol <name>] [--json]
  ase query recovery  --db <db_path> [--symbol <name_or_id>] [--repo <name>] [--json]
  ase stats           --db <db_path> [--json]`)
}

// reorderFlags moves `--flag val` and `--bool` tokens before positional args so Go's flag.FlagSet
// accepts flags anywhere on the command line (e.g., `ase index /path --db x.db --json`).
func reorderFlags(args []string, boolFlags map[string]bool) []string {
	var flags, pos []string
	for i := 0; i < len(args); i++ {
		a := args[i]
		if strings.HasPrefix(a, "-") {
			flags = append(flags, a)
			name := strings.TrimLeft(a, "-")
			if !strings.Contains(a, "=") && !boolFlags[name] && i+1 < len(args) {
				i++
				flags = append(flags, args[i])
			}
		} else {
			pos = append(pos, a)
		}
	}
	return append(flags, pos...)
}

func cmdIndex(args []string) error {
	fs := flag.NewFlagSet("index", flag.ContinueOnError)
	dbPath := fs.String("db", "", "SQLite database path")
	rootsFile := fs.String("roots-file", "", "Manifest file containing target root paths")
	workers := fs.Int("workers", 0, "Worker goroutines")
	inc := fs.Bool("incremental", false, "Incremental SHA-256 delta indexing")
	incDeps := fs.Bool("include-deps", false, "Include lib/_deps directories")
	asJSON := fs.Bool("json", false, "JSON output")

	norm := reorderFlags(args, map[string]bool{"incremental": true, "include-deps": true, "json": true})
	if err := fs.Parse(norm); err != nil {
		return err
	}
	if *dbPath == "" {
		return fmt.Errorf("--db is required")
	}

	summary, err := indexer.RunIndex(indexer.IndexOptions{
		Roots:       fs.Args(),
		RootsFile:   *rootsFile,
		DBPath:      *dbPath,
		Workers:     *workers,
		Incremental: *inc,
		IncludeDeps: *incDeps,
	})
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(summary)
	}
	fmt.Printf("Indexed %d files (skipped %d unchanged, deleted %d), %d LOC, %d symbols, %d edges, %d seams in %d ms (peak RSS %d KB)\n",
		summary.FilesIndexed, summary.FilesSkippedUnchanged, summary.FilesDeleted, summary.TotalLines, summary.Symbols, summary.Edges, summary.Seams, summary.ElapsedMs, summary.PeakRSSKB)
	return nil
}

func cmdQueryCallgraph(args []string) error {
	fs := flag.NewFlagSet("callgraph", flag.ContinueOnError)
	dbPath := fs.String("db", "", "DB path")
	symbol := fs.String("symbol", "", "Symbol name, FQN, or ID")
	dir := fs.String("direction", "both", "callers|callees|both")
	depth := fs.Int("depth", 5, "Max traversal depth")
	repo := fs.String("repo", "", "Repo filter")
	asJSON := fs.Bool("json", false, "JSON output")

	if err := fs.Parse(reorderFlags(args, map[string]bool{"json": true})); err != nil {
		return err
	}
	if *dbPath == "" || *symbol == "" {
		return fmt.Errorf("--db and --symbol are required")
	}
	if *dir != "" && *dir != "callers" && *dir != "callees" && *dir != "both" {
		return fmt.Errorf("invalid --direction %q: must be callers, callees, or both", *dir)
	}
	db, err := store.Open(*dbPath, true)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.QueryCallgraph(*symbol, *dir, *depth, *repo)
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(res)
	}
	fmt.Printf("Roots: %d | Callers: %d | Callees: %d | Entrypoints: %d | UnprivilegedReachable: %v\n",
		len(res.RootSymbols), len(res.Callers), len(res.Callees), len(res.Entrypoints), res.UnprivilegedReachable)
	return nil
}

func cmdQuerySlice(args []string) error {
	fs := flag.NewFlagSet("slice", flag.ContinueOnError)
	dbPath := fs.String("db", "", "DB path")
	symbol := fs.String("symbol", "", "Symbol name, FQN, or ID")
	depth := fs.Int("depth", 4, "Traversal depth")
	budget := fs.Int("budget-lines", 250, "Source line budget")
	repo := fs.String("repo", "", "Repo filter")
	asJSON := fs.Bool("json", false, "JSON output")

	if err := fs.Parse(reorderFlags(args, map[string]bool{"json": true})); err != nil {
		return err
	}
	if *dbPath == "" || *symbol == "" {
		return fmt.Errorf("--db and --symbol are required")
	}
	db, err := store.Open(*dbPath, true)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.QuerySlice(*symbol, *depth, *budget, *repo)
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(res)
	}
	if res.Definition == nil {
		fmt.Println("No matching symbol found.")
		return nil
	}
	fmt.Printf("%s (%s:%d-%d) | callers=%d callees=%d state_flows=%d guards=%d seams=%d\n",
		res.Definition.FQN, res.Definition.RelPath, res.Definition.StartLine, res.Definition.EndLine,
		len(res.Callers), len(res.Callees), len(res.StateFlows), len(res.Guards), len(res.Seams))
	return nil
}

func cmdQueryStateflow(args []string) error {
	fs := flag.NewFlagSet("stateflow", flag.ContinueOnError)
	dbPath := fs.String("db", "", "DB path")
	state := fs.String("state", "", "State variable or symbol")
	repo := fs.String("repo", "", "Repo filter")
	unguarded := fs.Bool("unguarded-only", false, "Show only unguarded transitions")
	asJSON := fs.Bool("json", false, "JSON output")

	if err := fs.Parse(reorderFlags(args, map[string]bool{"unguarded-only": true, "json": true})); err != nil {
		return err
	}
	if *dbPath == "" {
		return fmt.Errorf("--db is required")
	}
	db, err := store.Open(*dbPath, true)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.QueryStateflow(*state, *repo, *unguarded)
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(res)
	}
	fmt.Printf("States: %d | Transitions: %d | CoupledGroups: %d | ValueFlows: %d | UnguardedWriters: %d\n",
		len(res.States), len(res.Transitions), len(res.CoupledWriters), len(res.ValueFlows), len(res.UnguardedWriters))
	return nil
}

func cmdQueryStorage(args []string) error {
	fs := flag.NewFlagSet("storage", flag.ContinueOnError)
	dbPath := fs.String("db", "", "DB path")
	contract := fs.String("contract", "", "Contract or struct name")
	repo := fs.String("repo", "", "Repo filter")
	asJSON := fs.Bool("json", false, "JSON output")

	if err := fs.Parse(reorderFlags(args, map[string]bool{"json": true})); err != nil {
		return err
	}
	if *dbPath == "" {
		return fmt.Errorf("--db is required")
	}
	db, err := store.Open(*dbPath, true)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.QueryStorage(*contract, *repo)
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(res)
	}
	fmt.Printf("Storage layouts: %d\n", len(res.Layouts))
	return nil
}

func cmdQuerySeams(args []string) error {
	fs := flag.NewFlagSet("seams", flag.ContinueOnError)
	dbPath := fs.String("db", "", "DB path")
	kind := fs.String("kind", "", "Seam kind filter")
	repo := fs.String("repo", "", "Repo filter")
	symbol := fs.String("symbol", "", "Symbol filter")
	asJSON := fs.Bool("json", false, "JSON output")

	if err := fs.Parse(reorderFlags(args, map[string]bool{"json": true})); err != nil {
		return err
	}
	if *dbPath == "" {
		return fmt.Errorf("--db is required")
	}
	db, err := store.Open(*dbPath, true)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.QuerySeams(*kind, *repo, *symbol)
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(res)
	}
	fmt.Printf("Seams: %d (kinds: %v)\n", res.Total, res.ByKind)
	return nil
}

func cmdQueryRecovery(args []string) error {
	fs := flag.NewFlagSet("recovery", flag.ContinueOnError)
	dbPath := fs.String("db", "", "DB path")
	symbol := fs.String("symbol", "", "Symbol filter")
	repo := fs.String("repo", "", "Repo filter")
	asJSON := fs.Bool("json", false, "JSON output")

	if err := fs.Parse(reorderFlags(args, map[string]bool{"json": true})); err != nil {
		return err
	}
	if *dbPath == "" {
		return fmt.Errorf("--db is required")
	}
	db, err := store.Open(*dbPath, true)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.QueryRecovery(*symbol, *repo)
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(res)
	}
	fmt.Printf("RecoveryPaths: %d (independent=%d, state_dependent=%d, paused_blocked=%d)\n",
		len(res.RecoveryPaths), res.IndependentCount, res.StateDependentCount, res.PausedBlockedCount)
	return nil
}

func cmdStats(args []string) error {
	fs := flag.NewFlagSet("stats", flag.ContinueOnError)
	dbPath := fs.String("db", "", "DB path")
	asJSON := fs.Bool("json", false, "JSON output")

	if err := fs.Parse(reorderFlags(args, map[string]bool{"json": true})); err != nil {
		return err
	}
	if *dbPath == "" {
		return fmt.Errorf("--db is required")
	}
	db, err := store.Open(*dbPath, true)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.QueryStats(*dbPath)
	if err != nil {
		return err
	}
	if *asJSON {
		return emitJSON(res)
	}
	fmt.Printf("Files: %d | LOC: %d | Symbols: %d | Edges: %d (%d resolved) | Seams: %d\n",
		res.FilesCount, res.TotalLOC, res.SymbolsCount, res.EdgesCount, res.ResolvedEdges, res.SeamsCount)
	return nil
}

func emitJSON(v any) error {
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	return enc.Encode(v)
}
