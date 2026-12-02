package parsers

import (
	"regexp"
	"strings"

	"ase/ir"
	"ase/lexer"
)

var reVyperTitle = regexp.MustCompile(`(?m)^#\s*@title\s+([A-Za-z_][A-Za-z0-9_]*)\s*$`)

func parseVyper(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	contractName := defaultContainerFromPath(meta.RelPath)
	if m := reVyperTitle.FindSubmatch(src); len(m) == 2 {
		contractName = string(m[1])
	}
	ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
		FQN:       makeFQN(ctx.repo, "", contractName),
		Name:      contractName,
		Kind:      "contract",
		Language:  ctx.lang,
		VMFamily:  ctx.vm,
		Repo:      ctx.repo,
		StartLine: 1,
		EndLine:   maxInt(1, meta.LOC),
	})

	toks := lexer.Scan(src, lexer.DefaultConfig("vyper"))
	lines := splitLogicalLines(toks)
	vyStructs := make(map[string][]ir.StructMemberIR)

	var pendingDecs []string
	i := 0
	for i < len(lines) {
		ln := lines[i]
		lt := ln.toks
		first := lt[0].Text

		// @external, @internal, @view, @pure, @payable, @nonreentrant
		if first == "@" {
			pendingDecs = append(pendingDecs, lexer.JoinRange(lt, 0, len(lt)))
			i++
			continue
		}

		// implements: ISomething
		if first == "implements" && len(lt) >= 3 && lt[1].Text == ":" {
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           makeFQN(ctx.repo, "", contractName),
				DstName:          lt[2].Text,
				EdgeKind:         "implements",
				ResolutionStatus: "external_unknown",
				Line:             ln.line,
				CallExpr:         "implements: " + lt[2].Text,
			})
			pendingDecs = nil
			i++
			continue
		}

		// event Evt: ...
		if first == "event" && len(lt) >= 2 && lt[1].Kind == lexer.TokIdent {
			evName := lt[1].Text
			blockEnd := findIndentBlockEnd(lines, i)
			fqn := makeFQN(ctx.repo, contractName, evName)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        fqn,
				Name:       evName,
				Kind:       "event",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: contractName,
				StartLine:  ln.line,
				EndLine:    lines[blockEnd-1].line,
			})
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "evm_event_ts",
				Role:       "producer",
				SymbolFQN:  fqn,
				SymbolName: evName,
				SharedKey:  evName,
				Line:       ln.line,
			})
			pendingDecs = nil
			i = blockEnd
			continue
		}

		// struct S: ...
		if first == "struct" && len(lt) >= 2 && lt[1].Kind == lexer.TokIdent {
			sName := lt[1].Text
			blockEnd := findIndentBlockEnd(lines, i)
			var members []ir.StructMemberIR
			for k := i + 1; k < blockEnd; k++ {
				flt := lines[k].toks
				if len(flt) >= 3 && flt[1].Text == ":" {
					members = append(members, ir.StructMemberIR{
						Name: flt[0].Text,
						Type: lexer.JoinRange(flt, 2, len(flt)),
						Line: lines[k].line,
					})
				}
			}
			vyStructs[sName] = members
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        makeFQN(ctx.repo, contractName, sName),
				Name:       sName,
				Kind:       "struct",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: contractName,
				StartLine:  ln.line,
				EndLine:    lines[blockEnd-1].line,
				Meta:       map[string]any{"fields": members},
			})
			pendingDecs = nil
			i = blockEnd
			continue
		}

		// interface IBar: ...
		if first == "interface" && len(lt) >= 2 && lt[1].Kind == lexer.TokIdent {
			iName := lt[1].Text
			blockEnd := findIndentBlockEnd(lines, i)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        makeFQN(ctx.repo, contractName, iName),
				Name:       iName,
				Kind:       "interface",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				StartLine:  ln.line,
				EndLine:    lines[blockEnd-1].line,
			})
			pendingDecs = nil
			i = blockEnd
			continue
		}

		// def fname(params) -> ret:
		if first == "def" && len(lt) >= 2 && lt[1].Kind == lexer.TokIdent {
			fnName := lt[1].Text
			blockEnd := findIndentBlockEnd(lines, i)
			fqn := makeFQN(ctx.repo, contractName, fnName)
			vis := "internal"
			isEntry := false
			for _, d := range pendingDecs {
				if strings.Contains(d, "external") || strings.Contains(d, "deploy") {
					vis = "external"
					if !strings.Contains(d, "deploy") {
						isEntry = true
					}
				}
				if strings.Contains(d, "nonreentrant") {
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:   fqn,
						GuardKind:     "reentrancy_lock",
						GuardName:     "@nonreentrant",
						ConditionExpr: d,
						Line:          ln.line,
					})
				}
			}
			analyzeVyperBody(ctx, contractName, fqn, lines, i+1, blockEnd)
			hasAuth := false
			for _, g := range ctx.fir.Guards {
				if g.FunctionFQN == fqn && (g.RoleOrAuthority != "" || isAuthGuardName(g.GuardName, g.ConditionExpr)) {
					hasAuth = true
					break
				}
			}
			sig := lexer.JoinRange(lt, 1, len(lt))
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:                    fqn,
				Name:                   fnName,
				Kind:                   "function",
				Language:               ctx.lang,
				VMFamily:               ctx.vm,
				Repo:                   ctx.repo,
				ParentName:             contractName,
				Visibility:             vis,
				Signature:              sig,
				Decorators:             pendingDecs,
				StartLine:              ln.line,
				EndLine:                lines[blockEnd-1].line,
				IsEntrypoint:           isEntry,
				IsUnprivilegedCallable: isEntry && !hasAuth,
			})
			if isEntry {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "evm_abi_ts",
					Role:       "producer",
					SymbolFQN:  fqn,
					SymbolName: fnName,
					SharedKey:  fnName,
					Signature:  sig,
					Line:       ln.line,
				})
			}
			pendingDecs = nil
			i = blockEnd
			continue
		}

		// Top-level state variable: var: public(uint256) or var: HashMap[address, uint256]
		if ln.indent == 0 && len(lt) >= 3 && lt[0].Kind == lexer.TokIdent && lt[1].Text == ":" {
			varName := lt[0].Text
			rawType := lexer.JoinRange(lt, 2, len(lt))
			if !strings.Contains(rawType, "constant(") && !strings.Contains(rawType, "immutable(") {
				cleanType := unwrapVyperPublic(rawType)
				vis := "internal"
				if strings.HasPrefix(rawType, "public(") || strings.HasPrefix(rawType, "public (") {
					vis = "public"
				}
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, contractName, varName),
					Name:       varName,
					Kind:       "state_var",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: contractName,
					Visibility: vis,
					Signature:  cleanType + " " + varName,
					StartLine:  ln.line,
					EndLine:    ln.line,
				})
				ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
					ContractName:       contractName,
					Language:           ctx.lang,
					VMFamily:           ctx.vm,
					VarName:            varName,
					VarType:            cleanType,
					IsMappingOrDynamic: strings.Contains(cleanType, "HashMap") || strings.Contains(cleanType, "DynArray"),
					StructFields:       vyStructs[strings.TrimSpace(cleanType)],
					Line:               ln.line,
				})
			}
			pendingDecs = nil
			i++
			continue
		}

		pendingDecs = nil
		i++
	}
	return ctx.fir
}

func unwrapVyperPublic(t string) string {
	s := strings.TrimSpace(t)
	if strings.HasPrefix(s, "public(") && strings.HasSuffix(s, ")") {
		return strings.TrimSpace(s[7 : len(s)-1])
	}
	return s
}

func analyzeVyperBody(ctx *parseCtx, contractName, fnFQN string, lines []logicalLine, start, end int) {
	fnHasGuard := false
	for li := start; li < end; li++ {
		lt := lines[li].toks
		lineNum := lines[li].line
		for k := 0; k < len(lt); k++ {
			t := lt[k]
			if t.Text == "assert" {
				cond := lexer.JoinRange(lt, k+1, len(lt))
				role := ""
				if isAuthGuardName("assert", cond) {
					role = cond
				}
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:     fnFQN,
					GuardKind:       "assert",
					GuardName:       "assert",
					ConditionExpr:   cond,
					RoleOrAuthority: role,
					Line:            lineNum,
				})
				fnHasGuard = true
				break
			}
			if t.Text == "raise" {
				cond := lexer.JoinRange(lt, k+1, len(lt))
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:   fnFQN,
					GuardKind:     "revert_if",
					GuardName:     "raise",
					ConditionExpr: cond,
					Line:          lineNum,
				})
				fnHasGuard = true
				break
			}
			if t.Text == "log" && k+1 < len(lt) {
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          lt[k+1].Text,
					EdgeKind:         "emits",
					ResolutionStatus: "external_unknown",
					Line:             lineNum,
					CallExpr:         lexer.JoinRange(lt, k, len(lt)),
				})
				break
			}
			if t.Text == "self" && k+2 < len(lt) && lt[k+1].Text == "." && lt[k+2].Kind == lexer.TokIdent {
				field := lt[k+2].Text
				if k+3 < len(lt) && lt[k+3].Text == "(" {
					closeP := lexer.FindMatching(lt, k+3)
					callExpr := lexer.JoinRange(lt, k, closeP+1)
					ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
						SrcFQN:           fnFQN,
						DstName:          field,
						DstQualifier:     "self",
						EdgeKind:         "calls",
						ResolutionStatus: "external_unknown",
						Line:             lineNum,
						CallExpr:         callExpr,
					})
					if vop := classifyValueOp(field, ""); vop != "" {
						ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
							FunctionFQN:   fnFQN,
							StateName:     field,
							ContainerName: contractName,
							OpKind:        vop,
							ValueSource:   detectValueSource(callExpr),
							ValueSink:     detectValueSink(callExpr),
							IsGuarded:     fnHasGuard,
							Line:          lineNum,
							Snippet:       callExpr,
						})
					}
					continue
				}
				// Skip optional [key] or .attr before checking assignment operator
				m := k + 3
				for m < len(lt) {
					if lt[m].Text == "[" {
						m = lexer.FindMatching(lt, m) + 1
					} else if lt[m].Text == "." && m+1 < len(lt) {
						m += 2
					} else {
						break
					}
				}
				op := "read"
				if m < len(lt) {
					switch lt[m].Text {
					case "=":
						op = "write"
					case "+=":
						op = "increment"
					case "-=":
						op = "decrement"
					case "*=", "/=":
						op = "write"
					}
				}
				if strings.Contains(strings.ToLower(field), "pause") && op != "read" {
					op = "pause"
				}
				snip := lexer.JoinRange(lt, k, len(lt))
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     field,
					ContainerName: contractName,
					OpKind:        op,
					ValueSource:   detectValueSource(snip),
					ValueSink:     detectValueSink(snip),
					IsGuarded:     fnHasGuard,
					Line:          lineNum,
					Snippet:       snip,
				})
			}
			if (t.Text == "raw_call" || t.Text == "send") && k+1 < len(lt) && lt[k+1].Text == "(" {
				expr := lexer.JoinRange(lt, k, len(lt))
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          t.Text,
					EdgeKind:         "calls_external",
					ResolutionStatus: "dynamic",
					Line:             lineNum,
					CallExpr:         expr,
				})
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     t.Text,
					ContainerName: contractName,
					OpKind:        "transfer_out",
					ValueSource:   detectValueSource(expr),
					ValueSink:     detectValueSink(expr),
					IsGuarded:     fnHasGuard,
					Line:          lineNum,
					Snippet:       expr,
				})
			}
		}
	}
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
