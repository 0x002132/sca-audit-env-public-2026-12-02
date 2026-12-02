package parsers

import (
	"regexp"
	"strings"

	"ase/ir"
	"ase/lexer"
)

var (
	rePySQL      = regexp.MustCompile(`(?i)\b(?:FROM|INTO|UPDATE|JOIN|DELETE\s+FROM)\s+["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?`)
	rePyEventTag = regexp.MustCompile(`(?:event_name|event_tag|topic_name|log_name)\s*(?:==|!=|:)\s*["']([A-Z][A-Za-z0-9_]{3,})["']`)
	rePyWeb3Fn   = regexp.MustCompile(`\.functions\.([A-Za-z_][A-Za-z0-9_]*)\s*\(`)
	rePyWeb3Evt  = regexp.MustCompile(`\.events\.([A-Z][A-Za-z0-9_]*)\b`)
)

func parsePython(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	modName := defaultContainerFromPath(meta.RelPath)
	toks := lexer.Scan(src, lexer.DefaultConfig("python"))

	// Split tokens into logical lines using TokNewline (preserving paren depth)
	lines := splitLogicalLines(toks)
	parsePythonBlock(ctx, modName, lines, 0, len(lines), 0)

	// Extract embedded SQL & EVM/web3 seam hints
	s := string(src)
	for _, m := range rePySQL.FindAllStringSubmatchIndex(s, -1) {
		tbl := strings.ToLower(s[m[2]:m[3]])
		if tbl != "select" && tbl != "where" && tbl != "set" {
			lineNum := 1 + strings.Count(s[:m[0]], "\n")
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "sql_orm_backend",
				Role:       "consumer",
				SymbolFQN:  makeFQN(ctx.repo, modName, tbl),
				SymbolName: tbl,
				SharedKey:  tbl,
				Line:       lineNum,
			})
		}
	}
	for _, m := range rePyEventTag.FindAllStringSubmatchIndex(s, -1) {
		evName := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "evm_event_ts",
			Role:       "consumer",
			SymbolFQN:  ctx.enclosingFuncFQN(modName, lineNum, evName),
			SymbolName: evName,
			SharedKey:  evName,
			Line:       lineNum,
		})
	}
	for _, m := range rePyWeb3Fn.FindAllStringSubmatchIndex(s, -1) {
		fnName := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "evm_abi_ts",
			Role:       "consumer",
			SymbolFQN:  ctx.enclosingFuncFQN(modName, lineNum, fnName),
			SymbolName: fnName,
			SharedKey:  fnName,
			Line:       lineNum,
		})
	}
	for _, m := range rePyWeb3Evt.FindAllStringSubmatchIndex(s, -1) {
		evName := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "evm_event_ts",
			Role:       "consumer",
			SymbolFQN:  ctx.enclosingFuncFQN(modName, lineNum, evName),
			SymbolName: evName,
			SharedKey:  evName,
			Line:       lineNum,
		})
	}
	return ctx.fir
}

type logicalLine struct {
	indent int
	line   int
	toks   []lexer.Token
}

func splitLogicalLines(toks []lexer.Token) []logicalLine {
	var out []logicalLine
	var cur []lexer.Token
	depth := 0
	for _, t := range toks {
		if t.Kind == lexer.TokNewline {
			if depth == 0 && len(cur) > 0 {
				out = append(out, logicalLine{
					indent: cur[0].Col - 1,
					line:   cur[0].Line,
					toks:   cur,
				})
				cur = nil
			}
			continue
		}
		switch t.Text {
		case "(", "[", "{":
			depth++
		case ")", "]", "}":
			if depth > 0 {
				depth--
			}
		}
		cur = append(cur, t)
	}
	if len(cur) > 0 {
		out = append(out, logicalLine{
			indent: cur[0].Col - 1,
			line:   cur[0].Line,
			toks:   cur,
		})
	}
	return out
}

func findIndentBlockEnd(lines []logicalLine, headerIdx int) int {
	baseIndent := lines[headerIdx].indent
	k := headerIdx + 1
	for k < len(lines) && lines[k].indent > baseIndent {
		k++
	}
	return k
}

func parsePythonBlock(ctx *parseCtx, containerName string, lines []logicalLine, start, end, minIndent int) int {
	var pendingDecs []string
	i := start
	for i < end {
		ln := lines[i]
		if ln.indent < minIndent {
			break
		}
		lt := ln.toks
		first := lt[0].Text

		// Decorator @...
		if first == "@" {
			pendingDecs = append(pendingDecs, lexer.JoinRange(lt, 0, len(lt)))
			i++
			continue
		}

		// import / from ... import ...
		if first == "import" || first == "from" {
			ctx.addImport(lexer.JoinRange(lt, 0, len(lt)), "", nil, ln.line)
			pendingDecs = nil
			i++
			continue
		}

		// class Name(Bases):
		if first == "class" && len(lt) >= 2 && lt[1].Kind == lexer.TokIdent {
			cName := lt[1].Text
			var bases []string
			if len(lt) >= 3 && lt[2].Text == "(" {
				closeP := lexer.FindMatching(lt, 2)
				for k := 3; k < closeP; k++ {
					if lt[k].Kind == lexer.TokIdent {
						bases = append(bases, lt[k].Text)
					}
				}
			}
			blockEnd := findIndentBlockEnd(lines, i)
			endLine := lines[blockEnd-1].line
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        makeFQN(ctx.repo, "", cName),
				Name:       cName,
				Kind:       "class",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				Decorators: pendingDecs,
				Bases:      bases,
				StartLine:  ln.line,
				EndLine:    endLine,
			})
			isDataclass := hasAttrContaining(pendingDecs, "dataclass")
			pendingDecs = nil
			if blockEnd > i+1 {
				if isDataclass {
					bodyIndent := lines[i+1].indent
					slotIdx := 0
					for k := i + 1; k < blockEnd; k++ {
						if lines[k].indent != bodyIndent {
							continue
						}
						flt := lines[k].toks
						if len(flt) >= 3 && flt[0].Kind == lexer.TokIdent && flt[1].Text == ":" {
							eqPos := len(flt)
							for m := 2; m < len(flt); m++ {
								if flt[m].Text == "=" {
									eqPos = m
									break
								}
							}
							varType := lexer.JoinRange(flt, 2, eqPos)
							ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
								ContractName:       cName,
								Language:           ctx.lang,
								VMFamily:           ctx.vm,
								VarName:            flt[0].Text,
								VarType:            varType,
								SlotIndex:          slotIdx,
								IsMappingOrDynamic: strings.Contains(varType, "dict") || strings.Contains(varType, "Dict") || strings.Contains(varType, "list") || strings.Contains(varType, "List"),
								StorageNamespace:   "python_dataclass",
								Line:               lines[k].line,
							})
							slotIdx++
						}
					}
				}
				parsePythonBlock(ctx, cName, lines, i+1, blockEnd, lines[i+1].indent)
			}
			i = blockEnd
			continue
		}

		// [async] def name(params):
		defIdx := 0
		if first == "async" && len(lt) >= 3 && lt[1].Text == "def" {
			defIdx = 1
		}
		if lt[defIdx].Text == "def" && len(lt) > defIdx+1 && lt[defIdx+1].Kind == lexer.TokIdent {
			fnName := lt[defIdx+1].Text
			sig := lexer.JoinRange(lt, defIdx+1, len(lt))
			blockEnd := findIndentBlockEnd(lines, i)
			endLine := lines[blockEnd-1].line
			fqn := makeFQN(ctx.repo, containerName, fnName)
			vis := "public"
			if strings.HasPrefix(fnName, "_") && !strings.HasPrefix(fnName, "__") {
				vis = "private"
			}
			analyzePythonBody(ctx, containerName, fqn, lines, i+1, blockEnd)
			isEntry := vis == "public"
			for _, d := range pendingDecs {
				if strings.Contains(d, "route") || strings.Contains(d, "get(") || strings.Contains(d, "post(") || strings.Contains(d, "app.") {
					isEntry = true
				}
			}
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
				Decorators:             pendingDecs,
				StartLine:              ln.line,
				EndLine:                endLine,
				IsEntrypoint:           isEntry,
				IsUnprivilegedCallable: isEntry && !hasAuth,
			})
			pendingDecs = nil
			i = blockEnd
			continue
		}

		pendingDecs = nil
		i++
	}
	return i
}

func analyzePythonBody(ctx *parseCtx, containerName, fnFQN string, lines []logicalLine, start, end int) {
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
				continue
			}
			if t.Text == "raise" {
				errExpr := lexer.JoinRange(lt, k+1, len(lt))
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:   fnFQN,
					GuardKind:     "revert_if",
					GuardName:     "raise",
					ConditionExpr: errExpr,
					ErrorName:     errExpr,
					Line:          lineNum,
				})
				fnHasGuard = true
				continue
			}
			// obj.field writes & reads (self.x, state.x, st.x, etc.)
			if t.Kind == lexer.TokIdent && (t.Text == "self" || !isControlKeyword(t.Text)) && !isPyStdlibIdent(t.Text) && (k == 0 || lt[k-1].Text != ".") && k+2 < len(lt) && lt[k+1].Text == "." && lt[k+2].Kind == lexer.TokIdent {
				field := lt[k+2].Text
				// Skip method calls obj.method(...)
				if !(k+3 < len(lt) && lt[k+3].Text == "(") {
					m := k + 3
					for m < len(lt) {
						if lt[m].Text == "[" {
							m = lexer.FindMatching(lt, m) + 1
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
					if op != "read" || !isPyGenericAttr(field) {
						snip := lexer.JoinRange(lt, k, len(lt))
						ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
							FunctionFQN:   fnFQN,
							StateName:     field,
							ContainerName: containerName,
							OpKind:        op,
							ValueSource:   detectValueSource(snip),
							ValueSink:     detectValueSink(snip),
							IsGuarded:     fnHasGuard,
							Line:          lineNum,
							Snippet:       snip,
						})
					}
					if t.Text == "self" && op != "read" {
						ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
							ContractName:     containerName,
							Language:         ctx.lang,
							VMFamily:         ctx.vm,
							VarName:          field,
							VarType:          "python_attr",
							StorageNamespace: "python_class_state",
							Line:             lineNum,
						})
					}
				}
			}
			// Calls: foo(...) or obj.foo(...)
			if t.Kind == lexer.TokIdent && k+1 < len(lt) && lt[k+1].Text == "(" && !isControlKeyword(t.Text) {
				closeP := lexer.FindMatching(lt, k+1)
				qual := ""
				if k >= 2 && lt[k-1].Text == "." {
					qual = lt[k-2].Text
				}
				callExpr := lexer.JoinRange(lt, k, closeP+1)
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          t.Text,
					DstQualifier:     qual,
					EdgeKind:         "calls",
					ResolutionStatus: "external_unknown",
					Line:             lineNum,
					CallExpr:         callExpr,
				})
			}
		}
	}
}

func isPyStdlibIdent(name string) bool {
	switch name {
	case "os", "sys", "json", "math", "time", "re", "pathlib", "typing",
		"dataclasses", "logging", "datetime", "hashlib", "functools",
		"itertools", "collections", "asyncio", "unittest", "pytest",
		"web3", "w3", "eth":
		return true
	}
	return false
}

func isPyGenericAttr(field string) bool {
	switch field {
	case "append", "extend", "items", "keys", "values", "get", "pop",
		"copy", "clear", "update", "strip", "split", "join", "encode",
		"decode", "format", "lower", "upper", "__dict__", "__class__":
		return true
	}
	return false
}
