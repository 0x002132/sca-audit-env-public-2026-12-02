package parsers

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"

	"ase/ir"
	"ase/lexer"
)

var reFunCInclude = regexp.MustCompile(`#include\s+"([^"]+)"`)

func parseFunC(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	contractName := defaultContainerFromPath(meta.RelPath)

	// Extract #include directives from raw lines
	for idx, lineText := range strings.Split(string(src), "\n") {
		if m := reFunCInclude.FindStringSubmatch(lineText); len(m) == 2 {
			ctx.addImport(m[1], "", nil, idx+1)
		}
	}

	toks := lexer.Scan(src, lexer.DefaultConfig("func"))
	n := len(toks)
	i := 0
	var globals []string

	for i < n {
		t := toks[i]

		// const [int|slice] name = "..."c | 0x... ;
		if t.Text == "const" {
			stmtEnd := findStmtEnd(toks, i)
			eqIdx := -1
			for k := i + 1; k < stmtEnd; k++ {
				if toks[k].Text == "=" {
					eqIdx = k
					break
				}
			}
			if eqIdx > i+1 && eqIdx+1 < stmtEnd {
				cName := lexer.JoinRange(toks, i+1, eqIdx)
				// strip optional leading type keyword like int/slice
				parts := strings.Fields(cName)
				shortName := parts[len(parts)-1]
				valTok := toks[eqIdx+1]
				fqn := makeFQN(ctx.repo, contractName, shortName)
				opcodeHex := ""
				if valTok.Kind == lexer.TokString && valTok.Suffix == "c" {
					lit := lexer.Unquote(valTok.Text)
					crc := lexer.FuncCRC32(lit)
					opcodeHex = fmt.Sprintf("0x%08x", crc)
				} else if valTok.Kind == lexer.TokNumber && strings.HasPrefix(strings.ToLower(valTok.Text), "0x") {
					if v, err := strconv.ParseUint(valTok.Text[2:], 16, 64); err == nil {
						opcodeHex = fmt.Sprintf("0x%08x", v)
					}
				}
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        fqn,
					Name:       shortName,
					Kind:       "constant",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: contractName,
					Signature:  lexer.JoinRange(toks, i, stmtEnd),
					StartLine:  t.Line,
					EndLine:    toks[stmtEnd].Line,
					Meta:       map[string]any{"opcode": opcodeHex},
				})
				if opcodeHex != "" && (strings.Contains(strings.ToLower(shortName), "op") || strings.Contains(lexer.JoinRange(toks, i, stmtEnd), "op::")) {
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "ton_opcode_ts",
						Role:       "producer",
						SymbolFQN:  fqn,
						SymbolName: shortName,
						SharedKey:  opcodeHex,
						Signature:  shortName + "=" + opcodeHex,
						Line:       t.Line,
					})
				}
			}
			i = stmtEnd + 1
			continue
		}

		// global <type> <name>;
		if t.Text == "global" {
			stmtEnd := findStmtEnd(toks, i)
			if stmtEnd >= i+3 {
				gName := toks[stmtEnd-1].Text
				gType := lexer.JoinRange(toks, i+1, stmtEnd-1)
				globals = append(globals, gName)
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, contractName, gName),
					Name:       gName,
					Kind:       "state_var",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: contractName,
					Signature:  gType + " " + gName,
					StartLine:  t.Line,
					EndLine:    toks[stmtEnd].Line,
				})
				ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
					ContractName:     contractName,
					Language:         ctx.lang,
					VMFamily:         ctx.vm,
					VarName:          gName,
					VarType:          gType,
					SlotIndex:        len(globals) - 1,
					ByteSize:         32,
					StorageNamespace: "func_global",
					Line:             t.Line,
				})
			}
			i = stmtEnd + 1
			continue
		}

		// Function definition: <ret_type> <name>(<params>) [impure] [inline] [method_id] { ... }
		if isFunCReturnStart(toks, i, n) {
			fnName, paramStart, bodyStart, attrs, nextIdx := tryParseFunCHeader(toks, i, n)
			if fnName != "" && bodyStart < n && toks[bodyStart].Text == "{" {
				closeFn := lexer.FindMatching(toks, bodyStart)
				fqn := makeFQN(ctx.repo, contractName, fnName)
				sig := lexer.JoinRange(toks, i, bodyStart)
				analyzeFunCBody(ctx, contractName, fqn, fnName, toks, bodyStart+1, closeFn, globals)
				isEntry := fnName == "recv_internal" || fnName == "recv_external" || hasAttrContaining(attrs, "method_id")
				hasAuth := false
				for _, g := range ctx.fir.Guards {
					if g.FunctionFQN == fqn && (g.RoleOrAuthority != "" || isAuthGuardName(g.GuardName, g.ConditionExpr)) {
						hasAuth = true
						break
					}
				}
				vis := "internal"
				if isEntry {
					vis = "external"
				}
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
					Decorators:             attrs,
					StartLine:              t.Line,
					EndLine:                toks[closeFn].Line,
					IsEntrypoint:           isEntry,
					IsUnprivilegedCallable: isEntry && !hasAuth,
				})
				if hasAttrContaining(attrs, "method_id") || strings.HasPrefix(fnName, "get_") {
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "ton_getter_ts",
						Role:       "producer",
						SymbolFQN:  fqn,
						SymbolName: fnName,
						SharedKey:  fnName,
						Signature:  sig,
						Line:       t.Line,
					})
				}
				_ = paramStart
				i = closeFn + 1
				continue
			}
			if nextIdx > i {
				i = nextIdx
				continue
			}
		}

		i++
	}
	return ctx.fir
}

func isFunCReturnStart(toks []lexer.Token, i, n int) bool {
	t := toks[i].Text
	if t == "(" || t == "int" || t == "slice" || t == "cell" || t == "builder" || t == "tuple" || t == "var" || t == "_" {
		return true
	}
	return false
}

func tryParseFunCHeader(toks []lexer.Token, start, n int) (fnName string, paramStart, bodyStart int, attrs []string, next int) {
	k := start
	if toks[k].Text == "(" {
		k = lexer.FindMatching(toks, k) + 1
	} else {
		k++
	}
	// FunC function names can contain `~`? Usually `fname(` or `(ret) fname(`. Handle optional `forall` before header.
	if k >= n || toks[k].Kind != lexer.TokIdent {
		return "", 0, 0, nil, start + 1
	}
	fnName = toks[k].Text
	k++
	// Skip optional `::` in namespaced helper? (rare)
	if k < n && toks[k].Text == "(" {
		paramStart = k
		k = lexer.FindMatching(toks, k) + 1
	} else {
		return "", 0, 0, nil, start + 1
	}
	for k < n && toks[k].Text != "{" && toks[k].Text != ";" {
		if toks[k].Kind == lexer.TokIdent || toks[k].Text == "method_id" {
			attrs = append(attrs, toks[k].Text)
			if toks[k].Text == "method_id" && k+1 < n && toks[k+1].Text == "(" {
				k = lexer.FindMatching(toks, k+1)
			}
		}
		k++
	}
	if k < n && toks[k].Text == "{" {
		return fnName, paramStart, k, attrs, k
	}
	if k < n && toks[k].Text == ";" {
		return "", 0, 0, nil, k + 1
	}
	return "", 0, 0, nil, start + 1
}

func analyzeFunCBody(ctx *parseCtx, contractName, fnFQN, fnName string, toks []lexer.Token, start, end int, globals []string) {
	fnHasGuard := false
	guardSummary := ""
	cellSlotOrd := 0
	isStorageLoader := fnName == "load_data" || fnName == "save_data"

	globalSet := make(map[string]bool, len(globals))
	for _, g := range globals {
		globalSet[g] = true
	}

	for i := start; i < end; i++ {
		t := toks[i]

		// throw_if(code, cond) / throw_unless(code, cond)
		if (t.Text == "throw_if" || t.Text == "throw_unless") && i+1 < end && toks[i+1].Text == "(" {
			cond, closeP := extractBalancedExpr(toks, i+1)
			role := ""
			if isAuthGuardName(t.Text, cond) {
				role = cond
			}
			ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
				FunctionFQN:     fnFQN,
				GuardKind:       t.Text,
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

		// Cell storage layout extraction inside load_data / save_data
		if isStorageLoader && t.Kind == lexer.TokIdent && (strings.HasPrefix(t.Text, "load_") || strings.HasPrefix(t.Text, "store_")) && i+1 < end && toks[i+1].Text == "(" {
			args, closeP := extractBalancedExpr(toks, i+1)
			bits := 0
			switch t.Text {
			case "load_msg_addr", "store_slice":
				bits = 267
			case "load_coins", "store_coins":
				bits = 124
			case "load_ref", "store_ref":
				bits = 0
			case "load_uint", "load_int", "store_uint", "store_int":
				parts := strings.Split(args, ",")
				last := strings.TrimSpace(parts[len(parts)-1])
				if v, err := strconv.Atoi(last); err == nil {
					bits = v
				}
			}
			varName := t.Text + "_" + strconv.Itoa(cellSlotOrd)
			if i >= 2 && toks[i-1].Text == "~" && i >= 4 && toks[i-3].Text == "=" {
				varName = toks[i-4].Text
			}
			ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
				ContractName:     contractName,
				Language:         ctx.lang,
				VMFamily:         ctx.vm,
				VarName:          varName,
				VarType:          t.Text + "(" + args + ")",
				SlotIndex:        cellSlotOrd,
				ByteSize:         (bits + 7) / 8,
				StorageNamespace: fmt.Sprintf("ton_cell_%s:bits=%d", fnName, bits),
				Line:             t.Line,
			})
			cellSlotOrd++
			i = closeP
			continue
		}

		// send_raw_message sink
		if t.Text == "send_raw_message" && i+1 < end && toks[i+1].Text == "(" {
			closeP := lexer.FindMatching(toks, i+1)
			expr := lexer.JoinRange(toks, i, closeP+1)
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          "send_raw_message",
				DstQualifier:     "ton_stdlib",
				EdgeKind:         "calls_external",
				ResolutionStatus: "external_unknown",
				Line:             t.Line,
				CallExpr:         expr,
			})
			ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
				FunctionFQN:   fnFQN,
				StateName:     "send_raw_message",
				ContainerName: contractName,
				OpKind:        "transfer_out",
				ValueSource:   detectValueSource(expr),
				ValueSink:     detectValueSink(expr),
				IsGuarded:     fnHasGuard,
				GuardSummary:  guardSummary,
				Line:          t.Line,
				Snippet:       expr,
			})
		}

		// Global variable reads/writes
		if t.Kind == lexer.TokIdent && globalSet[t.Text] {
			op := "read"
			if i+1 < end && toks[i+1].Text == "=" {
				op = "write"
			}
			ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
				FunctionFQN:   fnFQN,
				StateName:     t.Text,
				ContainerName: contractName,
				OpKind:        op,
				IsGuarded:     fnHasGuard,
				GuardSummary:  guardSummary,
				Line:          t.Line,
				Snippet:       lexer.JoinRange(toks, i, minInt(end, i+5)),
			})
		}

		// Calls: fname(...) or ds~method(...)
		if t.Kind == lexer.TokIdent && i+1 < end && toks[i+1].Text == "(" && !isControlKeyword(t.Text) {
			closeP := lexer.FindMatching(toks, i+1)
			qual := ""
			if i >= 2 && (toks[i-1].Text == "~" || toks[i-1].Text == ".") {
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
			if t.Text == "save_data" {
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     "contract_cell_data",
					ContainerName: contractName,
					OpKind:        "write",
					IsGuarded:     fnHasGuard,
					GuardSummary:  guardSummary,
					Line:          t.Line,
					Snippet:       callExpr,
				})
			}
		}
	}
}
