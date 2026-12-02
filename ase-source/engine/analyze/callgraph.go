package analyze

import (
	"encoding/json"
	"strings"

	"ase/store"
)

type symEntry struct {
	ID         int64
	FQN        string
	Name       string
	Kind       string
	Language   string
	Repo       string
	FileID     int64
	ParentID   int64
	ParentName string
	Bases      []string
}

type edgeEntry struct {
	EdgeID       int64
	SrcID        int64
	DstID        int64
	DstName      string
	DstQualifier string
	EdgeKind     string
	Status       string
	FileID       int64
	Line         int
	CallExpr     string
	IsInTryCatch bool
}

// ResolveGlobalCallGraph performs multi-pass global edge resolution:
// Pass A: Same-module / same-file / C3-inherited symbols
// Pass B: Qualified / imported targets (Lib.foo, mod::foo, super.foo)
// Pass C: Interface/trait dispatch to implementing concrete contracts (resolution_status='interface_dispatched')
// Pass D: Cross-file / NEAR promise / callback continuity
func ResolveGlobalCallGraph(db *store.DB) (int, error) {
	syms := make(map[int64]symEntry)
	byName := make(map[string][]symEntry)
	byParentAndName := make(map[string][]symEntry) // "ParentName::MethodName" -> []symEntry
	byRepoAndName := make(map[string][]symEntry)   // "repo::Name" -> []symEntry
	containersByName := make(map[string][]symEntry)
	interfacesToImpls := make(map[string][]string) // InterfaceName -> []ContractName
	interfaceNames := make(map[string]bool)

	st, err := db.Prepare(`SELECT symbol_id, fqn, name, kind, language, repo, file_id, COALESCE(parent_symbol_id, 0), parent_name, bases_json FROM symbols`)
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
		var bases []string
		_ = json.Unmarshal([]byte(st.ColText(9)), &bases)
		s := symEntry{
			ID:         st.ColInt64(0),
			FQN:        st.ColText(1),
			Name:       st.ColText(2),
			Kind:       st.ColText(3),
			Language:   st.ColText(4),
			Repo:       st.ColText(5),
			FileID:     st.ColInt64(6),
			ParentID:   st.ColInt64(7),
			ParentName: st.ColText(8),
			Bases:      bases,
		}
		syms[s.ID] = s
		byName[s.Name] = append(byName[s.Name], s)
		if s.ParentName != "" {
			key := s.ParentName + "::" + s.Name
			byParentAndName[key] = append(byParentAndName[key], s)
		}
		byRepoAndName[s.Repo+"::"+s.Name] = append(byRepoAndName[s.Repo+"::"+s.Name], s)
		switch s.Kind {
		case "contract", "interface", "library", "module", "trait", "impl", "class", "struct":
			containersByName[s.Name] = append(containersByName[s.Name], s)
			if s.Kind == "interface" || s.Kind == "trait" {
				interfaceNames[s.Name] = true
			}
			for _, b := range s.Bases {
				interfacesToImpls[b] = append(interfacesToImpls[b], s.Name)
			}
		}
	}
	_ = st.Finalize()

	// Load unresolved or partially resolved edges
	var edges []edgeEntry
	est, err := db.Prepare(`SELECT edge_id, src_symbol_id, COALESCE(dst_symbol_id, 0), dst_name, dst_qualifier, edge_kind, resolution_status, file_id, line, call_expr, is_in_try_catch FROM edges`)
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
		edges = append(edges, edgeEntry{
			EdgeID:       est.ColInt64(0),
			SrcID:        est.ColInt64(1),
			DstID:        est.ColInt64(2),
			DstName:      est.ColText(3),
			DstQualifier: est.ColText(4),
			EdgeKind:     est.ColText(5),
			Status:       est.ColText(6),
			FileID:       est.ColInt64(7),
			Line:         est.ColInt(8),
			CallExpr:     est.ColText(9),
			IsInTryCatch: est.ColInt(10) != 0,
		})
	}
	_ = est.Finalize()

	if err := db.Exec(`BEGIN IMMEDIATE`); err != nil {
		return 0, err
	}

	updStmt, err := db.Prepare(`UPDATE edges SET dst_symbol_id = ?, resolution_status = ? WHERE edge_id = ?`)
	if err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}
	defer updStmt.Finalize()

	insDispatch, err := db.Prepare(`INSERT INTO edges(src_symbol_id, dst_symbol_id, dst_name, dst_qualifier, edge_kind, resolution_status, file_id, line, call_expr, is_in_try_catch) VALUES(?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}
	defer insDispatch.Finalize()

	resolvedCount := 0
	// Track existing (src, dst, kind) to avoid duplicate interface dispatch edges on incremental re-runs
	existingEdge := make(map[[3]int64]bool, len(edges))
	for _, e := range edges {
		if e.DstID > 0 {
			existingEdge[[3]int64{e.SrcID, e.DstID, 1}] = true
		}
	}

	dispatchInterface := func(e edgeEntry, srcSym symEntry) bool {
		if e.DstQualifier == "" {
			return false
		}
		impls := collectImplementors(e.DstQualifier, interfacesToImpls)
		if len(impls) == 0 {
			return false
		}
		for _, implName := range impls {
			for _, implSym := range byParentAndName[implName+"::"+e.DstName] {
				if implSym.Repo != srcSym.Repo {
					continue
				}
				key := [3]int64{e.SrcID, implSym.ID, 1}
				if !existingEdge[key] {
					existingEdge[key] = true
					insDispatch.BindInt64(1, e.SrcID)
					insDispatch.BindInt64(2, implSym.ID)
					insDispatch.BindText(3, implSym.Name)
					insDispatch.BindText(4, implName)
					insDispatch.BindText(5, "calls_interface")
					insDispatch.BindText(6, "interface_dispatched")
					insDispatch.BindInt64(7, e.FileID)
					insDispatch.BindInt(8, e.Line)
					insDispatch.BindText(9, e.CallExpr)
					insDispatch.BindBool(10, e.IsInTryCatch)
					_ = insDispatch.ExecStep()
					resolvedCount++
				}
			}
		}
		return true
	}

	for _, e := range edges {
		srcSym, hasSrc := syms[e.SrcID]
		if !hasSrc {
			continue
		}
		if e.DstID > 0 {
			dstSym, hasDst := syms[e.DstID]
			if hasDst {
				// Always re-evaluate Pass C on interface call sites so newly added implementors
				// are dispatched even when the caller file was unchanged in --incremental mode.
				if e.EdgeKind == "calls_interface" && e.DstQualifier != "" && (interfaceNames[e.DstQualifier] || dstSym.ParentName == e.DstQualifier && interfaceNames[dstSym.ParentName]) {
					dispatchInterface(e, srcSym)
				}
				continue
			}
			// Defensive: if dst_symbol_id is missing from symbols, treat as unresolved and re-resolve.
			e.DstID = 0
		}

		// Inheritance / implementation edges
		if e.EdgeKind == "inherits" || e.EdgeKind == "implements" {
			if cands := containersByName[e.DstName]; len(cands) > 0 {
				best := pickBestCandidate(srcSym, cands)
				updStmt.BindInt64(1, best.ID)
				updStmt.BindText(2, "resolved")
				updStmt.BindInt64(3, e.EdgeID)
				if err := updStmt.ExecStep(); err == nil {
					resolvedCount++
				}
			}
			continue
		}

		var dstID int64
		status := "resolved"

		// Pass B: Qualified call (e.g. Lib.fn, IVault.transform, super.fn, mod::fn)
		if e.DstQualifier != "" && e.DstQualifier != "this" && e.DstQualifier != "self" && e.DstQualifier != "Self" {
			if e.DstQualifier == "super" {
				dstID = findInAncestors(srcSym.ParentName, e.DstName, srcSym.Repo, containersByName, byParentAndName)
			} else {
				if cands := byParentAndName[e.DstQualifier+"::"+e.DstName]; len(cands) > 0 {
					dstID = pickBestCandidate(srcSym, cands).ID
				}
				// Pass C: Interface/Trait dispatch to concrete implementors
				if dispatchInterface(e, srcSym) && e.EdgeKind == "calls_interface" {
					status = "interface_dispatched"
				}
			}
		}

		// Pass A: Same container or C3-inherited bases
		if dstID == 0 && srcSym.ParentName != "" {
			if cands := byParentAndName[srcSym.ParentName+"::"+e.DstName]; len(cands) > 0 {
				dstID = pickBestCandidate(srcSym, cands).ID
			}
			if dstID == 0 {
				dstID = findInAncestors(srcSym.ParentName, e.DstName, srcSym.Repo, containersByName, byParentAndName)
			}
		}

		// Pass D: Same file or same repo/language fallback (especially NEAR callbacks & Move/Rust/Go helpers)
		if dstID == 0 {
			if cands := byRepoAndName[srcSym.Repo+"::"+e.DstName]; len(cands) > 0 {
				var filtered []symEntry
				for _, c := range cands {
					if c.Language == srcSym.Language && c.Kind != "state_var" && c.Kind != "constant" {
						filtered = append(filtered, c)
					}
				}
				if len(filtered) > 0 {
					dstID = pickBestCandidate(srcSym, filtered).ID
				}
			}
		}

		if dstID > 0 {
			updStmt.BindInt64(1, dstID)
			updStmt.BindText(2, status)
			updStmt.BindInt64(3, e.EdgeID)
			if err := updStmt.ExecStep(); err == nil {
				resolvedCount++
			}
		}
	}

	if err := db.Exec(`COMMIT`); err != nil {
		return resolvedCount, err
	}
	return resolvedCount, nil
}

func pickBestCandidate(src symEntry, cands []symEntry) symEntry {
	for _, c := range cands {
		if c.FileID == src.FileID && c.ID != src.ID {
			return c
		}
	}
	for _, c := range cands {
		if c.Repo == src.Repo && c.Language == src.Language {
			return c
		}
	}
	return cands[0]
}

func findInAncestors(containerName, methodName, repo string, containers map[string][]symEntry, byParent map[string][]symEntry) int64 {
	visited := map[string]bool{containerName: true}
	queue := []string{containerName}
	for len(queue) > 0 {
		cur := queue[0]
		queue = queue[1:]
		for _, c := range containers[cur] {
			if c.Repo != repo {
				continue
			}
			for _, b := range c.Bases {
				if !visited[b] {
					visited[b] = true
					queue = append(queue, b)
					for _, m := range byParent[b+"::"+methodName] {
						if m.Repo == repo {
							return m.ID
						}
					}
				}
			}
		}
	}
	// Fallback ignoring repo filter if bases span packages
	visited = map[string]bool{containerName: true}
	queue = []string{containerName}
	for len(queue) > 0 {
		cur := queue[0]
		queue = queue[1:]
		for _, c := range containers[cur] {
			for _, b := range c.Bases {
				if !visited[b] {
					visited[b] = true
					queue = append(queue, b)
					for _, m := range byParent[b+"::"+methodName] {
						return m.ID
					}
				}
			}
		}
	}
	return 0
}

// NormalizeIdent lowers and strips separators for fuzzy symbol matching.
func NormalizeIdent(s string) string {
	return strings.ToLower(strings.TrimSpace(s))
}

func collectImplementors(iface string, interfacesToImpls map[string][]string) []string {
	direct := interfacesToImpls[iface]
	if len(direct) == 0 {
		return nil
	}
	visited := map[string]bool{iface: true}
	var out []string
	var queue []string
	for _, c := range direct {
		if !visited[c] {
			visited[c] = true
			out = append(out, c)
			queue = append(queue, c)
		}
	}
	for len(queue) > 0 {
		cur := queue[0]
		queue = queue[1:]
		for _, nxt := range interfacesToImpls[cur] {
			if !visited[nxt] {
				visited[nxt] = true
				out = append(out, nxt)
				queue = append(queue, nxt)
			}
		}
	}
	return out
}

// PropagateAuthGuards propagates authentication/authorization guards across internal helper
// calls (e.g. setSecretViaHelper -> _checkOwner) and persists is_unprivileged_callable = 0.
func PropagateAuthGuards(db *store.DB) (int, error) {
	authFns := make(map[int64]bool)
	var queue []int64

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
		gKind := gst.ColText(1)
		gName := gst.ColText(2)
		role := gst.ColText(3)
		cond := gst.ColText(4)
		if role != "" || gKind == "access_control" || gKind == "signer_check" || gKind == "move_cap" || isAuthGuardString(gName, cond) {
			if !authFns[fid] {
				authFns[fid] = true
				queue = append(queue, fid)
			}
		}
	}
	_ = gst.Finalize()

	if len(authFns) == 0 {
		return 0, nil
	}

	isLibrary := make(map[string]bool)
	symVis := make(map[int64]string)
	symParent := make(map[int64]string)
	symUnpriv := make(map[int64]bool)

	sst, err := db.Prepare(`SELECT symbol_id, kind, name, parent_name, visibility, is_unprivileged_callable FROM symbols`)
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
		kind := sst.ColText(1)
		name := sst.ColText(2)
		parent := sst.ColText(3)
		vis := sst.ColText(4)
		unpriv := sst.ColInt(5) != 0
		if kind == "library" {
			isLibrary[name] = true
		}
		symVis[id] = vis
		symParent[id] = parent
		symUnpriv[id] = unpriv
	}
	_ = sst.Finalize()

	callersOf := make(map[int64][]int64)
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
			callersOf[dst] = append(callersOf[dst], src)
		}
	}
	_ = est.Finalize()

	// Multi-hop reverse BFS from auth-guarded helpers/modifiers to callers
	for len(queue) > 0 {
		cur := queue[0]
		queue = queue[1:]
		for _, caller := range callersOf[cur] {
			if !authFns[caller] {
				authFns[caller] = true
				queue = append(queue, caller)
			}
		}
	}

	var toUpdate []int64
	for fid := range authFns {
		if symUnpriv[fid] {
			toUpdate = append(toUpdate, fid)
		}
	}
	if len(toUpdate) == 0 {
		return 0, nil
	}

	if err := db.Exec(`BEGIN IMMEDIATE`); err != nil {
		return 0, err
	}
	upd, err := db.Prepare(`UPDATE symbols SET is_unprivileged_callable = 0 WHERE symbol_id = ?`)
	if err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}
	defer upd.Finalize()

	updated := 0
	for _, fid := range toUpdate {
		upd.BindInt64(1, fid)
		if err := upd.ExecStep(); err == nil {
			updated++
		}
	}
	if err := db.Exec(`COMMIT`); err != nil {
		return updated, err
	}
	return updated, nil
}

func isAuthGuardString(name, cond string) bool {
	l := strings.ToLower(name + " " + cond)
	authKeywords := []string{
		"only", "owner", "admin", "role", "auth", "acl", "access_control",
		"governance", "guardian", "relayer", "trusted", "private", "signer",
		"has_one", "authority", "sender ==", "sender==", "msg.sender ==", "msg.sender==",
		"caller ==", "caller==", "get_caller_address", "equal_slices", "assert_only_role",
		"require_keys_eq", "check_owner", "is_owner", "operator", "manager", "pauser",
		"bridge_admin", "dao", "multisig", "timelock", "minter", "controller",
	}
	for _, kw := range authKeywords {
		if strings.Contains(l, kw) {
			return true
		}
	}
	return false
}
