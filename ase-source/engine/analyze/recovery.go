package analyze

import (
	"encoding/json"
	"strings"

	"ase/store"
)

// AnalyzeRecoveryPaths identifies recovery & escape-hatch functions and evaluates
// whether they depend on mutable/corrupted state or pause flags.
func AnalyzeRecoveryPaths(db *store.DB) (int, error) {
	type fnRow struct {
		ID           int64
		FQN          string
		Name         string
		FileID       int64
		Line         int
		Unprivileged bool
	}

	var fns []fnRow
	st, err := db.Prepare(`SELECT symbol_id, fqn, name, file_id, start_line, is_unprivileged_callable FROM symbols WHERE kind = 'function'`)
	if err != nil {
		return 0, err
	}
	for {
		ok, err := st.Step()
		if err != nil {
			_ = st.Finalize()
			return 0, err
		}
		if !ok {
			break
		}
		name := st.ColText(2)
		if kind := classifyRecoveryKind(name); kind != "" {
			fns = append(fns, fnRow{
				ID:           st.ColInt64(0),
				FQN:          st.ColText(1),
				Name:         name,
				FileID:       st.ColInt64(3),
				Line:         st.ColInt(4),
				Unprivileged: st.ColInt(5) != 0,
			})
		}
	}
	_ = st.Finalize()

	// Load guards and state_flows keyed by function_symbol_id
	guardsByFn := make(map[int64][]struct {
		Kind string
		Name string
		Role string
		Cond string
	})
	gst, err := db.Prepare(`SELECT function_symbol_id, guard_kind, guard_name, role_or_authority, condition_expr FROM guards`)
	if err != nil {
		return 0, err
	}
	for {
		ok, err := gst.Step()
		if err != nil {
			_ = gst.Finalize()
			return 0, err
		}
		if !ok {
			break
		}
		fid := gst.ColInt64(0)
		guardsByFn[fid] = append(guardsByFn[fid], struct {
			Kind string
			Name string
			Role string
			Cond string
		}{
			Kind: gst.ColText(1),
			Name: gst.ColText(2),
			Role: gst.ColText(3),
			Cond: gst.ColText(4),
		})
	}
	_ = gst.Finalize()

	readsByFn := make(map[int64][]string)
	writesByFn := make(map[int64][]string)
	sfst, err := db.Prepare(`SELECT function_symbol_id, state_name, op_kind FROM state_flows`)
	if err != nil {
		return 0, err
	}
	for {
		ok, err := sfst.Step()
		if err != nil {
			_ = sfst.Finalize()
			return 0, err
		}
		if !ok {
			break
		}
		fid := sfst.ColInt64(0)
		sname := sfst.ColText(1)
		op := sfst.ColText(2)
		if op == "read" {
			readsByFn[fid] = appendUnique(readsByFn[fid], sname)
		} else {
			writesByFn[fid] = appendUnique(writesByFn[fid], sname)
		}
	}
	_ = sfst.Finalize()

	// Load internal call edges for transitive state-dependence & pause propagation
	isLibrary := make(map[string]bool)
	symVis := make(map[int64]string)
	symParent := make(map[int64]string)
	sst, err := db.Prepare(`SELECT symbol_id, kind, name, parent_name, visibility FROM symbols`)
	if err != nil {
		return 0, err
	}
	for {
		ok, err := sst.Step()
		if err != nil {
			_ = sst.Finalize()
			return 0, err
		}
		if !ok {
			break
		}
		id := sst.ColInt64(0)
		if sst.ColText(1) == "library" {
			isLibrary[sst.ColText(2)] = true
		}
		symParent[id] = sst.ColText(3)
		symVis[id] = sst.ColText(4)
	}
	_ = sst.Finalize()

	internalCallees := make(map[int64][]int64)
	est, err := db.Prepare(`SELECT src_symbol_id, dst_symbol_id, edge_kind, is_in_try_catch FROM edges WHERE dst_symbol_id IS NOT NULL AND edge_kind IN ('calls', 'calls_external')`)
	if err != nil {
		return 0, err
	}
	for {
		ok, err := est.Step()
		if err != nil {
			_ = est.Finalize()
			return 0, err
		}
		if !ok {
			break
		}
		src := est.ColInt64(0)
		dst := est.ColInt64(1)
		kind := est.ColText(2)
		inTry := est.ColInt(3) != 0
		if inTry || src == 0 || dst == 0 {
			continue
		}
		vis := symVis[dst]
		if kind == "calls" || vis == "internal" || vis == "private" || isLibrary[symParent[dst]] {
			internalCallees[src] = append(internalCallees[src], dst)
		}
	}
	_ = est.Finalize()

	if err := db.Exec(`BEGIN IMMEDIATE`); err != nil {
		return 0, err
	}
	if err := db.Exec(`DELETE FROM recovery_paths`); err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}

	ins, err := db.Prepare(`INSERT INTO recovery_paths(function_symbol_id, fqn, recovery_kind, authority, depends_on_state_json, writes_state_json, blocked_when_paused, independent_of_corrupted_state, file_id, line) VALUES(?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}
	defer ins.Finalize()

	count := 0
	for _, fn := range fns {
		rKind := classifyRecoveryKind(fn.Name)
		auth := "permissionless"
		if !fn.Unprivileged {
			auth = "restricted"
		}
		blockedWhenPaused := false

		// Cycle-safe BFS over internal callees to aggregate transitive guards, state reads, and state writes
		visited := map[int64]bool{fn.ID: true}
		queue := []int64{fn.ID}
		var deps []string
		var writes []string

		for len(queue) > 0 {
			cur := queue[0]
			queue = queue[1:]

			for _, g := range guardsByFn[cur] {
				if cur == fn.ID && g.Role != "" {
					auth = g.Role
				} else if auth == "permissionless" && g.Role != "" {
					auth = g.Role
				}
				if g.Kind == "pause_check" || strings.Contains(strings.ToLower(g.Name+" "+g.Cond), "pause") {
					blockedWhenPaused = true
				}
			}
			for _, r := range readsByFn[cur] {
				deps = appendUnique(deps, r)
			}
			for _, w := range writesByFn[cur] {
				writes = appendUnique(writes, w)
			}

			for _, callee := range internalCallees[cur] {
				if !visited[callee] {
					visited[callee] = true
					queue = append(queue, callee)
				}
			}
		}

		independent := !blockedWhenPaused
		for _, dep := range deps {
			if isCorruptibleRecoveryState(dep) {
				independent = false
			}
			if strings.Contains(strings.ToLower(dep), "pause") {
				blockedWhenPaused = true
				independent = false
			}
		}

		depsJSON, _ := json.Marshal(nonNilSlice(deps))
		writesJSON, _ := json.Marshal(nonNilSlice(writes))

		ins.BindInt64(1, fn.ID)
		ins.BindText(2, fn.FQN)
		ins.BindText(3, rKind)
		ins.BindText(4, auth)
		ins.BindText(5, string(depsJSON))
		ins.BindText(6, string(writesJSON))
		ins.BindBool(7, blockedWhenPaused)
		ins.BindBool(8, independent)
		ins.BindInt64(9, fn.FileID)
		ins.BindInt(10, fn.Line)
		if err := ins.ExecStep(); err == nil {
			count++
		}
	}

	if err := db.Exec(`COMMIT`); err != nil {
		return count, err
	}
	return count, nil
}

func classifyRecoveryKind(name string) string {
	l := strings.ToLower(name)
	switch {
	case strings.Contains(l, "emergency") && (strings.Contains(l, "withdraw") || strings.Contains(l, "exit") || strings.Contains(l, "recover")):
		return "emergency_withdraw"
	case strings.Contains(l, "emergency") || strings.Contains(l, "rescue") || strings.Contains(l, "sweep"):
		return "rescue"
	case isStateRecoveryName(l):
		return "rescue"
	case strings.Contains(l, "withdraw"):
		return "withdraw"
	case strings.Contains(l, "cancel"):
		return "cancel"
	case strings.Contains(l, "refund") || strings.Contains(l, "reclaim"):
		return "refund"
	case strings.Contains(l, "unpause"):
		return "unpause"
	case strings.Contains(l, "pause"):
		return "pause"
	case strings.Contains(l, "upgrade") || strings.Contains(l, "set_implementation"):
		return "upgrade"
	case strings.Contains(l, "migrate"):
		return "migrate"
	case strings.Contains(l, "close_account") || strings.Contains(l, "close"):
		return "close_account"
	case strings.Contains(l, "set_role") || strings.Contains(l, "grant_role") || strings.Contains(l, "revoke") || strings.Contains(l, "set_allocator"):
		return "set_role"
	default:
		return ""
	}
}

func isStateRecoveryName(l string) bool {
	if !strings.Contains(l, "recover") || l == "recover" {
		return false
	}
	excluded := []string{
		"ecrecover", "ecrecovery", "tryrecover",
		"signer", "pubkey", "public_key", "publickey",
		"signature", "vrs", "_v_r_s", "_r_vs",
		"recover_address", "recoveraddress",
		"recover_key", "recoverkey",
	}
	for _, ex := range excluded {
		if strings.Contains(l, ex) {
			return false
		}
	}
	return true
}

func isCorruptibleRecoveryState(dep string) bool {
	dl := strings.ToLower(dep)
	keywords := []string{
		"rate", "oracle", "price", "pending", "total", "debt",
		"share", "queue", "pause", "balance", "deposit", "reserve",
		"stake", "supply", "liquidity", "collateral", "borrow", "reward", "credit",
	}
	for _, kw := range keywords {
		if strings.Contains(dl, kw) {
			return true
		}
	}
	return false
}

func appendUnique(sl []string, item string) []string {
	for _, x := range sl {
		if x == item {
			return sl
		}
	}
	return append(sl, item)
}

func nonNilSlice(sl []string) []string {
	if sl == nil {
		return []string{}
	}
	return sl
}
