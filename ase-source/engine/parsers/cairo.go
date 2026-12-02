package parsers

import (
	"strings"

	"ase/ir"
	"ase/lexer"
)

func parseCairo(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	toks := lexer.Scan(src, lexer.DefaultConfig("cairo"))
	defaultMod := defaultContainerFromPath(meta.RelPath)
	parseCairoScope(ctx, defaultMod, toks, 0, len(toks), false)
	return ctx.fir
}

func parseCairoScope(ctx *parseCtx, containerName string, toks []lexer.Token, start, end int, inContract bool) {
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

		if t.Text == "use" || (t.Text == "pub" && i+1 < end && toks[i+1].Text == "use") {
			stmtEnd := findStmtEnd(toks, i)
			ctx.addImport(lexer.JoinRange(toks, i, stmtEnd), "", nil, t.Line)
			pendingAttrs = nil
			i = stmtEnd + 1
			continue
		}

		// component!(path: AccessControlComponent, storage: accesscontrol, event: AccessControlEvent);
		if t.Text == "component" && i+2 < end && toks[i+1].Text == "!" && toks[i+2].Text == "(" {
			expr, closeP := extractBalancedExpr(toks, i+2)
			compPath := extractKV(expr, "path")
			compStor := extractKV(expr, "storage")
			if compPath != "" && compStor != "" {
				ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
					ContractName:     containerName,
					Language:         ctx.lang,
					VMFamily:         ctx.vm,
					VarName:          compStor,
					VarType:          compPath,
					StorageNamespace: "cairo_component",
					Line:             t.Line,
				})
			}
			pendingAttrs = nil
			i = closeP + 1
			continue
		}

		itemIdx := i
		vis := "private"
		if t.Text == "pub" {
			vis = "public"
			itemIdx++
		}
		if itemIdx >= end {
			break
		}
		kw := toks[itemIdx].Text

		// #[starknet::contract] mod OmniBridge { ... }
		if kw == "mod" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			modName := toks[itemIdx+1].Text
			if itemIdx+2 < end && toks[itemIdx+2].Text == "{" {
				closeM := lexer.FindMatching(toks, itemIdx+2)
				isContract := hasAttrContaining(pendingAttrs, "starknet::contract")
				kind := "module"
				if isContract {
					kind = "contract"
				}
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, "", modName),
					Name:       modName,
					Kind:       kind,
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					Visibility: vis,
					Decorators: pendingAttrs,
					StartLine:  t.Line,
					EndLine:    toks[closeM].Line,
				})
				pendingAttrs = nil
				parseCairoScope(ctx, modName, toks, itemIdx+3, closeM, isContract || inContract)
				i = closeM + 1
				continue
			}
		}

		// #[starknet::interface] pub trait IOmniBridge<TContractState> { ... }
		if kw == "trait" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			trName := toks[itemIdx+1].Text
			bIdx := itemIdx + 2
			for bIdx < end && toks[bIdx].Text != "{" {
				bIdx++
			}
			if bIdx < end {
				closeT := lexer.FindMatching(toks, bIdx)
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, containerName, trName),
					Name:       trName,
					Kind:       "trait",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: containerName,
					Visibility: vis,
					Decorators: pendingAttrs,
					StartLine:  t.Line,
					EndLine:    toks[closeT].Line,
				})
				pendingAttrs = nil
				i = closeT + 1
				continue
			}
		}

		// #[storage] struct Storage { ... }
		if kw == "struct" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			sName := toks[itemIdx+1].Text
			bIdx := itemIdx + 2
			for bIdx < end && toks[bIdx].Text != "{" {
				bIdx++
			}
			if bIdx < end {
				closeS := lexer.FindMatching(toks, bIdx)
				fields := parseRustStructFields(toks, bIdx+1, closeS)
				isStorage := hasAttrContaining(pendingAttrs, "storage") || sName == "Storage"
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, containerName, sName),
					Name:       sName,
					Kind:       "struct",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: containerName,
					Visibility: vis,
					Decorators: pendingAttrs,
					StartLine:  t.Line,
					EndLine:    toks[closeS].Line,
				})
				if isStorage {
					for idx, f := range fields {
						ns := "cairo_storage"
						if strings.Contains(f.Attr, "substorage") {
							ns = "cairo_substorage"
						}
						ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
							ContractName:       containerName,
							Language:           ctx.lang,
							VMFamily:           ctx.vm,
							VarName:            f.Name,
							VarType:            f.Type,
							SlotIndex:          idx,
							IsMappingOrDynamic: strings.Contains(f.Type, "Map") || strings.Contains(f.Type, "Vec"),
							StorageNamespace:   ns,
							Line:               f.Line,
						})
					}
				}
				pendingAttrs = nil
				i = closeS + 1
				continue
			}
		}

		// impl ... { ... }
		if kw == "impl" {
			bIdx := itemIdx + 1
			for bIdx < end && toks[bIdx].Text != "{" && toks[bIdx].Text != ";" {
				bIdx++
			}
			if bIdx < end && toks[bIdx].Text == "{" {
				closeImpl := lexer.FindMatching(toks, bIdx)
				isExternalImpl := hasAttrContaining(pendingAttrs, "abi(embed_v0)") || hasAttrContaining(pendingAttrs, "external(v0)")
				pendingAttrs = nil
				parseCairoScope(ctx, containerName, toks, bIdx+1, closeImpl, inContract || isExternalImpl)
				i = closeImpl + 1
				continue
			}
			stmtEnd := findStmtEnd(toks, itemIdx)
			pendingAttrs = nil
			i = stmtEnd + 1
			continue
		}

		// fn name(...) { ... }
		if kw == "fn" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			fnName := toks[itemIdx+1].Text
			pIdx := itemIdx + 2
			if pIdx < end && toks[pIdx].Text == "<" {
				pIdx = skipAngleBrackets(toks, pIdx, end)
			}
			sigStart := pIdx
			if pIdx < end && toks[pIdx].Text == "(" {
				pIdx = lexer.FindMatching(toks, pIdx) + 1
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
			fqn := makeFQN(ctx.repo, containerName, fnName)
			if bIdx < end && toks[bIdx].Text == "{" {
				analyzeCairoBody(ctx, containerName, fnName, fqn, toks, bIdx+1, closeFn)
			}
			isL1Handler := hasAttrContaining(pendingAttrs, "l1_handler")
			isEntry := inContract || hasAttrContaining(pendingAttrs, "external") || hasAttrContaining(pendingAttrs, "constructor") || isL1Handler
			hasAuth := false
			for _, g := range ctx.fir.Guards {
				if g.FunctionFQN == fqn && (g.RoleOrAuthority != "" || isAuthGuardName(g.GuardName, g.ConditionExpr)) {
					hasAuth = true
					break
				}
			}
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:                    fqn,
				Name:                   fnName,
				Kind:                   "function",
				Language:               ctx.lang,
				VMFamily:               ctx.vm,
				Repo:                   ctx.repo,
				ParentName:             containerName,
				Visibility:             vis,
				Signature:              sig,
				Decorators:             pendingAttrs,
				StartLine:              t.Line,
				EndLine:                toks[minInt(closeFn, end-1)].Line,
				IsEntrypoint:           isEntry,
				IsUnprivilegedCallable: isEntry && !hasAuth,
			})
			if isEntry {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "cairo_bridge",
					Role:       "producer",
					SymbolFQN:  fqn,
					SymbolName: fnName,
					SharedKey:  fnName,
					Signature:  sig,
					Line:       t.Line,
				})
				if isL1Handler {
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "cairo_bridge",
						Role:       "producer",
						SymbolFQN:  fqn,
						SymbolName: fnName,
						SharedKey:  "starknet_l1_to_l2",
						Signature:  sig,
						Line:       t.Line,
					})
				}
			}
			pendingAttrs = nil
			i = closeFn + 1
			continue
		}

		pendingAttrs = nil
		i++
	}
}

func analyzeCairoBody(ctx *parseCtx, containerName, fnName, fnFQN string, toks []lexer.Token, start, end int) {
	fnHasGuard := false
	guardSummary := ""
	for i := start; i < end; i++ {
		t := toks[i]

		// assert(...) / assert!(...)
		if t.Text == "assert" {
			pIdx := i + 1
			if pIdx < end && toks[pIdx].Text == "!" {
				pIdx++
			}
			if pIdx < end && toks[pIdx].Text == "(" {
				cond, closeP := extractBalancedExpr(toks, pIdx)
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
					GuardName:       "assert",
					ConditionExpr:   cond,
					RoleOrAuthority: role,
					Line:            t.Line,
				})
				fnHasGuard = true
				guardSummary = "assert"
				i = closeP
				continue
			}
		}

		// self.field.read/write or self.accesscontrol.assert_only_role(...)
		if t.Text == "self" && i+4 < end && toks[i+1].Text == "." && toks[i+2].Kind == lexer.TokIdent && toks[i+3].Text == "." && toks[i+4].Kind == lexer.TokIdent {
			field := toks[i+2].Text
			meth := toks[i+4].Text
			if meth == "read" || meth == "write" || meth == "entry" {
				op := "read"
				if meth == "write" {
					op = "write"
				}
				if strings.Contains(strings.ToLower(field), "pause") && op == "write" {
					op = "pause"
				}
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     field,
					ContainerName: containerName,
					OpKind:        op,
					IsGuarded:     fnHasGuard,
					GuardSummary:  guardSummary,
					Line:          t.Line,
					Snippet:       "self." + field + "." + meth,
				})
			} else if strings.Contains(meth, "assert_only") || strings.Contains(meth, "only_") {
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:     fnFQN,
					GuardKind:       "access_control",
					GuardName:       meth,
					ConditionExpr:   "self." + field + "." + meth,
					RoleOrAuthority: field + "." + meth,
					Line:            t.Line,
				})
				fnHasGuard = true
			} else if meth == "emit" {
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          "emit",
					EdgeKind:         "emits",
					ResolutionStatus: "external_unknown",
					Line:             t.Line,
					CallExpr:         "self.emit(...)",
				})
			}
		}

		// syscalls & dispatcher calls
		if (t.Text == "call_contract_syscall" || t.Text == "deploy_syscall" || t.Text == "replace_class_syscall" || t.Text == "send_message_to_l1_syscall") && i+1 < end && toks[i+1].Text == "(" {
			closeP := lexer.FindMatching(toks, i+1)
			expr := lexer.JoinRange(toks, i, closeP+1)
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          t.Text,
				DstQualifier:     "starknet::syscalls",
				EdgeKind:         "syscall",
				ResolutionStatus: "dynamic",
				Line:             t.Line,
				CallExpr:         expr,
			})
			if t.Text == "send_message_to_l1_syscall" {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "cairo_bridge",
					Role:       "producer",
					SymbolFQN:  fnFQN,
					SymbolName: fnName,
					SharedKey:  "starknet_l2_to_l1",
					Signature:  expr,
					Line:       t.Line,
				})
			}
			if t.Text == "replace_class_syscall" {
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     "class_hash",
					ContainerName: containerName,
					OpKind:        "upgrade",
					IsGuarded:     fnHasGuard,
					GuardSummary:  guardSummary,
					Line:          t.Line,
					Snippet:       expr,
				})
			}
		}

		if t.Kind == lexer.TokIdent && i+1 < end && toks[i+1].Text == "(" && !isControlKeyword(t.Text) {
			closeP := lexer.FindMatching(toks, i+1)
			qual := ""
			ek := "calls"
			if i >= 2 && toks[i-1].Text == "." {
				qual = toks[i-2].Text
				if strings.Contains(qual, "Dispatcher") {
					ek = "calls_interface"
				}
			} else if i >= 2 && toks[i-1].Text == "::" {
				qual = toks[i-2].Text
			}
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          t.Text,
				DstQualifier:     qual,
				EdgeKind:         ek,
				ResolutionStatus: "external_unknown",
				Line:             t.Line,
				CallExpr:         lexer.JoinRange(toks, i, closeP+1),
			})
		}
	}
}

func extractKV(expr, key string) string {
	idx := strings.Index(expr, key+":")
	if idx < 0 {
		idx = strings.Index(expr, key+" :")
		if idx < 0 {
			return ""
		}
	}
	rest := strings.TrimSpace(expr[idx+len(key):])
	rest = strings.TrimPrefix(rest, ":")
	rest = strings.TrimSpace(rest)
	for i := 0; i < len(rest); i++ {
		if rest[i] == ',' || rest[i] == ')' {
			return strings.TrimSpace(rest[:i])
		}
	}
	return rest
}
