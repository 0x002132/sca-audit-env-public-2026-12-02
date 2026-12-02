package parsers

import (
	"encoding/json"
	"regexp"
	"strings"

	"ase/ir"
	"ase/lexer"
)

var (
	reTSAbiEntry        = regexp.MustCompile(`(?m)^\s*["'\x60](function|event|error)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)`)
	reTSSQL             = regexp.MustCompile(`(?i)\b(?:FROM|INTO|UPDATE|JOIN|DELETE\s+FROM)\s+["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?`)
	reTSOpcode          = regexp.MustCompile(`([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(0x[0-9a-fA-F]{4,16})`)
	reTSGet             = regexp.MustCompile(`\.get\s*\(\s*["']([A-Za-z_][A-Za-z0-9_]*)["']`)
	reTSProtoStr        = regexp.MustCompile(`(?:PROTOCOL_NAME|DOMAIN_NAME|SIGN_PATH|DOMAIN_SEPARATOR)\s*=\s*(?:Buffer\.from\s*\(\s*)?["']([^"']+)["']`)
	reTSCamel           = regexp.MustCompile(`program\.methods\.([A-Za-z_][A-Za-z0-9_]*)`)
	reTSRelayerMethod   = regexp.MustCompile(`(?:targetMethod|abiMethod|methodName|functionName)\s*:\s*["']([A-Za-z_][A-Za-z0-9_]*)["']`)
	reTSRelayerContract = regexp.MustCompile(`(?:targetContract|contractName)\s*:\s*["']([A-Za-z_][A-Za-z0-9_]*)["']`)
	reTSAnchorIxProp    = regexp.MustCompile(`(?:instruction|instructionName|ixName)\s*:\s*["']([A-Za-z_][A-Za-z0-9_]*)["']`)
	reTSEventTag        = regexp.MustCompile(`(?:eventTag|eventName|eventType|topicName|logName)\s*(?:===?|!==?|:)\s*["']([A-Z][A-Za-z0-9_]{3,})["']`)
	reTSMoveTargetFn    = regexp.MustCompile(`(?:targetFn|moveFn|entryFunction|moveTarget)\s*(?:===?|!==?|:)\s*["']([a-z_][a-z0-9_]{2,})["']`)
	reTSMoveCallTarget  = regexp.MustCompile(`["'\x60](?:[A-Za-z0-9_${}.]+::)+([A-Za-z_][A-Za-z0-9_]*)::([A-Za-z_][A-Za-z0-9_]*)["'\x60]`)
)

func parseTSJS(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	s := string(src)
	modName := defaultContainerFromPath(meta.RelPath)

	// Tokenized structural parse first so enclosing function FQNs are available for seam hints
	toks := lexer.Scan(src, lexer.DefaultConfig(meta.Language))
	parseTSJSScope(ctx, modName, toks, 0, len(toks))

	// Seam hint regex passes over raw source for multiline strings, ABIs, SQL, Opcodes
	lines := strings.Split(s, "\n")
	for _, m := range reTSAbiEntry.FindAllStringSubmatchIndex(s, -1) {
		kind := s[m[2]:m[3]]
		name := s[m[4]:m[5]]
		params := s[m[6]:m[7]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		sk := "evm_abi_ts"
		if kind == "event" {
			sk = "evm_event_ts"
		}
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   sk,
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, modName, name),
			SymbolName: name,
			SharedKey:  name,
			Signature:  name + "(" + params + ")",
			Line:       lineNum,
		})
	}
	for _, m := range reTSOpcode.FindAllStringSubmatchIndex(s, -1) {
		opName := s[m[2]:m[3]]
		hexVal := strings.ToLower(s[m[4]:m[5]])
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "ton_opcode_ts",
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, modName, opName),
			SymbolName: opName,
			SharedKey:  hexVal,
			Signature:  opName + "=" + hexVal,
			Line:       lineNum,
		})
	}
	for _, m := range reTSGet.FindAllStringSubmatchIndex(s, -1) {
		getter := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "ton_getter_ts",
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, modName, getter),
			SymbolName: getter,
			SharedKey:  getter,
			Line:       lineNum,
		})
	}
	for _, m := range reTSProtoStr.FindAllStringSubmatchIndex(s, -1) {
		lit := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "bridge_domain_sep",
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, modName, lit),
			SymbolName: lit,
			SharedKey:  lit,
			Line:       lineNum,
		})
	}
	for _, m := range reTSSQL.FindAllStringSubmatchIndex(s, -1) {
		tbl := strings.ToLower(s[m[2]:m[3]])
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		if tbl != "select" && tbl != "where" && tbl != "values" && tbl != "set" {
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
	for _, m := range reTSCamel.FindAllStringSubmatchIndex(s, -1) {
		ix := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "anchor_idl_ts",
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, modName, ix),
			SymbolName: ix,
			SharedKey:  toSnakeCase(ix),
			Line:       lineNum,
		})
	}
	// Detect inline Anchor IDL instruction objects (`instructions: [ { name: "depositNative" ... } ]` or `name: 'deposit_native'`)
	if strings.Contains(s, "instructions") && (strings.Contains(s, "Idl") || strings.Contains(s, "discriminator")) {
		reIxName := regexp.MustCompile(`name\s*:\s*["']([A-Za-z_][A-Za-z0-9_]*)["']`)
		for _, m := range reIxName.FindAllStringSubmatchIndex(s, -1) {
			ix := s[m[2]:m[3]]
			lineNum := 1 + strings.Count(s[:m[0]], "\n")
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "anchor_idl_ts",
				Role:       "consumer",
				SymbolFQN:  makeFQN(ctx.repo, modName, ix),
				SymbolName: ix,
				SharedKey:  toSnakeCase(ix),
				Line:       lineNum,
			})
		}
	}
	// Relayer descriptor properties (EVM targetMethod & Anchor instruction)
	for _, m := range reTSRelayerMethod.FindAllStringSubmatchIndex(s, -1) {
		method := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		winStart := maxInt(0, m[0]-250)
		winEnd := minInt(len(s), m[1]+250)
		var details map[string]any
		if cm := reTSRelayerContract.FindStringSubmatch(s[winStart:winEnd]); len(cm) == 2 {
			details = map[string]any{"contract": cm[1]}
		}
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "evm_abi_ts",
			Role:       "consumer",
			SymbolFQN:  ctx.enclosingFuncFQN(modName, lineNum, method),
			SymbolName: method,
			SharedKey:  method,
			Line:       lineNum,
			Details:    details,
		})
	}
	for _, m := range reTSAnchorIxProp.FindAllStringSubmatchIndex(s, -1) {
		ix := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "anchor_idl_ts",
			Role:       "consumer",
			SymbolFQN:  ctx.enclosingFuncFQN(modName, lineNum, ix),
			SymbolName: ix,
			SharedKey:  toSnakeCase(ix),
			Line:       lineNum,
		})
	}
	for _, m := range reTSEventTag.FindAllStringSubmatchIndex(s, -1) {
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
	for _, m := range reTSMoveTargetFn.FindAllStringSubmatchIndex(s, -1) {
		fnName := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "move_bcs_bridge",
			Role:       "consumer",
			SymbolFQN:  ctx.enclosingFuncFQN(modName, lineNum, fnName),
			SymbolName: fnName,
			SharedKey:  fnName,
			Line:       lineNum,
		})
	}
	// Sui/Aptos moveCall <pkg>::<mod>::<fn> targets
	if strings.Contains(s, "moveCall") || strings.Contains(s, "@mysten/sui") || strings.Contains(s, "aptos") {
		for _, m := range reTSMoveCallTarget.FindAllStringSubmatchIndex(s, -1) {
			suiMod := s[m[2]:m[3]]
			suiFn := s[m[4]:m[5]]
			lineNum := 1 + strings.Count(s[:m[0]], "\n")
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "move_bcs_bridge",
				Role:       "consumer",
				SymbolFQN:  ctx.enclosingFuncFQN(modName, lineNum, suiMod+"::"+suiFn),
				SymbolName: suiMod + "::" + suiFn,
				SharedKey:  suiFn,
				Line:       lineNum,
				Details:    map[string]any{"module": suiMod, "contract": suiMod},
			})
		}
	}
	_ = lines

	extractTSEthersSeams(ctx, modName, toks, s)
	return ctx.fir
}

func parseTSJSScope(ctx *parseCtx, containerName string, toks []lexer.Token, start, end int) {
	i := start
	for i < end {
		t := toks[i]

		if t.Text == "import" {
			stmtEnd := findTSStmtEnd(toks, i, end)
			var impPath string
			for k := i + 1; k < stmtEnd; k++ {
				if toks[k].Kind == lexer.TokString {
					impPath = lexer.Unquote(toks[k].Text)
				}
			}
			if impPath != "" {
				ctx.addImport(impPath, "", nil, t.Line)
			}
			i = stmtEnd + 1
			continue
		}

		// class Name [extends Base] { ... }
		if t.Text == "class" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			cName := toks[i+1].Text
			var bases []string
			k := i + 2
			for k < end && toks[k].Text != "{" {
				if (toks[k].Text == "extends" || toks[k].Text == "implements") && k+1 < end && toks[k+1].Kind == lexer.TokIdent {
					bases = append(bases, toks[k+1].Text)
				}
				k++
			}
			if k < end && toks[k].Text == "{" {
				closeC := lexer.FindMatching(toks, k)
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:       makeFQN(ctx.repo, "", cName),
					Name:      cName,
					Kind:      "class",
					Language:  ctx.lang,
					VMFamily:  ctx.vm,
					Repo:      ctx.repo,
					Bases:     bases,
					StartLine: t.Line,
					EndLine:   toks[closeC].Line,
				})
				parseTSJSClassBody(ctx, cName, toks, k+1, closeC)
				i = closeC + 1
				continue
			}
		}

		// interface / type Name
		if (t.Text == "interface" || t.Text == "type") && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			tName := toks[i+1].Text
			if t.Text == "interface" {
				k := i + 2
				for k < end && toks[k].Text != "{" {
					k++
				}
				if k < end {
					closeI := lexer.FindMatching(toks, k)
					ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
						FQN:       makeFQN(ctx.repo, containerName, tName),
						Name:      tName,
						Kind:      "interface",
						Language:  ctx.lang,
						VMFamily:  ctx.vm,
						Repo:      ctx.repo,
						StartLine: t.Line,
						EndLine:   toks[closeI].Line,
					})
					extractTSInterfaceStorage(ctx, tName, toks, k+1, closeI)
					i = closeI + 1
					continue
				}
			}
		}

		// [export] [async] function name(...) { ... }
		if t.Text == "function" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			fnName := toks[i+1].Text
			pIdx := i + 2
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
				fqn := makeFQN(ctx.repo, containerName, fnName)
				analyzeTSJSBody(ctx, containerName, fqn, toks, bIdx+1, closeFn)
				isExp := i > start && (toks[i-1].Text == "export" || (i >= 2 && toks[i-2].Text == "export"))
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:                    fqn,
					Name:                   fnName,
					Kind:                   "function",
					Language:               ctx.lang,
					VMFamily:               ctx.vm,
					Repo:                   ctx.repo,
					ParentName:             containerName,
					Visibility:             ternaryVis(isExp, "public", "internal"),
					Signature:              sig,
					StartLine:              t.Line,
					EndLine:                toks[closeFn].Line,
					IsEntrypoint:           isExp,
					IsUnprivilegedCallable: isExp,
				})
				i = closeFn + 1
				continue
			}
		}

		// const/let/var foo = [async] (...) => { ... }
		if (t.Text == "const" || t.Text == "let" || t.Text == "var") && i+3 < end && toks[i+1].Kind == lexer.TokIdent && toks[i+2].Text == "=" {
			fnName := toks[i+1].Text
			k := i + 3
			if k < end && toks[k].Text == "async" {
				k++
			}
			if k < end && toks[k].Text == "(" {
				closeP := lexer.FindMatching(toks, k)
				arrowIdx := closeP + 1
				for arrowIdx < end && arrowIdx < closeP+12 && toks[arrowIdx].Text != "=>" && toks[arrowIdx].Text != ";" {
					arrowIdx++
				}
				if arrowIdx < end && toks[arrowIdx].Text == "=>" && arrowIdx+1 < end && toks[arrowIdx+1].Text == "{" {
					closeFn := lexer.FindMatching(toks, arrowIdx+1)
					fqn := makeFQN(ctx.repo, containerName, fnName)
					analyzeTSJSBody(ctx, containerName, fqn, toks, arrowIdx+2, closeFn)
					isExp := i > start && toks[i-1].Text == "export"
					ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
						FQN:                    fqn,
						Name:                   fnName,
						Kind:                   "function",
						Language:               ctx.lang,
						VMFamily:               ctx.vm,
						Repo:                   ctx.repo,
						ParentName:             containerName,
						Visibility:             ternaryVis(isExp, "public", "internal"),
						Signature:              fnName + lexer.JoinRange(toks, k, arrowIdx),
						StartLine:              t.Line,
						EndLine:                toks[closeFn].Line,
						IsEntrypoint:           isExp,
						IsUnprivilegedCallable: isExp,
					})
					i = closeFn + 1
					continue
				}
			}
		}

		i++
	}
}

func parseTSJSClassBody(ctx *parseCtx, className string, toks []lexer.Token, start, end int) {
	seenProps := make(map[string]bool)
	slotIdx := 0
	i := start
	for i < end {
		t := toks[i]
		if t.Kind == lexer.TokIdent && !isControlKeyword(t.Text) && i+1 < end && toks[i+1].Text == "(" {
			fnName := t.Text
			closeP := lexer.FindMatching(toks, i+1)
			bIdx := closeP + 1
			for bIdx < end && toks[bIdx].Text != "{" && toks[bIdx].Text != ";" {
				bIdx++
			}
			if bIdx < end && toks[bIdx].Text == "{" {
				closeFn := lexer.FindMatching(toks, bIdx)
				fqn := makeFQN(ctx.repo, className, fnName)
				analyzeTSJSBody(ctx, className, fqn, toks, bIdx+1, closeFn)
				if fnName == "constructor" {
					for p := bIdx + 1; p+3 < closeFn; p++ {
						if toks[p].Text == "this" && toks[p+1].Text == "." && toks[p+2].Kind == lexer.TokIdent && toks[p+3].Text == "=" {
							prop := toks[p+2].Text
							if !seenProps[prop] {
								seenProps[prop] = true
								ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
									ContractName:     className,
									Language:         ctx.lang,
									VMFamily:         ctx.vm,
									VarName:          prop,
									VarType:          "js_prop",
									SlotIndex:        slotIdx,
									StorageNamespace: "js_class_state",
									Line:             toks[p].Line,
								})
								slotIdx++
							}
						}
					}
				}
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:          fqn,
					Name:         fnName,
					Kind:         "function",
					Language:     ctx.lang,
					VMFamily:     ctx.vm,
					Repo:         ctx.repo,
					ParentName:   className,
					Visibility:   "public",
					Signature:    fnName + lexer.JoinRange(toks, i+1, bIdx),
					StartLine:    t.Line,
					EndLine:      toks[closeFn].Line,
					IsEntrypoint: fnName != "constructor",
				})
				i = closeFn + 1
				continue
			}
		}
		i++
	}
}

func analyzeTSJSBody(ctx *parseCtx, containerName, fnFQN string, toks []lexer.Token, start, end int) {
	fnHasGuard := false
	guardSummary := ""
	for i := start; i < end; i++ {
		t := toks[i]

		// Guard: if (<cond>) throw ... / if (<cond>) { throw ... }
		if t.Text == "if" && i+1 < end && toks[i+1].Text == "(" {
			cond, closeP := extractBalancedExpr(toks, i+1)
			hasThrow := false
			if closeP+1 < end && toks[closeP+1].Text == "throw" {
				hasThrow = true
			} else if closeP+2 < end && toks[closeP+1].Text == "{" && toks[closeP+2].Text == "throw" {
				hasThrow = true
			}
			if hasThrow {
				gKind := "require"
				if isPauseGuardName("if_throw", cond) {
					gKind = "pause_check"
				}
				role := ""
				if isAuthGuardName("if_throw", cond) {
					role = cond
				}
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:     fnFQN,
					GuardKind:       gKind,
					GuardName:       "if_throw",
					ConditionExpr:   cond,
					RoleOrAuthority: role,
					Line:            t.Line,
				})
				fnHasGuard = true
				if guardSummary == "" {
					guardSummary = "if_throw"
				}
			}
		}

		// State flows: obj.field writes & reads (e.g. state.total += x, this.paused = true, reg.totalProcessed)
		if t.Kind == lexer.TokIdent && (t.Text == "this" || !isControlKeyword(t.Text)) && !isTSStdlibIdent(t.Text) && (i == start || toks[i-1].Text != ".") && i+2 < end && toks[i+1].Text == "." && toks[i+2].Kind == lexer.TokIdent {
			field := toks[i+2].Text
			if !(i+3 < end && toks[i+3].Text == "(") {
				k := i + 3
				for k < end {
					if toks[k].Text == "[" {
						k = lexer.FindMatching(toks, k) + 1
					} else {
						break
					}
				}
				isChainedCall := k < end && toks[k].Text == "." && k+2 < end && toks[k+2].Text == "("
				if !isChainedCall {
					op := "read"
					if k < end {
						switch toks[k].Text {
						case "=":
							op = "write"
						case "+=", "++":
							op = "increment"
						case "-=", "--":
							op = "decrement"
						case "*=", "/=":
							op = "write"
						}
					}
					if strings.Contains(strings.ToLower(field), "pause") && op != "read" {
						op = "pause"
					}
					if op != "read" || !isTSGenericProp(field) {
						snipEnd := minInt(end, k+5)
						snip := lexer.JoinRange(toks, i, snipEnd)
						ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
							FunctionFQN:   fnFQN,
							StateName:     field,
							ContainerName: containerName,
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

		if t.Kind == lexer.TokIdent && i+1 < end && toks[i+1].Text == "(" && !isControlKeyword(t.Text) {
			closeP := lexer.FindMatching(toks, i+1)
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
			// Detect viem/ethers encodeFunctionData / writeContract / readContract({ functionName: 'foo' })
			if (t.Text == "encodeFunctionData" || t.Text == "writeContract" || t.Text == "readContract" || t.Text == "simulateContract" || t.Text == "parseEventLogs") && closeP > i+1 {
				for k := i + 2; k < closeP; k++ {
					if (toks[k].Text == "functionName" || toks[k].Text == "eventName") && k+2 < closeP && toks[k+2].Kind == lexer.TokString {
						targetName := lexer.Unquote(toks[k+2].Text)
						sk := "evm_abi_ts"
						if toks[k].Text == "eventName" {
							sk = "evm_event_ts"
						}
						ctx.addSeamHint(ir.SeamHintIR{
							SeamKind:   sk,
							Role:       "consumer",
							SymbolFQN:  fnFQN,
							SymbolName: targetName,
							SharedKey:  targetName,
							Line:       toks[k].Line,
						})
					}
				}
			}
		}
	}
}

func parseJSONABI(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	modName := defaultContainerFromPath(meta.RelPath)

	var obj map[string]any
	var arr []map[string]any
	if err := json.Unmarshal(src, &obj); err == nil {
		if abiRaw, ok := obj["abi"]; ok {
			b, _ := json.Marshal(abiRaw)
			_ = json.Unmarshal(b, &arr)
		}
		if ixs, ok := obj["instructions"].([]any); ok {
			for _, item := range ixs {
				if m, ok := item.(map[string]any); ok {
					if name, ok := m["name"].(string); ok && name != "" {
						fqn := makeFQN(ctx.repo, modName, name)
						ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
							FQN:        fqn,
							Name:       name,
							Kind:       "instruction",
							Language:   ctx.lang,
							VMFamily:   ctx.vm,
							Repo:       ctx.repo,
							ParentName: modName,
							StartLine:  1,
							EndLine:    1,
						})
						ctx.addSeamHint(ir.SeamHintIR{
							SeamKind:   "anchor_idl_ts",
							Role:       "consumer",
							SymbolFQN:  fqn,
							SymbolName: name,
							SharedKey:  toSnakeCase(name),
							Line:       1,
						})
					}
				}
			}
		}
	} else {
		_ = json.Unmarshal(src, &arr)
	}

	for _, entry := range arr {
		typ, _ := entry["type"].(string)
		name, _ := entry["name"].(string)
		if name == "" {
			continue
		}
		fqn := makeFQN(ctx.repo, modName, name)
		ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
			FQN:        fqn,
			Name:       name,
			Kind:       "abi_entry",
			Language:   ctx.lang,
			VMFamily:   ctx.vm,
			Repo:       ctx.repo,
			ParentName: modName,
			StartLine:  1,
			EndLine:    1,
		})
		if typ == "function" {
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "evm_abi_ts",
				Role:       "consumer",
				SymbolFQN:  fqn,
				SymbolName: name,
				SharedKey:  name,
				Line:       1,
			})
		} else if typ == "event" {
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "evm_event_ts",
				Role:       "consumer",
				SymbolFQN:  fqn,
				SymbolName: name,
				SharedKey:  name,
				Line:       1,
			})
		}
	}
	return ctx.fir
}

func findTSStmtEnd(toks []lexer.Token, start, end int) int {
	depth := 0
	for k := start; k < end; k++ {
		switch toks[k].Text {
		case "{", "(", "[":
			depth++
		case "}", ")", "]":
			if depth > 0 {
				depth--
			}
		case ";", "\n":
			if depth == 0 {
				return k
			}
		}
	}
	return end - 1
}

func toSnakeCase(s string) string {
	var sb strings.Builder
	for i, r := range s {
		if r >= 'A' && r <= 'Z' {
			if i > 0 {
				sb.WriteByte('_')
			}
			sb.WriteByte(byte(r + ('a' - 'A')))
		} else {
			sb.WriteRune(r)
		}
	}
	return sb.String()
}

func ternaryVis(cond bool, a, b string) string {
	if cond {
		return a
	}
	return b
}

func extractTSInterfaceStorage(ctx *parseCtx, ifaceName string, toks []lexer.Token, start, end int) {
	depth := 0
	slotIdx := 0
	i := start
	for i < end {
		t := toks[i]
		switch t.Text {
		case "{", "(", "[", "<":
			depth++
			i++
			continue
		case "}", ")", "]", ">":
			if depth > 0 {
				depth--
			}
			i++
			continue
		}
		if depth == 0 && t.Kind == lexer.TokIdent && !isControlKeyword(t.Text) {
			fName := t.Text
			colIdx := i + 1
			if colIdx < end && toks[colIdx].Text == "?" {
				colIdx++
			}
			if colIdx < end && toks[colIdx].Text == ":" {
				d := 0
				k := colIdx + 1
				for k < end {
					if toks[k].Text == "{" || toks[k].Text == "(" || toks[k].Text == "[" || toks[k].Text == "<" {
						d++
					} else if toks[k].Text == "}" || toks[k].Text == ")" || toks[k].Text == "]" || toks[k].Text == ">" {
						if d > 0 {
							d--
						}
					} else if d == 0 {
						if toks[k].Text == ";" || toks[k].Text == "," {
							break
						}
						if k > colIdx+1 && toks[k].Line > toks[k-1].Line {
							break
						}
					}
					k++
				}
				fType := lexer.JoinRange(toks, colIdx+1, k)
				if fType != "" {
					ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
						ContractName:       ifaceName,
						Language:           ctx.lang,
						VMFamily:           ctx.vm,
						VarName:            fName,
						VarType:            fType,
						SlotIndex:          slotIdx,
						IsMappingOrDynamic: strings.Contains(fType, "[]") || strings.Contains(fType, "Record") || strings.Contains(fType, "Map"),
						StorageNamespace:   "ts_interface",
						Line:               t.Line,
					})
					slotIdx++
				}
				if k < end && (toks[k].Text == ";" || toks[k].Text == ",") {
					i = k + 1
				} else {
					i = k
				}
				continue
			}
		}
		i++
	}
}

func extractTSEthersSeams(ctx *parseCtx, modName string, toks []lexer.Token, srcStr string) {
	n := len(toks)
	bindings := make(map[string]string)
	hasTypechainOrEthers := strings.Contains(srcStr, "ethers") || strings.Contains(srcStr, "typechain") || strings.Contains(srcStr, "hardhat")

	// Pass 1: collect Hardhat/Ethers/TypeChain contract variable bindings
	for i := 0; i < n; i++ {
		t := toks[i]
		// const|let|var x = ... or x = ...
		if t.Kind == lexer.TokIdent && !isControlKeyword(t.Text) && i+1 < n && toks[i+1].Text == "=" {
			varName := t.Text
			k := i + 2
			if k < n && toks[k].Text == "await" {
				k++
			}
			// Scan statement up to `;` or `)` or newline change for getContractFactory / getContractAt / .deploy
			stmtEnd := findTSStmtEnd(toks, i, n)
			for p := k; p < stmtEnd; p++ {
				if (toks[p].Text == "getContractFactory" || toks[p].Text == "getContractAt") && p+2 < stmtEnd && toks[p+1].Text == "(" && toks[p+2].Kind == lexer.TokString {
					cName := lexer.Unquote(toks[p+2].Text)
					if cName != "" {
						bindings[varName] = cName
					}
					break
				}
				if toks[p].Text == "deploy" && p >= 2 && toks[p-1].Text == "." {
					// Trace receiver root (handles factory.deploy(...) and factory.connect(...).deploy(...))
					recv := tsReceiverRoot(toks, p-2, k)
					if cName, ok := bindings[recv]; ok {
						bindings[varName] = cName
					}
					break
				}
			}
		}
		// TypeScript TypeChain typed param/var: `permitContract: ERC20PermitMock`
		if hasTypechainOrEthers && t.Kind == lexer.TokIdent && !isControlKeyword(t.Text) && i+2 < n && toks[i+1].Text == ":" && toks[i+2].Kind == lexer.TokIdent {
			typeName := toks[i+2].Text
			if len(typeName) >= 2 && typeName[0] >= 'A' && typeName[0] <= 'Z' && !isNonContractTSType(typeName) {
				if _, exists := bindings[t.Text]; !exists {
					bindings[t.Text] = typeName
				}
			}
		}
	}

	// Pass 2: extract positional ABI calls, Hardhat events, and bound contract method calls
	for i := 0; i < n; i++ {
		t := toks[i]

		// Positional encodeFunctionData('fn', ...) / decodeFunctionResult('fn', ...) / getFunction('fn')
		if (t.Text == "encodeFunctionData" || t.Text == "decodeFunctionResult" || t.Text == "getFunction") && i+2 < n && toks[i+1].Text == "(" && toks[i+2].Kind == lexer.TokString {
			raw := lexer.Unquote(toks[i+2].Text)
			if paren := strings.Index(raw, "("); paren > 0 {
				raw = raw[:paren]
			}
			if len(raw) >= 2 && isSimpleIdent(raw) {
				var details map[string]any
				if i >= 2 && toks[i-1].Text == "." {
					recv := tsReceiverRoot(toks, i-2, maxInt(0, i-8))
					if cName, ok := bindings[recv]; ok {
						details = map[string]any{"contract": cName}
					}
				}
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "evm_abi_ts",
					Role:       "consumer",
					SymbolFQN:  ctx.enclosingFuncFQN(modName, t.Line, raw),
					SymbolName: raw,
					SharedKey:  raw,
					Line:       t.Line,
					Details:    details,
				})
			}
		}

		// .to.emit(targetVar, 'EventName')
		if t.Text == "emit" && i >= 2 && toks[i-1].Text == "." && toks[i-2].Text == "to" && i+1 < n && toks[i+1].Text == "(" {
			closeP := lexer.FindMatching(toks, i+1)
			var targetContract string
			for k := i + 2; k < closeP; k++ {
				if toks[k].Kind == lexer.TokIdent {
					if cName, ok := bindings[toks[k].Text]; ok && targetContract == "" {
						targetContract = cName
					}
				} else if toks[k].Kind == lexer.TokString {
					evName := lexer.Unquote(toks[k].Text)
					if len(evName) >= 2 && isSimpleIdent(evName) {
						var details map[string]any
						if targetContract != "" {
							details = map[string]any{"contract": targetContract}
						}
						ctx.addSeamHint(ir.SeamHintIR{
							SeamKind:   "evm_event_ts",
							Role:       "consumer",
							SymbolFQN:  ctx.enclosingFuncFQN(modName, toks[k].Line, evName),
							SymbolName: evName,
							SharedKey:  evName,
							Line:       toks[k].Line,
							Details:    details,
						})
					}
				}
			}
		}

		// queryFilter('EventName') / filters.EventName(...)
		if t.Text == "queryFilter" && i+2 < n && toks[i+1].Text == "(" && toks[i+2].Kind == lexer.TokString {
			evName := lexer.Unquote(toks[i+2].Text)
			if len(evName) >= 2 && isSimpleIdent(evName) {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "evm_event_ts",
					Role:       "consumer",
					SymbolFQN:  ctx.enclosingFuncFQN(modName, t.Line, evName),
					SymbolName: evName,
					SharedKey:  evName,
					Line:       t.Line,
				})
			}
		}
		if t.Text == "filters" && i >= 2 && toks[i-1].Text == "." && i+2 < n && toks[i+1].Text == "." && toks[i+2].Kind == lexer.TokIdent {
			evName := toks[i+2].Text
			var details map[string]any
			if cName, ok := bindings[toks[i-2].Text]; ok {
				details = map[string]any{"contract": cName}
			}
			ctx.addSeamHint(ir.SeamHintIR{
				SeamKind:   "evm_event_ts",
				Role:       "consumer",
				SymbolFQN:  ctx.enclosingFuncFQN(modName, t.Line, evName),
				SymbolName: evName,
				SharedKey:  evName,
				Line:       t.Line,
				Details:    details,
			})
		}

		// Bound contract method call: <var>.<method>(...) or <var>.connect(...).<method>(...)
		if t.Kind == lexer.TokIdent && i+1 < n && toks[i+1].Text == "(" && i >= 2 && toks[i-1].Text == "." && !isEthersLifecycleHelper(t.Text) {
			recv := tsReceiverRoot(toks, i-2, maxInt(0, i-12))
			if cName, ok := bindings[recv]; ok {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "evm_abi_ts",
					Role:       "consumer",
					SymbolFQN:  ctx.enclosingFuncFQN(modName, t.Line, t.Text),
					SymbolName: t.Text,
					SharedKey:  t.Text,
					Line:       t.Line,
					Details:    map[string]any{"contract": cName},
				})
			}
		}
	}
}

func tsReceiverRoot(toks []lexer.Token, idx, floor int) string {
	k := idx
	for k >= floor {
		if toks[k].Text == ")" {
			// Walk backwards to matching `(`
			depth := 1
			k--
			for k >= floor && depth > 0 {
				if toks[k].Text == ")" {
					depth++
				} else if toks[k].Text == "(" {
					depth--
				}
				k--
			}
			// Skip `.connect` etc.
			if k >= floor && toks[k].Kind == lexer.TokIdent && k-1 >= floor && toks[k-1].Text == "." {
				k -= 2
				continue
			}
			break
		}
		if toks[k].Kind == lexer.TokIdent {
			if k-1 >= floor && toks[k-1].Text == "." {
				k -= 2
				continue
			}
			return toks[k].Text
		}
		break
	}
	return ""
}

func isSimpleIdent(s string) bool {
	if s == "" {
		return false
	}
	for i := 0; i < len(s); i++ {
		c := s[i]
		if !((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_' || (i > 0 && c >= '0' && c <= '9')) {
			return false
		}
	}
	return true
}

func isNonContractTSType(t string) bool {
	switch t {
	case "Promise", "Array", "Record", "Map", "Set", "Error", "Buffer",
		"Uint8Array", "BigInt", "String", "Number", "Boolean", "Object", "Function",
		"Wallet", "Signer", "HardhatEthersSigner", "Contract", "ContractFactory",
		"Interface", "AbiCoder", "Signature", "Provider", "TransactionResponse",
		"TransactionReceipt", "TypedDataDomain", "BytesLike", "BigNumberish", "AddressLike":
		return true
	}
	return false
}

func isEthersLifecycleHelper(m string) bool {
	switch m {
	case "connect", "wait", "deploy", "waitForDeployment", "getAddress",
		"target", "interface", "filters", "on", "once", "off", "removeAllListeners",
		"estimateGas", "populateTransaction", "staticCall", "send", "then",
		"catch", "finally", "toString", "valueOf", "attach", "deployed", "getFunction":
		return true
	}
	return false
}

func isTSStdlibIdent(name string) bool {
	switch name {
	case "console", "Math", "Object", "Array", "JSON", "Promise", "Number",
		"String", "Boolean", "BigInt", "Buffer", "process", "fs", "path",
		"ethers", "Error", "Date", "RegExp", "Map", "Set":
		return true
	}
	return false
}

func isTSGenericProp(prop string) bool {
	switch prop {
	case "length", "size", "message", "stack", "prototype", "constructor",
		"default", "address", "interface", "filters", "provider", "target":
		return true
	}
	return false
}
