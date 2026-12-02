package parsers

import (
	"strings"

	"ase/ir"
	"ase/lexer"
)

func parseMove(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	toks := lexer.Scan(src, lexer.DefaultConfig("move"))
	n := len(toks)
	i := 0

	var pendingAttrs []string
	currentMod := defaultContainerFromPath(meta.RelPath)

	for i < n {
		t := toks[i]

		// Attributes #[...]
		if t.Text == "#" && i+1 < n && toks[i+1].Text == "[" {
			closeB := lexer.FindMatching(toks, i+1)
			attr := lexer.JoinRange(toks, i, closeB+1)
			pendingAttrs = append(pendingAttrs, attr)
			i = closeB + 1
			continue
		}

		// module addr::name { ... }
		if t.Text == "module" && i+1 < n {
			k := i + 1
			for k < n && toks[k].Text != "{" && toks[k].Text != ";" {
				k++
			}
			modPath := lexer.JoinRange(toks, i+1, k)
			modName := modPath
			if idx := strings.LastIndex(modPath, "::"); idx >= 0 {
				modName = modPath[idx+2:]
			}
			currentMod = modName
			fqn := makeFQN(ctx.repo, "", modPath)
			endLine := toks[minInt(k, n-1)].Line
			bodyEnd := n
			if k < n && toks[k].Text == "{" {
				closeM := lexer.FindMatching(toks, k)
				endLine = toks[closeM].Line
				bodyEnd = closeM
			}
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        fqn,
				Name:       modName,
				Kind:       "module",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				Decorators: pendingAttrs,
				StartLine:  t.Line,
				EndLine:    endLine,
				Meta:       map[string]any{"full_module": modPath},
			})
			pendingAttrs = nil
			if k < n && toks[k].Text == "{" {
				parseMoveModuleBody(ctx, modName, toks, k+1, bodyEnd)
				i = bodyEnd + 1
				continue
			}
			if k < n && toks[k].Text == ";" {
				parseMoveModuleBody(ctx, modName, toks, k+1, n)
				break
			}
			i = k + 1
			continue
		}

		// Move 2024 script/module without outer braces: parse top-level items inside currentMod
		if t.Text == "use" || t.Text == "friend" || t.Text == "const" || t.Text == "struct" || t.Text == "public" || t.Text == "entry" || t.Text == "fun" || t.Text == "native" {
			parseMoveModuleBody(ctx, currentMod, toks, i, n)
			break
		}

		pendingAttrs = nil
		i++
	}
	return ctx.fir
}

func parseMoveModuleBody(ctx *parseCtx, modName string, toks []lexer.Token, start, end int) {
	var pendingAttrs []string
	i := start
	for i < end {
		t := toks[i]

		if t.Text == "#" && i+1 < end && toks[i+1].Text == "[" {
			closeB := lexer.FindMatching(toks, i+1)
			pendingAttrs = append(pendingAttrs, lexer.JoinRange(toks, i, closeB+1))
			i = closeB + 1
			continue
		}

		if t.Text == "use" {
			stmtEnd := findStmtEnd(toks, i)
			impPath := lexer.JoinRange(toks, i+1, stmtEnd)
			ctx.addImport(impPath, "", nil, t.Line)
			pendingAttrs = nil
			i = stmtEnd + 1
			continue
		}

		if t.Text == "friend" {
			stmtEnd := findStmtEnd(toks, i)
			fPath := lexer.JoinRange(toks, i+1, stmtEnd)
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           makeFQN(ctx.repo, "", modName),
				DstName:          fPath,
				EdgeKind:         "imports",
				ResolutionStatus: "external_unknown",
				Line:             t.Line,
				CallExpr:         "friend " + fPath,
			})
			pendingAttrs = nil
			i = stmtEnd + 1
			continue
		}

		if t.Text == "const" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			stmtEnd := findStmtEnd(toks, i)
			cName := toks[i+1].Text
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        makeFQN(ctx.repo, modName, cName),
				Name:       cName,
				Kind:       "constant",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: modName,
				Signature:  lexer.JoinRange(toks, i, stmtEnd),
				StartLine:  t.Line,
				EndLine:    toks[stmtEnd].Line,
			})
			pendingAttrs = nil
			i = stmtEnd + 1
			continue
		}

		// struct Name [has key, store] { ... }
		if t.Text == "struct" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			sName := toks[i+1].Text
			k := i + 2
			var abilities []string
			hasSeen := false
			for k < end && toks[k].Text != "{" && toks[k].Text != ";" {
				if toks[k].Text == "has" {
					hasSeen = true
				} else if hasSeen && toks[k].Kind == lexer.TokIdent {
					abilities = append(abilities, toks[k].Text)
				}
				k++
			}
			closeS := k
			var fields []ir.StructMemberIR
			if k < end && toks[k].Text == "{" {
				closeS = lexer.FindMatching(toks, k)
				fields = parseMoveStructFields(toks, k+1, closeS)
			}
			fqn := makeFQN(ctx.repo, modName, sName)
			isResource := false
			isEvent := false
			for _, ab := range abilities {
				if ab == "key" || ab == "store" {
					isResource = true
				}
			}
			for _, a := range pendingAttrs {
				if strings.Contains(a, "event") {
					isEvent = true
				}
			}
			symKind := "struct"
			if isEvent {
				symKind = "event"
			}
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        fqn,
				Name:       sName,
				Kind:       symKind,
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: modName,
				Decorators: pendingAttrs,
				Bases:      abilities,
				StartLine:  t.Line,
				EndLine:    toks[minInt(closeS, end-1)].Line,
				Meta:       map[string]any{"abilities": abilities, "fields": fields},
			})
			if isResource {
				abStr := strings.Join(abilities, ",")
				for idx, f := range fields {
					ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
						ContractName:       sName,
						Language:           ctx.lang,
						VMFamily:           ctx.vm,
						InheritanceC3:      abilities,
						VarName:            f.Name,
						VarType:            f.Type,
						SlotIndex:          idx,
						IsMappingOrDynamic: strings.Contains(f.Type, "Table") || strings.Contains(f.Type, "Bag") || strings.Contains(f.Type, "vector"),
						StorageNamespace:   "move:" + abStr,
						Line:               f.Line,
					})
				}
			}
			if isEvent || strings.Contains(sName, "Payload") || strings.Contains(sName, "Transfer") || strings.Contains(sName, "Metadata") {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "move_bcs_bridge",
					Role:       "producer",
					SymbolFQN:  fqn,
					SymbolName: sName,
					SharedKey:  sName,
					Line:       t.Line,
					Details:    map[string]any{"field_count": len(fields), "abilities": abilities, "module": modName, "contract": modName},
				})
			}
			pendingAttrs = nil
			i = closeS + 1
			continue
		}

		// [public [(friend|package)]] [entry] [native] fun name(...) ...
		if t.Text == "public" || t.Text == "entry" || t.Text == "native" || t.Text == "fun" {
			vis := "private"
			isEntry := false
			isTest := false
			for _, a := range pendingAttrs {
				if strings.Contains(a, "test") {
					isTest = true
				}
			}
			k := i
			foundFun := false
			for k < end && k < i+10 {
				switch toks[k].Text {
				case "public":
					vis = "public"
					if k+3 < end && toks[k+1].Text == "(" && toks[k+3].Text == ")" {
						vis = "public(" + toks[k+2].Text + ")"
						k += 3
					}
				case "entry":
					isEntry = true
					if vis == "private" {
						vis = "entry"
					}
				case "native", "inline":
					// keep scanning
				case "fun":
					foundFun = true
				default:
					if !foundFun {
						k = end
					}
				}
				if foundFun {
					break
				}
				k++
			}
			if foundFun && k+1 < end && toks[k+1].Kind == lexer.TokIdent {
				fnName := toks[k+1].Text
				pIdx := k + 2
				// Skip generic `<T: ...>`
				if pIdx < end && toks[pIdx].Text == "<" {
					pIdx = skipAngleBrackets(toks, pIdx, end)
				}
				sigStart := pIdx
				paramOpen := -1
				paramClose := -1
				if pIdx < end && toks[pIdx].Text == "(" {
					paramOpen = pIdx
					paramClose = lexer.FindMatching(toks, pIdx)
					pIdx = paramClose + 1
				}
				bIdx := pIdx
				for bIdx < end && toks[bIdx].Text != "{" && toks[bIdx].Text != ";" {
					bIdx++
				}
				sig := fnName + lexer.JoinRange(toks, sigStart, bIdx)
				closeFn := bIdx
				if bIdx < end && toks[bIdx].Text == "{" {
					closeFn = lexer.FindMatching(toks, bIdx)
				}
				fqn := makeFQN(ctx.repo, modName, fnName)
				if paramOpen >= 0 && paramClose > paramOpen {
					ctx.fir.Guards = append(ctx.fir.Guards, extractMoveCapGuards(toks, paramOpen, paramClose, fqn, t.Line)...)
				}
				if bIdx < end && toks[bIdx].Text == "{" {
					analyzeMoveBody(ctx, modName, fqn, toks, bIdx+1, closeFn)
				}
				hasAuth := false
				for _, g := range ctx.fir.Guards {
					if g.FunctionFQN == fqn && (g.RoleOrAuthority != "" || g.GuardKind == "move_cap" || isAuthGuardName(g.GuardName, g.ConditionExpr)) {
						hasAuth = true
						break
					}
				}
				entryFlag := (isEntry || vis == "public") && !isTest
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:                    fqn,
					Name:                   fnName,
					Kind:                   "function",
					Language:               ctx.lang,
					VMFamily:               ctx.vm,
					Repo:                   ctx.repo,
					ParentName:             modName,
					Visibility:             vis,
					Signature:              sig,
					Decorators:             pendingAttrs,
					StartLine:              t.Line,
					EndLine:                toks[minInt(closeFn, end-1)].Line,
					IsEntrypoint:           entryFlag,
					IsUnprivilegedCallable: entryFlag && !hasAuth,
				})
				if entryFlag {
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "move_bcs_bridge",
						Role:       "producer",
						SymbolFQN:  fqn,
						SymbolName: fnName,
						SharedKey:  fnName,
						Signature:  sig,
						Line:       t.Line,
						Details:    map[string]any{"module": modName, "contract": modName},
					})
				}
				pendingAttrs = nil
				i = closeFn + 1
				continue
			}
		}

		pendingAttrs = nil
		i++
	}
}

func parseMoveStructFields(toks []lexer.Token, start, end int) []ir.StructMemberIR {
	var fields []ir.StructMemberIR
	i := start
	for i < end {
		if toks[i].Kind == lexer.TokIdent && i+2 < end && toks[i+1].Text == ":" {
			fName := toks[i].Text
			k := i + 2
			depth := 0
			for k < end {
				if toks[k].Text == "<" || toks[k].Text == "(" || toks[k].Text == "[" {
					depth++
				} else if toks[k].Text == ">" || toks[k].Text == ")" || toks[k].Text == "]" {
					if depth > 0 {
						depth--
					}
				} else if toks[k].Text == "," && depth == 0 {
					break
				}
				k++
			}
			fType := lexer.JoinRange(toks, i+2, k)
			fields = append(fields, ir.StructMemberIR{Name: fName, Type: fType, Line: toks[i].Line})
			i = k + 1
			continue
		}
		i++
	}
	return fields
}

func analyzeMoveBody(ctx *parseCtx, modName, fnFQN string, toks []lexer.Token, start, end int) {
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

		// assert!(cond, ERR)
		if t.Text == "assert" && i+2 < end && toks[i+1].Text == "!" && toks[i+2].Text == "(" {
			cond, closeP := extractBalancedExpr(toks, i+2)
			gKind := "assert"
			if isPauseGuardName("assert", cond) {
				gKind = "pause_check"
			}
			role := ""
			if isAuthGuardName("assert", cond) {
				role = cond
			}
			ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
				FunctionFQN:     fnFQN,
				GuardKind:       gKind,
				GuardName:       "assert!",
				ConditionExpr:   cond,
				RoleOrAuthority: role,
				Line:            t.Line,
			})
			fnHasGuard = true
			if guardSummary == "" {
				guardSummary = "assert!"
			}
			i = closeP
			continue
		}

		// abort E_CODE
		if t.Text == "abort" {
			errName := ""
			if i+1 < end {
				errName = toks[i+1].Text
			}
			role := ""
			if isAuthGuardName(errName, "") {
				role = errName
			}
			ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
				FunctionFQN:     fnFQN,
				GuardKind:       "revert_if",
				GuardName:       "abort",
				RoleOrAuthority: role,
				ErrorName:       errName,
				Line:            t.Line,
			})
			fnHasGuard = true
			continue
		}

		// Resource & global storage operations
		if (t.Text == "borrow_global_mut" || t.Text == "borrow_global" || t.Text == "move_to" || t.Text == "move_from" || t.Text == "exists") && i+1 < end {
			op := "read"
			if t.Text == "borrow_global_mut" {
				op = "write"
			} else if t.Text == "move_to" {
				op = "insert"
			} else if t.Text == "move_from" {
				op = "remove"
			}
			resName := "GlobalResource"
			k := i + 1
			if k < end && toks[k].Text == "<" {
				endAng := skipAngleBrackets(toks, k, end)
				resName = lexer.JoinRange(toks, k+1, endAng-1)
			}
			ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
				FunctionFQN:   fnFQN,
				StateName:     resName,
				ContainerName: modName,
				OpKind:        op,
				IsGuarded:     fnHasGuard,
				GuardSummary:  guardSummary,
				Line:          t.Line,
				Snippet:       t.Text + "<" + resName + ">",
			})
		}

		// Calls: mod::fn(...) or fn(...) or obj.method(...)
		if t.Kind == lexer.TokIdent && !isControlKeyword(t.Text) {
			// Check mod::fn(...)
			if i+3 < end && toks[i+1].Text == "::" && toks[i+2].Kind == lexer.TokIdent {
				qual := t.Text
				callee := toks[i+2].Text
				k := i + 3
				if k < end && toks[k].Text == "<" {
					k = skipAngleBrackets(toks, k, end)
				}
				if k < end && toks[k].Text == "(" {
					closeP := lexer.FindMatching(toks, k)
					callExpr := lexer.JoinRange(toks, i, closeP+1)
					if callee == "address_of" || callee == "sender" || callee == "assert_role" || strings.Contains(callee, "when_not_paused") {
						gKind := "signer_check"
						if strings.Contains(callee, "paused") {
							gKind = "pause_check"
						}
						role := qual + "::" + callee
						if gKind == "pause_check" {
							role = ""
						}
						ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
							FunctionFQN:     fnFQN,
							GuardKind:       gKind,
							GuardName:       qual + "::" + callee,
							ConditionExpr:   callExpr,
							RoleOrAuthority: role,
							Line:            t.Line,
						})
						fnHasGuard = true
					}
					ek := "calls"
					if qual == "event" {
						ek = "emits"
					}
					ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
						SrcFQN:           fnFQN,
						DstName:          callee,
						DstQualifier:     qual,
						EdgeKind:         ek,
						ResolutionStatus: "external_unknown",
						Line:             t.Line,
						CallExpr:         callExpr,
					})
					if vop := classifyValueOp(callee, qual); vop != "" {
						ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
							FunctionFQN:   fnFQN,
							StateName:     qual + "." + callee,
							ContainerName: modName,
							OpKind:        vop,
							ValueSource:   detectValueSource(callExpr),
							ValueSink:     detectValueSink(callExpr),
							IsGuarded:     fnHasGuard,
							GuardSummary:  guardSummary,
							Line:          t.Line,
							Snippet:       callExpr,
						})
					}
					i = k
					continue
				}
			}

			// Plain call or method call: foo(...) or obj.foo(...)
			k := i + 1
			if k < end && toks[k].Text == "<" {
				k = skipAngleBrackets(toks, k, end)
			}
			if k < end && toks[k].Text == "(" && (i == start || toks[i-1].Text != "::") {
				closeP := lexer.FindMatching(toks, k)
				qual := ""
				if i >= 2 && toks[i-1].Text == "." {
					qual = toks[i-2].Text
				}
				callExpr := lexer.JoinRange(toks, i, closeP+1)
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          t.Text,
					DstQualifier:     qual,
					EdgeKind:         "calls",
					ResolutionStatus: "external_unknown",
					Line:             t.Line,
					CallExpr:         callExpr,
				})
				if isAuthGuardName(t.Text, callExpr) {
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:     fnFQN,
						GuardKind:       "access_control",
						GuardName:       t.Text,
						ConditionExpr:   callExpr,
						RoleOrAuthority: t.Text,
						Line:            t.Line,
					})
					fnHasGuard = true
				}
				if vop := classifyValueOp(t.Text, qual); vop != "" {
					ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
						FunctionFQN:   fnFQN,
						StateName:     t.Text,
						ContainerName: modName,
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
		}

		// state.field = ... or table::upsert(...)
		if t.Kind == lexer.TokIdent && i+2 < end && toks[i+1].Text == "." && toks[i+2].Kind == lexer.TokIdent {
			field := toks[i+2].Text
			if i+3 < end && (toks[i+3].Text == "=" || toks[i+3].Text == "+=" || toks[i+3].Text == "-=") {
				op := "write"
				if toks[i+3].Text == "+=" {
					op = "increment"
				} else if toks[i+3].Text == "-=" {
					op = "decrement"
				}
				if strings.Contains(strings.ToLower(field), "pause") {
					op = "pause"
				}
				snip := lexer.JoinRange(toks, i, minInt(end, i+7))
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     field,
					ContainerName: modName,
					OpKind:        op,
					ValueSource:   detectValueSource(snip),
					ValueSink:     detectValueSink(snip),
					IsGuarded:     fnHasGuard,
					GuardSummary:  guardSummary,
					Line:          t.Line,
					Snippet:       snip,
				})
			}
		}
	}
}

func skipAngleBrackets(toks []lexer.Token, start, end int) int {
	if start >= end || toks[start].Text != "<" {
		return start
	}
	depth := 0
	for k := start; k < end && k < start+64; k++ {
		if toks[k].Text == "<" {
			depth++
		} else if toks[k].Text == ">" {
			depth--
			if depth == 0 {
				return k + 1
			}
		} else if toks[k].Text == ">>" {
			depth -= 2
			if depth <= 0 {
				return k + 1
			}
		} else if toks[k].Text == ";" || toks[k].Text == "{" {
			return start
		}
	}
	return start
}

func isMoveCapabilityType(typeName string) bool {
	switch typeName {
	case "TxContext", "Clock", "Pool", "Coin", "Balance", "UID":
		return false
	case "AdminCap", "OwnerCap", "Publisher", "UpgradeCap", "TreasuryCap",
		"GovernanceCap", "PauserCap", "MinterCap", "OperatorCap", "ManagerCap", "ControllerCap":
		return true
	}
	if len(typeName) > 3 && strings.HasSuffix(typeName, "Cap") {
		return true
	}
	if len(typeName) > 10 && strings.HasSuffix(typeName, "Capability") {
		return true
	}
	return false
}

func extractMoveCapGuards(toks []lexer.Token, paramOpen, paramClose int, fqn string, fnLine int) []ir.GuardIR {
	var guards []ir.GuardIR
	depth := 0
	pStart := paramOpen + 1
	for i := paramOpen + 1; i <= paramClose; i++ {
		atEnd := i == paramClose
		if !atEnd {
			switch toks[i].Text {
			case "<", "(", "[":
				depth++
			case ">", ")", "]":
				if depth > 0 {
					depth--
				}
			case ">>":
				if depth >= 2 {
					depth -= 2
				} else {
					depth = 0
				}
			}
		}
		if atEnd || (toks[i].Text == "," && depth == 0) {
			paramToks := toks[pStart:i]
			pStart = i + 1
			if len(paramToks) == 0 {
				continue
			}
			colonIdx := -1
			pDepth := 0
			for j, pt := range paramToks {
				switch pt.Text {
				case "<", "(", "[":
					pDepth++
				case ">", ")", "]":
					if pDepth > 0 {
						pDepth--
					}
				case ":":
					if pDepth == 0 {
						colonIdx = j
					}
				}
				if colonIdx >= 0 {
					break
				}
			}
			if colonIdx < 0 || colonIdx+1 >= len(paramToks) {
				continue
			}
			typeIdx := colonIdx + 1
			if paramToks[typeIdx].Text != "&" {
				continue
			}
			typeIdx++
			if typeIdx < len(paramToks) && paramToks[typeIdx].Text == "mut" {
				typeIdx++
			}
			// Extract final identifier of the type path before generic '<'
			capTypeName := ""
			for k := typeIdx; k < len(paramToks); k++ {
				if paramToks[k].Text == "<" {
					break
				}
				if paramToks[k].Kind == lexer.TokIdent {
					capTypeName = paramToks[k].Text
				}
			}
			if capTypeName != "" && isMoveCapabilityType(capTypeName) {
				paramDecl := lexer.JoinRange(paramToks, 0, len(paramToks))
				guards = append(guards, ir.GuardIR{
					FunctionFQN:     fqn,
					GuardKind:       "move_cap",
					GuardName:       capTypeName,
					ConditionExpr:   paramDecl,
					RoleOrAuthority: capTypeName,
					Line:            fnLine,
				})
			}
		}
	}
	return guards
}
