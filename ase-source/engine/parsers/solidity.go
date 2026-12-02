package parsers

import (
	"regexp"
	"strings"

	"ase/ir"
	"ase/lexer"
)

var reERC7201 = regexp.MustCompile(`@custom:storage-location\s+(erc7201:[^\s*]+)`)

func parseSolidity(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	toks := lexer.Scan(src, lexer.DefaultConfig("solidity"))
	statesByContract := make(map[string]map[string]bool)
	basesByContract := make(map[string][]string)

	// Scan ERC-7201 comments mapped by line number (comment just above struct/contract)
	erc7201ByLine := make(map[int]string)
	srcLines := strings.Split(string(src), "\n")
	for idx, lineText := range srcLines {
		if m := reERC7201.FindStringSubmatch(lineText); len(m) == 2 {
			erc7201ByLine[idx+1] = m[1]
			erc7201ByLine[idx+2] = m[1]
			erc7201ByLine[idx+3] = m[1]
		}
	}

	n := len(toks)
	i := 0
	for i < n {
		t := toks[i]
		if t.Text == "import" {
			end := findStmtEnd(toks, i)
			impText := lexer.JoinRange(toks, i, end)
			var impPath string
			var names []string
			for k := i + 1; k < end; k++ {
				if toks[k].Kind == lexer.TokString {
					impPath = lexer.Unquote(toks[k].Text)
				} else if toks[k].Kind == lexer.TokIdent && toks[k].Text != "from" && toks[k].Text != "as" {
					names = append(names, toks[k].Text)
				}
			}
			if impPath != "" || len(names) > 0 {
				ctx.addImport(impPath, "", names, t.Line)
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					DstName:          impPath,
					DstQualifier:     strings.Join(names, ","),
					EdgeKind:         "imports",
					ResolutionStatus: "external_unknown",
					Line:             t.Line,
					CallExpr:         impText,
				})
			}
			i = end + 1
			continue
		}

		if t.Text == "pragma" || t.Text == "using" {
			end := findStmtEnd(toks, i)
			i = end + 1
			continue
		}

		// File-level UDVT: type Price is uint128;
		if nextIdx, ok := parseSolidityUDVT(ctx, "", toks, i, n); ok {
			i = nextIdx
			continue
		}

		// File-level struct Name { ... }
		if t.Text == "struct" && i+2 < n && toks[i+1].Kind == lexer.TokIdent && toks[i+2].Text == "{" {
			sName := toks[i+1].Text
			closeIdx := lexer.FindMatching(toks, i+2)
			members := parseSolidityStructMembers(toks, i+3, closeIdx)
			ns := erc7201ByLine[t.Line]
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:       makeFQN(ctx.repo, "", sName),
				Name:      sName,
				Kind:      "struct",
				Language:  ctx.lang,
				VMFamily:  ctx.vm,
				Repo:      ctx.repo,
				StartLine: t.Line,
				EndLine:   toks[closeIdx].Line,
				Meta:      map[string]any{"fields": members, "erc7201": ns},
			})
			i = closeIdx + 1
			continue
		}

		// File-level enum Name { ... }
		if t.Text == "enum" && i+2 < n && toks[i+1].Kind == lexer.TokIdent && toks[i+2].Text == "{" {
			eName := toks[i+1].Text
			closeIdx := lexer.FindMatching(toks, i+2)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:       makeFQN(ctx.repo, "", eName),
				Name:      eName,
				Kind:      "enum",
				Language:  ctx.lang,
				VMFamily:  ctx.vm,
				Repo:      ctx.repo,
				StartLine: t.Line,
				EndLine:   toks[closeIdx].Line,
			})
			i = closeIdx + 1
			continue
		}

		// Contract / Interface / Library
		isAbstract := false
		startIdx := i
		if t.Text == "abstract" && i+1 < n && toks[i+1].Text == "contract" {
			isAbstract = true
			i++
			t = toks[i]
		}
		if t.Text == "contract" || t.Text == "interface" || t.Text == "library" {
			kind := t.Text
			if i+1 < n && toks[i+1].Kind == lexer.TokIdent {
				name := toks[i+1].Text
				// Find `{`
				braceIdx := i + 2
				var bases []string
				for braceIdx < n && toks[braceIdx].Text != "{" && toks[braceIdx].Text != ";" {
					if toks[braceIdx].Text == "is" {
						k := braceIdx + 1
						for k < n && toks[k].Text != "{" {
							if toks[k].Kind == lexer.TokIdent {
								bases = append(bases, toks[k].Text)
							}
							k++
						}
						braceIdx = k
						break
					}
					braceIdx++
				}
				if braceIdx < n && toks[braceIdx].Text == "{" {
					closeIdx := lexer.FindMatching(toks, braceIdx)
					fqn := makeFQN(ctx.repo, "", name)
					var decs []string
					if isAbstract {
						decs = append(decs, "abstract")
					}
					if ns, ok := erc7201ByLine[toks[startIdx].Line]; ok {
						decs = append(decs, ns)
					}
					sym := ir.SymbolIR{
						FQN:        fqn,
						Name:       name,
						Kind:       kind,
						Language:   ctx.lang,
						VMFamily:   ctx.vm,
						Repo:       ctx.repo,
						Decorators: decs,
						Bases:      bases,
						StartLine:  toks[startIdx].Line,
						EndLine:    toks[closeIdx].Line,
					}
					ctx.fir.Symbols = append(ctx.fir.Symbols, sym)
					if kind == "interface" {
						ctx.interfaces[name] = true
					} else {
						ctx.contracts[name] = true
					}
					for _, b := range bases {
						ek := "inherits"
						if ctx.interfaces[b] || (strings.HasPrefix(b, "I") && len(b) > 1 && b[1] >= 'A' && b[1] <= 'Z') {
							ek = "implements"
						}
						ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
							SrcFQN:           fqn,
							DstName:          b,
							EdgeKind:         ek,
							ResolutionStatus: "external_unknown",
							Line:             toks[startIdx].Line,
							CallExpr:         "is " + b,
						})
					}
					basesByContract[name] = bases
					parseSolidityContainerBody(ctx, name, kind, toks, braceIdx+1, closeIdx, erc7201ByLine, statesByContract, basesByContract)
					i = closeIdx + 1
					continue
				}
			}
		}
		i++
	}
	return ctx.fir
}

func findStmtEnd(toks []lexer.Token, start int) int {
	depth := 0
	for k := start; k < len(toks); k++ {
		switch toks[k].Text {
		case "(", "[", "{":
			depth++
		case ")", "]", "}":
			if depth > 0 {
				depth--
			} else if toks[k].Text == "}" {
				return k
			}
		case ";":
			if depth == 0 {
				return k
			}
		}
	}
	return len(toks) - 1
}

func parseSolidityContainerBody(ctx *parseCtx, containerName, containerKind string, toks []lexer.Token, start, end int, erc7201ByLine map[int]string, statesByContract map[string]map[string]bool, basesByContract map[string][]string) {
	localStates := make(map[string]bool)
	seedInheritedStates(containerName, localStates, statesByContract, basesByContract, make(map[string]bool))
	statesByContract[containerName] = localStates
	localStructs := make(map[string][]ir.StructMemberIR)

	i := start
	for i < end {
		t := toks[i]

		// struct Name { ... }
		if t.Text == "struct" && i+2 < end && toks[i+1].Kind == lexer.TokIdent && toks[i+2].Text == "{" {
			sName := toks[i+1].Text
			closeIdx := lexer.FindMatching(toks, i+2)
			members := parseSolidityStructMembers(toks, i+3, closeIdx)
			localStructs[sName] = members
			ns := erc7201ByLine[t.Line]
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        makeFQN(ctx.repo, containerName, sName),
				Name:       sName,
				Kind:       "struct",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: containerName,
				StartLine:  t.Line,
				EndLine:    toks[closeIdx].Line,
				Meta:       map[string]any{"fields": members, "erc7201": ns},
			})
			i = closeIdx + 1
			continue
		}

		// enum Name { ... }
		if t.Text == "enum" && i+2 < end && toks[i+1].Kind == lexer.TokIdent && toks[i+2].Text == "{" {
			eName := toks[i+1].Text
			closeIdx := lexer.FindMatching(toks, i+2)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        makeFQN(ctx.repo, containerName, eName),
				Name:       eName,
				Kind:       "enum",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: containerName,
				StartLine:  t.Line,
				EndLine:    toks[closeIdx].Line,
			})
			i = closeIdx + 1
			continue
		}

		// event Name(...)
		if t.Text == "event" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			evName := toks[i+1].Text
			stmtEnd := findStmtEnd(toks, i)
			sig := lexer.JoinRange(toks, i+1, stmtEnd)
			fqn := makeFQN(ctx.repo, containerName, evName)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        fqn,
				Name:       evName,
				Kind:       "event",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: containerName,
				Signature:  sig,
				StartLine:  t.Line,
				EndLine:    toks[stmtEnd].Line,
			})
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "evm_event_ts",
				Role:       "producer",
				SymbolFQN:  fqn,
				SymbolName: evName,
				SharedKey:  evName,
				Signature:  sig,
				Line:       t.Line,
			})
			i = stmtEnd + 1
			continue
		}

		// error Name(...)
		if t.Text == "error" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			errName := toks[i+1].Text
			stmtEnd := findStmtEnd(toks, i)
			sig := lexer.JoinRange(toks, i+1, stmtEnd)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        makeFQN(ctx.repo, containerName, errName),
				Name:       errName,
				Kind:       "error",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: containerName,
				Signature:  sig,
				StartLine:  t.Line,
				EndLine:    toks[stmtEnd].Line,
			})
			i = stmtEnd + 1
			continue
		}

		// using X for Y;
		if t.Text == "using" {
			stmtEnd := findStmtEnd(toks, i)
			i = stmtEnd + 1
			continue
		}

		// type Price is uint128; (UDVT)
		if nextIdx, ok := parseSolidityUDVT(ctx, containerName, toks, i, end); ok {
			i = nextIdx
			continue
		}

		// function / constructor / fallback / receive / modifier
		if t.Text == "function" || t.Text == "constructor" || t.Text == "fallback" || t.Text == "receive" || t.Text == "modifier" {
			nextIdx := parseSolidityCallable(ctx, containerName, containerKind, toks, i, end, localStates)
			i = nextIdx
			continue
		}

		// State variable declaration (only in contract/library, terminated by ;)
		if containerKind != "interface" {
			stmtEnd := findStmtEnd(toks, i)
			if stmtEnd > i && stmtEnd < end && toks[stmtEnd].Text == ";" {
				if sv, sf, ok := parseSolidityStateVar(ctx, containerName, toks, i, stmtEnd, localStructs); ok {
					ctx.fir.Symbols = append(ctx.fir.Symbols, sv)
					if sf != nil {
						ctx.fir.Storage = append(ctx.fir.Storage, *sf)
						localStates[sv.Name] = true
						ctx.stateNames[sv.Name] = containerName
					}
					i = stmtEnd + 1
					continue
				}
			}
		}

		i++
	}
}

func parseSolidityStructMembers(toks []lexer.Token, start, end int) []ir.StructMemberIR {
	var out []ir.StructMemberIR
	i := start
	for i < end {
		stmtEnd := findStmtEnd(toks, i)
		if stmtEnd > end {
			stmtEnd = end
		}
		if stmtEnd-i >= 2 {
			varName := toks[stmtEnd-1].Text
			varType := lexer.JoinRange(toks, i, stmtEnd-1)
			if toks[stmtEnd-1].Kind == lexer.TokIdent && varType != "" {
				out = append(out, ir.StructMemberIR{
					Name: varName,
					Type: varType,
					Line: toks[i].Line,
				})
			}
		}
		i = stmtEnd + 1
	}
	return out
}

func parseSolidityStateVar(ctx *parseCtx, containerName string, toks []lexer.Token, start, stmtEnd int, localStructs map[string][]ir.StructMemberIR) (ir.SymbolIR, *ir.StorageFieldIR, bool) {
	// Skip stray blocks
	for k := start; k < stmtEnd; k++ {
		if toks[k].Text == "{" {
			return ir.SymbolIR{}, nil, false
		}
	}
	eqIdx := stmtEnd
	for k := start; k < stmtEnd; k++ {
		if toks[k].Text == "=" {
			eqIdx = k
			break
		}
	}
	if eqIdx <= start+1 {
		return ir.SymbolIR{}, nil, false
	}
	nameTok := toks[eqIdx-1]
	if nameTok.Kind != lexer.TokIdent {
		return ir.SymbolIR{}, nil, false
	}
	varName := nameTok.Text
	vis := "internal"
	isConst := false
	isImmut := false
	typeTokens := make([]lexer.Token, 0, eqIdx-start)
	for k := start; k < eqIdx-1; k++ {
		txt := toks[k].Text
		switch txt {
		case "public", "private", "internal":
			vis = txt
		case "constant":
			isConst = true
		case "immutable":
			isImmut = true
		case "override", "transient":
			// modifier on var, exclude from raw type
		default:
			typeTokens = append(typeTokens, toks[k])
		}
	}
	if len(typeTokens) == 0 {
		return ir.SymbolIR{}, nil, false
	}
	varType := lexer.JoinRange(typeTokens, 0, len(typeTokens))
	kind := "state_var"
	if isConst {
		kind = "constant"
	}
	fqn := makeFQN(ctx.repo, containerName, varName)

	// Detect domain separator string constants for bridge_domain_sep
	if isConst && eqIdx+1 < stmtEnd {
		for k := eqIdx + 1; k < stmtEnd; k++ {
			if toks[k].Kind == lexer.TokString {
				lit := lexer.Unquote(toks[k].Text)
				if len(lit) >= 3 && (strings.Contains(strings.ToUpper(varName), "DOMAIN") || strings.Contains(strings.ToUpper(varName), "NAME") || strings.Contains(strings.ToUpper(varName), "PROTOCOL") || strings.Contains(strings.ToUpper(varName), "SIGN")) {
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "bridge_domain_sep",
						Role:       "producer",
						SymbolFQN:  fqn,
						SymbolName: varName,
						SharedKey:  lit,
						Line:       nameTok.Line,
					})
				}
			}
		}
	}

	sym := ir.SymbolIR{
		FQN:        fqn,
		Name:       varName,
		Kind:       kind,
		Language:   ctx.lang,
		VMFamily:   ctx.vm,
		Repo:       ctx.repo,
		ParentName: containerName,
		Visibility: vis,
		Signature:  varType + " " + varName,
		StartLine:  toks[start].Line,
		EndLine:    toks[stmtEnd].Line,
		Meta: map[string]any{
			"constant":  isConst,
			"immutable": isImmut,
			"type":      varType,
		},
	}

	if isConst || isImmut {
		return sym, nil, true
	}

	sf := &ir.StorageFieldIR{
		ContractName:      containerName,
		Language:          ctx.lang,
		VMFamily:          ctx.vm,
		VarName:           varName,
		VarType:           varType,
		IsConstantOrImmut: false,
		StructFields:      localStructs[strings.TrimSpace(varType)],
		Line:              nameTok.Line,
	}
	if strings.Contains(varName, "__gap") {
		sf.StorageNamespace = "upgrade_gap"
	}
	return sym, sf, true
}

func parseSolidityCallable(ctx *parseCtx, containerName, containerKind string, toks []lexer.Token, start, end int, localStates map[string]bool) int {
	kw := toks[start].Text
	fnName := kw
	idx := start + 1
	if kw == "function" || kw == "modifier" {
		if idx < end && toks[idx].Kind == lexer.TokIdent {
			fnName = toks[idx].Text
			idx++
		} else if kw == "function" {
			fnName = "fallback"
		}
	}

	// Parameter list (...)
	sigStart := idx
	if idx < end && toks[idx].Text == "(" {
		idx = lexer.FindMatching(toks, idx) + 1
	}
	paramText := lexer.JoinRange(toks, sigStart, idx)

	// Modifiers, visibility, mutability, returns until `{` or `;`
	vis := "public"
	if kw == "modifier" {
		vis = "internal"
	}
	mutability := ""
	var modifiers []string
	var returnsText string

	bodyStart := idx
	for bodyStart < end && toks[bodyStart].Text != "{" && toks[bodyStart].Text != ";" {
		tok := toks[bodyStart]
		switch tok.Text {
		case "public", "external", "internal", "private":
			vis = tok.Text
		case "view", "pure", "payable":
			mutability = tok.Text
		case "virtual", "override":
			// ignore as modifier
		case "returns":
			if bodyStart+1 < end && toks[bodyStart+1].Text == "(" {
				closeR := lexer.FindMatching(toks, bodyStart+1)
				returnsText = lexer.JoinRange(toks, bodyStart+1, closeR+1)
				bodyStart = closeR
			}
		default:
			if tok.Kind == lexer.TokIdent {
				modName := tok.Text
				modExpr := modName
				if bodyStart+1 < end && toks[bodyStart+1].Text == "(" {
					closeM := lexer.FindMatching(toks, bodyStart+1)
					modExpr = lexer.JoinRange(toks, bodyStart, closeM+1)
					bodyStart = closeM
				}
				modifiers = append(modifiers, modName)
				fqn := makeFQN(ctx.repo, containerName, fnName)
				gKind := "modifier"
				if isReentrancyGuardName(modName) {
					gKind = "reentrancy_lock"
				} else if isPauseGuardName(modName, "") {
					gKind = "pause_check"
				}
				role := ""
				if isAuthGuardName(modName, modExpr) {
					role = modName
				}
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:     fqn,
					GuardKind:       gKind,
					GuardName:       modName,
					ConditionExpr:   modExpr,
					RoleOrAuthority: role,
					Line:            tok.Line,
				})
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fqn,
					DstName:          modName,
					EdgeKind:         "calls",
					ResolutionStatus: "external_unknown",
					Line:             tok.Line,
					CallExpr:         modExpr,
				})
			}
		}
		bodyStart++
	}

	endLine := toks[minInt(bodyStart, end-1)].Line
	bodyClose := bodyStart
	if bodyStart < end && toks[bodyStart].Text == "{" {
		bodyClose = lexer.FindMatching(toks, bodyStart)
		endLine = toks[bodyClose].Line
	}

	fqn := makeFQN(ctx.repo, containerName, fnName)
	kind := "function"
	if kw == "modifier" {
		kind = "modifier"
	}
	isEntry := (vis == "external" || vis == "public") && kind == "function" && containerKind != "interface"
	if kw == "receive" || kw == "fallback" || kw == "constructor" {
		if kw != "constructor" {
			isEntry = containerKind != "interface"
		}
	}

	sig := fnName + paramText
	if returnsText != "" {
		sig += " returns " + returnsText
	}

	// Analyze body first so we know all inline guards for is_unprivileged_callable
	if bodyStart < end && toks[bodyStart].Text == "{" {
		analyzeSolidityBody(ctx, containerName, fqn, toks, bodyStart+1, bodyClose, localStates, false)
	}

	hasAuth := false
	for _, g := range ctx.fir.Guards {
		if g.FunctionFQN == fqn && (g.RoleOrAuthority != "" || isAuthGuardName(g.GuardName, g.ConditionExpr)) {
			hasAuth = true
			break
		}
	}

	decs := append([]string(nil), modifiers...)
	if mutability != "" {
		decs = append(decs, mutability)
	}

	sym := ir.SymbolIR{
		FQN:                    fqn,
		Name:                   fnName,
		Kind:                   kind,
		Language:               ctx.lang,
		VMFamily:               ctx.vm,
		Repo:                   ctx.repo,
		ParentName:             containerName,
		Visibility:             vis,
		Signature:              sig,
		Decorators:             decs,
		StartLine:              toks[start].Line,
		EndLine:                endLine,
		IsEntrypoint:           isEntry,
		IsUnprivilegedCallable: isEntry && !hasAuth,
		Meta:                   map[string]any{"mutability": mutability},
	}
	ctx.fir.Symbols = append(ctx.fir.Symbols, sym)

	if isEntry && fnName != "constructor" && fnName != "receive" && fnName != "fallback" {
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "evm_abi_ts",
			Role:       "producer",
			SymbolFQN:  fqn,
			SymbolName: fnName,
			SharedKey:  fnName,
			Signature:  sig,
			Line:       toks[start].Line,
			Details:    map[string]any{"contract": containerName, "param_count": countCommaArgs(paramText)},
		})
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "shell_cast_abi",
			Role:       "producer",
			SymbolFQN:  fqn,
			SymbolName: fnName,
			SharedKey:  fnName,
			Signature:  sig,
			Line:       toks[start].Line,
		})
	}

	if bodyClose < end {
		return bodyClose + 1
	}
	return end
}

func analyzeSolidityBody(ctx *parseCtx, containerName, fnFQN string, toks []lexer.Token, start, end int, localStates map[string]bool, inTryCatch bool) {
	fnHasGuard := false
	guardSummary := ""
	for _, g := range ctx.fir.Guards {
		if g.FunctionFQN == fnFQN {
			fnHasGuard = true
			if guardSummary == "" {
				guardSummary = g.GuardName
			}
		}
	}

	for i := start; i < end; i++ {
		t := toks[i]

		// try { ... } catch { ... }
		if t.Text == "try" {
			// find `{` of try block
			b := i + 1
			for b < end && toks[b].Text != "{" {
				b++
			}
			if b < end && toks[b].Text == "{" {
				// Analyze the call in try header with inTryCatch=true
				analyzeSolidityBody(ctx, containerName, fnFQN, toks, i+1, b, localStates, true)
				closeTry := lexer.FindMatching(toks, b)
				analyzeSolidityBody(ctx, containerName, fnFQN, toks, b+1, closeTry, localStates, true)
				i = closeTry
				continue
			}
		}

		// assembly { ... }
		if t.Text == "assembly" && i+1 < end && toks[i+1].Text == "{" {
			closeAsm := lexer.FindMatching(toks, i+1)
			for k := i + 2; k < closeAsm; k++ {
				switch toks[k].Text {
				case "sstore":
					ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
						FunctionFQN:   fnFQN,
						StateName:     "assembly_slot",
						ContainerName: containerName,
						OpKind:        "write",
						IsGuarded:     fnHasGuard,
						GuardSummary:  guardSummary,
						Line:          toks[k].Line,
						Snippet:       "assembly sstore",
					})
				case "sload":
					ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
						FunctionFQN:   fnFQN,
						StateName:     "assembly_slot",
						ContainerName: containerName,
						OpKind:        "read",
						IsGuarded:     fnHasGuard,
						GuardSummary:  guardSummary,
						Line:          toks[k].Line,
						Snippet:       "assembly sload",
					})
				case "delegatecall", "call", "staticcall":
					ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
						SrcFQN:           fnFQN,
						DstName:          toks[k].Text,
						DstQualifier:     "assembly",
						EdgeKind:         "calls_external",
						ResolutionStatus: "dynamic",
						Line:             toks[k].Line,
						CallExpr:         "assembly " + toks[k].Text,
						IsInTryCatch:     inTryCatch,
					})
					if k+1 < closeAsm && toks[k+1].Text == "(" {
						argEnd := lexer.FindMatching(toks, k+1)
						if argEnd > closeAsm {
							argEnd = closeAsm
						}
						for a := k + 2; a < argEnd; a++ {
							if addrLower, ok := normalizeCustomHex40Addr(toks[a].Text); ok {
								ctx.addSeamHint(ir.SeamHintIR{
									SeamKind:   "evm_precompile",
									Role:       "consumer",
									SymbolFQN:  fnFQN,
									SymbolName: addrLower,
									SharedKey:  addrLower,
									Signature:  "assembly " + toks[k].Text,
									Line:       toks[k].Line,
								})
							}
						}
					}
				}
			}
			i = closeAsm
			continue
		}

		// require(...) / assert(...)
		if (t.Text == "require" || t.Text == "assert") && i+1 < end && toks[i+1].Text == "(" {
			cond, closeP := extractBalancedExpr(toks, i+1)
			gKind := "require"
			if t.Text == "assert" {
				gKind = "assert"
			}
			if isPauseGuardName(t.Text, cond) {
				gKind = "pause_check"
			}
			role := ""
			if isAuthGuardName(t.Text, cond) {
				role = cond
			}
			ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
				FunctionFQN:     fnFQN,
				GuardKind:       gKind,
				GuardName:       t.Text,
				ConditionExpr:   cond,
				RoleOrAuthority: role,
				Line:            t.Line,
			})
			fnHasGuard = true
			if guardSummary == "" {
				guardSummary = t.Text
			}
			i = closeP
			continue
		}

		// revert Err(...)
		if t.Text == "revert" {
			errName := ""
			if i+1 < end && toks[i+1].Kind == lexer.TokIdent {
				errName = toks[i+1].Text
			}
			cond := extractPrecedingIfCond(toks, i, start)
			role := ""
			if isAuthGuardName(errName, cond) {
				role = errName
				if role == "" {
					role = cond
				}
			}
			ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
				FunctionFQN:     fnFQN,
				GuardKind:       "revert_if",
				GuardName:       errName,
				ConditionExpr:   cond,
				RoleOrAuthority: role,
				ErrorName:       errName,
				Line:            t.Line,
			})
			continue
		}

		// emit Event(...)
		if t.Text == "emit" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			evName := toks[i+1].Text
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          evName,
				EdgeKind:         "emits",
				ResolutionStatus: "external_unknown",
				Line:             t.Line,
				CallExpr:         "emit " + evName,
				IsInTryCatch:     inTryCatch,
			})
			continue
		}

		// Call expressions: X(...) or Qual.X(...) or Iface(addr).X(...)
		if t.Kind == lexer.TokIdent && i+1 < end && toks[i+1].Text == "(" && !isControlKeyword(t.Text) {
			// Check if this is `Iface(addr).method(...)` -> skip `Iface` here or treat `.method` as interface call
			closeP := lexer.FindMatching(toks, i+1)
			if closeP+2 < end && toks[closeP+1].Text == "." && toks[closeP+2].Kind == lexer.TokIdent && closeP+3 < end && toks[closeP+3].Text == "(" {
				// Interface / cast call: Iface(expr).method(...)
				ifaceName := t.Text
				methodName := toks[closeP+2].Text
				callClose := lexer.FindMatching(toks, closeP+3)
				callExpr := lexer.JoinRange(toks, i, callClose+1)
				ek := "calls_external"
				rs := "external_unknown"
				if ctx.interfaces[ifaceName] || (strings.HasPrefix(ifaceName, "I") && len(ifaceName) > 1 && ifaceName[1] >= 'A' && ifaceName[1] <= 'Z') {
					ek = "calls_interface"
					rs = "interface_dispatched"
				}
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          methodName,
					DstQualifier:     ifaceName,
					EdgeKind:         ek,
					ResolutionStatus: rs,
					Line:             t.Line,
					CallExpr:         callExpr,
					IsInTryCatch:     inTryCatch,
				})
				if vop := classifyValueOp(methodName, ""); vop != "" {
					ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
						FunctionFQN:   fnFQN,
						StateName:     ifaceName + "." + methodName,
						ContainerName: containerName,
						OpKind:        vop,
						ValueSource:   detectValueSource(callExpr),
						ValueSink:     detectValueSink(callExpr),
						IsGuarded:     fnHasGuard,
						GuardSummary:  guardSummary,
						Line:          t.Line,
						Snippet:       callExpr,
					})
				}
				i = callClose
				continue
			}

			qualifier := ""
			edgeKind := "calls"
			if i >= 2 && toks[i-1].Text == "." && toks[i-2].Kind == lexer.TokIdent {
				qualifier = toks[i-2].Text
				if qualifier == "super" {
					edgeKind = "calls"
				} else if ctx.interfaces[qualifier] || (strings.HasPrefix(qualifier, "I") && len(qualifier) > 1 && qualifier[1] >= 'A' && qualifier[1] <= 'Z') {
					edgeKind = "calls_interface"
				} else if qualifier != "this" && qualifier != "abi" {
					edgeKind = "calls_external"
				}
			}
			// Ignore cast expressions like `address(x)` or `uint256(x)`
			if isSolidityTypeCast(t.Text) {
				continue
			}
			callExpr := lexer.JoinRange(toks, i, closeP+1)
			if t.Text == "sendMessageToL2" {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "cairo_bridge",
					Role:       "consumer",
					SymbolFQN:  fnFQN,
					SymbolName: "sendMessageToL2",
					SharedKey:  "starknet_l1_to_l2",
					Signature:  callExpr,
					Line:       t.Line,
				})
			} else if t.Text == "consumeMessageFromL2" {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "cairo_bridge",
					Role:       "consumer",
					SymbolFQN:  fnFQN,
					SymbolName: "consumeMessageFromL2",
					SharedKey:  "starknet_l2_to_l1",
					Signature:  callExpr,
					Line:       t.Line,
				})
			}
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          t.Text,
				DstQualifier:     qualifier,
				EdgeKind:         edgeKind,
				ResolutionStatus: "external_unknown",
				Line:             t.Line,
				CallExpr:         callExpr,
				IsInTryCatch:     inTryCatch,
			})
			if vop := classifyValueOp(t.Text, ""); vop != "" {
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     t.Text,
					ContainerName: containerName,
					OpKind:        vop,
					ValueSource:   detectValueSource(callExpr),
					ValueSink:     detectValueSink(callExpr),
					IsGuarded:     fnHasGuard,
					GuardSummary:  guardSummary,
					Line:          t.Line,
					Snippet:       callExpr,
				})
			}
		}

		// State variable read/write tracking
		if t.Kind == lexer.TokIdent && localStates[t.Text] {
			stateName := t.Text
			// Look ahead past optional `[key]` or `.field`
			k := i + 1
			for k < end {
				if toks[k].Text == "[" {
					k = lexer.FindMatching(toks, k) + 1
				} else if toks[k].Text == "." && k+1 < end {
					k += 2
				} else {
					break
				}
			}
			op := "read"
			if k < end {
				switch toks[k].Text {
				case "=":
					op = "write"
				case "+=":
					op = "increment"
				case "-=":
					op = "decrement"
				case "++":
					op = "increment"
				case "--":
					op = "decrement"
				case "*=", "/=", "|=", "&=":
					op = "write"
				}
			}
			if i > start && toks[i-1].Text == "delete" {
				op = "delete"
			}
			if k >= 2 && toks[k-1].Text == "push" {
				op = "insert"
			} else if k >= 2 && toks[k-1].Text == "pop" {
				op = "remove"
			}
			if strings.Contains(strings.ToLower(stateName), "pause") && op != "read" {
				op = "pause"
			}
			snipEnd := minInt(end, k+6)
			snip := lexer.JoinRange(toks, i, snipEnd)
			ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
				FunctionFQN:   fnFQN,
				StateName:     stateName,
				ContainerName: containerName,
				OpKind:        op,
				ValueSource:   detectValueSource(snip),
				ValueSink:     detectValueSink(snip),
				IsGuarded:     fnHasGuard,
				GuardSummary:  guardSummary,
				Line:          t.Line,
				Snippet:       snip,
			})
			ek := "reads_state"
			if op != "read" {
				ek = "writes_state"
			}
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          stateName,
				DstQualifier:     containerName,
				EdgeKind:         ek,
				ResolutionStatus: "resolved",
				Line:             t.Line,
				CallExpr:         snip,
				IsInTryCatch:     inTryCatch,
			})
		}
	}
}

func extractPrecedingIfCond(toks []lexer.Token, revertIdx, start int) string {
	if revertIdx <= start {
		return ""
	}
	closeParen := revertIdx - 1
	if toks[closeParen].Text == "{" {
		closeParen--
	}
	if closeParen < start || toks[closeParen].Text != ")" {
		return ""
	}
	depth := 1
	for k := closeParen - 1; k >= start; k-- {
		switch toks[k].Text {
		case ")":
			depth++
		case "(":
			depth--
			if depth == 0 {
				if k > start && toks[k-1].Text == "if" {
					return lexer.JoinRange(toks, k, closeParen+1)
				}
				return ""
			}
		}
	}
	return ""
}

func isSolidityTypeCast(name string) bool {
	switch name {
	case "address", "bool", "string", "bytes", "payable", "uint", "int":
		return true
	}
	if strings.HasPrefix(name, "uint") || strings.HasPrefix(name, "int") || strings.HasPrefix(name, "bytes") {
		if len(name) <= 8 {
			return true
		}
	}
	return false
}

func countCommaArgs(paramText string) int {
	s := strings.TrimSpace(paramText)
	s = strings.TrimPrefix(s, "(")
	s = strings.TrimSuffix(s, ")")
	s = strings.TrimSpace(s)
	if s == "" {
		return 0
	}
	return strings.Count(s, ",") + 1
}

func seedInheritedStates(name string, out map[string]bool, statesByContract map[string]map[string]bool, basesByContract map[string][]string, visited map[string]bool) {
	for _, b := range basesByContract[name] {
		if visited[b] {
			continue
		}
		visited[b] = true
		for k, v := range statesByContract[b] {
			if v {
				out[k] = true
			}
		}
		seedInheritedStates(b, out, statesByContract, basesByContract, visited)
	}
}

func normalizeCustomHex40Addr(tok string) (string, bool) {
	low := strings.ToLower(strings.TrimSpace(tok))
	if len(low) != 42 || !strings.HasPrefix(low, "0x") {
		return "", false
	}
	allZeroPrefix := true
	for i := 2; i < 42; i++ {
		c := low[i]
		if !((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')) {
			return "", false
		}
		if i < 40 && c != '0' {
			allZeroPrefix = false
		}
	}
	if allZeroPrefix {
		return "", false
	}
	return low, true
}

func parseSolidityUDVT(ctx *parseCtx, containerName string, toks []lexer.Token, start, end int) (int, bool) {
	if start+4 >= end || toks[start].Text != "type" || toks[start+1].Kind != lexer.TokIdent || toks[start+2].Text != "is" {
		return start, false
	}
	stmtEnd := findStmtEnd(toks, start)
	if stmtEnd <= start+3 || stmtEnd >= end || toks[stmtEnd].Text != ";" {
		return start, false
	}
	udvtName := toks[start+1].Text
	underlying := lexer.JoinRange(toks, start+3, stmtEnd)
	if underlying == "" {
		return start, false
	}
	ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
		FQN:        makeFQN(ctx.repo, containerName, udvtName),
		Name:       udvtName,
		Kind:       "type_alias",
		Language:   ctx.lang,
		VMFamily:   ctx.vm,
		Repo:       ctx.repo,
		ParentName: containerName,
		Signature:  "type " + udvtName + " is " + underlying,
		StartLine:  toks[start].Line,
		EndLine:    toks[stmtEnd].Line,
		Meta:       map[string]any{"underlying_type": underlying},
	})
	return stmtEnd + 1, true
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
