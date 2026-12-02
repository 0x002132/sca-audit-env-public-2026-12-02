package parsers

import (
	"regexp"
	"strings"

	"ase/ir"
	"ase/lexer"
)

var (
	reRustMakeAddr = regexp.MustCompile(`make_address\s*\(\s*0x([0-9a-fA-F]{1,8})\s*,\s*0x([0-9a-fA-F]{1,32})\s*\)`)
	reRustEthabiFn = regexp.MustCompile(`ethabi::Function\s*\{[^}]{0,200}?name:\s*"([A-Za-z_][A-Za-z0-9_]*)"`)
	reRustSelector = regexp.MustCompile(`\b([A-Z0-9]+)_([A-Z0-9_]+)_SELECTOR\b`)
)

func parseRust(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	defaultMod := defaultContainerFromPath(meta.RelPath)
	s := string(src)

	for _, m := range reRustMakeAddr.FindAllStringSubmatchIndex(s, -1) {
		hi := strings.ToLower(s[m[2]:m[3]])
		lo := strings.ToLower(s[m[4]:m[5]])
		if len(hi) < 8 {
			hi = strings.Repeat("0", 8-len(hi)) + hi
		}
		if len(lo) < 32 {
			lo = strings.Repeat("0", 32-len(lo)) + lo
		}
		addr := "0x" + hi + lo
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "evm_precompile",
			Role:       "producer",
			SymbolFQN:  makeFQN(ctx.repo, defaultMod, "precompile_"+addr),
			SymbolName: addr,
			SharedKey:  addr,
			Signature:  s[m[0]:m[1]],
			Line:       lineNum,
		})
	}
	for _, m := range reRustEthabiFn.FindAllStringSubmatchIndex(s, -1) {
		fnName := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "evm_abi_ts",
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, defaultMod, fnName),
			SymbolName: fnName,
			SharedKey:  fnName,
			Signature:  "ethabi::Function",
			Line:       lineNum,
		})
	}
	if strings.Contains(s, "ethabi") || strings.Contains(s, "_SELECTOR") {
		for _, m := range reRustSelector.FindAllStringSubmatchIndex(s, -1) {
			fullSym := s[m[0]:m[1]]
			prefix := s[m[2]:m[3]]
			rest := s[m[4]:m[5]]
			rawMethod := prefix + "_" + rest
			var details map[string]any
			switch prefix {
			case "ERC20", "ERC721", "ERC1155", "NEP141", "WNEAR", "AURORA", "EVM":
				rawMethod = rest
				if prefix == "ERC20" && strings.Contains(s, "EvmErc20") {
					details = map[string]any{"contract": "EvmErc20"}
				}
			}
			camelName := upperSnakeToCamel(rawMethod)
			if len(camelName) >= 2 {
				lineNum := 1 + strings.Count(s[:m[0]], "\n")
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "evm_abi_ts",
					Role:       "consumer",
					SymbolFQN:  makeFQN(ctx.repo, defaultMod, camelName),
					SymbolName: camelName,
					SharedKey:  camelName,
					Signature:  fullSym,
					Line:       lineNum,
					Details:    details,
				})
			}
		}
	}

	toks := lexer.Scan(src, lexer.DefaultConfig("rust"))
	parseRustScope(ctx, defaultMod, toks, 0, len(toks), false)
	return ctx.fir
}

func upperSnakeToCamel(s string) string {
	parts := strings.Split(strings.ToLower(s), "_")
	var sb strings.Builder
	for _, p := range parts {
		if p == "" {
			continue
		}
		if sb.Len() == 0 {
			sb.WriteString(p)
		} else {
			if p[0] >= 'a' && p[0] <= 'z' {
				sb.WriteByte(p[0] - ('a' - 'A'))
			} else {
				sb.WriteByte(p[0])
			}
			sb.WriteString(p[1:])
		}
	}
	return sb.String()
}

func parseRustScope(ctx *parseCtx, containerName string, toks []lexer.Token, start, end int, inProgramMod bool) {
	var pendingAttrs []string
	i := start

	for i < end {
		t := toks[i]

		// Attributes #[...] or #![...]
		if t.Text == "#" && i+1 < end {
			if toks[i+1].Text == "[" {
				closeB := lexer.FindMatching(toks, i+1)
				pendingAttrs = append(pendingAttrs, lexer.JoinRange(toks, i, closeB+1))
				i = closeB + 1
				continue
			}
			if toks[i+1].Text == "!" && i+2 < end && toks[i+2].Text == "[" {
				closeB := lexer.FindMatching(toks, i+2)
				pendingAttrs = append(pendingAttrs, lexer.JoinRange(toks, i, closeB+1))
				i = closeB + 1
				continue
			}
		}

		// use ...;
		if t.Text == "use" || (t.Text == "pub" && i+1 < end && toks[i+1].Text == "use") {
			stmtEnd := findStmtEnd(toks, i)
			ctx.addImport(lexer.JoinRange(toks, i, stmtEnd), "", nil, t.Line)
			pendingAttrs = nil
			i = stmtEnd + 1
			continue
		}

		// const NAME: TYPE = VAL;
		if t.Text == "const" || (t.Text == "pub" && i+1 < end && toks[i+1].Text == "const") {
			cIdx := i
			if t.Text == "pub" {
				cIdx++
			}
			if cIdx+1 < end && toks[cIdx+1].Kind == lexer.TokIdent {
				stmtEnd := findStmtEnd(toks, i)
				cName := toks[cIdx+1].Text
				fqn := makeFQN(ctx.repo, containerName, cName)
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        fqn,
					Name:       cName,
					Kind:       "constant",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: containerName,
					Signature:  lexer.JoinRange(toks, i, stmtEnd),
					StartLine:  t.Line,
					EndLine:    toks[stmtEnd].Line,
				})
				// Bridge domain separator constant detection
				for k := cIdx + 2; k < stmtEnd; k++ {
					if toks[k].Kind == lexer.TokString {
						lit := lexer.Unquote(toks[k].Text)
						if len(lit) >= 3 && (strings.Contains(strings.ToUpper(cName), "SIGN") || strings.Contains(strings.ToUpper(cName), "DOMAIN") || strings.Contains(strings.ToUpper(cName), "PROTOCOL") || strings.Contains(strings.ToUpper(cName), "SEED")) {
							ctx.addSeamHint(ir.SeamHintIR{
								SeamKind:   "bridge_domain_sep",
								Role:       "producer",
								SymbolFQN:  fqn,
								SymbolName: cName,
								SharedKey:  lit,
								Line:       t.Line,
							})
						}
					}
				}
				pendingAttrs = nil
				i = stmtEnd + 1
				continue
			}
		}

		// Skip pub / pub(crate) prefix for items
		itemIdx := i
		vis := "private"
		if t.Text == "pub" {
			vis = "public"
			itemIdx++
			if itemIdx < end && toks[itemIdx].Text == "(" {
				closeV := lexer.FindMatching(toks, itemIdx)
				vis = "pub" + lexer.JoinRange(toks, itemIdx, closeV+1)
				itemIdx = closeV + 1
			}
		}

		if itemIdx >= end {
			break
		}
		kw := toks[itemIdx].Text

		// mod Name { ... }
		if kw == "mod" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			modName := toks[itemIdx+1].Text
			if itemIdx+2 < end && toks[itemIdx+2].Text == "{" {
				closeM := lexer.FindMatching(toks, itemIdx+2)
				isProg := hasAttrContaining(pendingAttrs, "program")
				isContract := hasAttrContaining(pendingAttrs, "starknet::contract") || isProg
				kind := "module"
				if isProg {
					kind = "program"
				} else if isContract {
					kind = "contract"
				}
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, containerName, modName),
					Name:       modName,
					Kind:       kind,
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: containerName,
					Visibility: vis,
					Decorators: pendingAttrs,
					StartLine:  t.Line,
					EndLine:    toks[closeM].Line,
				})
				pendingAttrs = nil
				parseRustScope(ctx, modName, toks, itemIdx+3, closeM, isProg || inProgramMod)
				i = closeM + 1
				continue
			}
			stmtEnd := findStmtEnd(toks, itemIdx)
			pendingAttrs = nil
			i = stmtEnd + 1
			continue
		}

		// trait Name { ... } (including #[ext_contract(ext_x)] pub trait)
		if kw == "trait" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			trName := toks[itemIdx+1].Text
			bIdx := itemIdx + 2
			for bIdx < end && toks[bIdx].Text != "{" {
				bIdx++
			}
			if bIdx < end {
				closeT := lexer.FindMatching(toks, bIdx)
				isExtContract := hasAttrContaining(pendingAttrs, "ext_contract")
				fqn := makeFQN(ctx.repo, containerName, trName)
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        fqn,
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
				parseRustTraitMethods(ctx, trName, toks, bIdx+1, closeT, isExtContract)
				pendingAttrs = nil
				i = closeT + 1
				continue
			}
		}

		// impl [Trait for] Type { ... }
		if kw == "impl" {
			bIdx := itemIdx + 1
			for bIdx < end && toks[bIdx].Text != "{" {
				bIdx++
			}
			if bIdx < end {
				closeImpl := lexer.FindMatching(toks, bIdx)
				header := lexer.JoinRange(toks, itemIdx+1, bIdx)
				implTarget := containerName
				traitName := ""
				if parts := strings.Split(header, " for "); len(parts) == 2 {
					traitName = strings.TrimSpace(parts[0])
					implTarget = stripRustGenerics(strings.TrimSpace(parts[1]))
				} else {
					implTarget = stripRustGenerics(strings.TrimSpace(header))
				}
				if implTarget == "" {
					implTarget = containerName
				}
				var bases []string
				if traitName != "" {
					bases = append(bases, traitName)
				}
				isNearImpl := hasAttrContaining(pendingAttrs, "near")
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, containerName, implTarget),
					Name:       implTarget,
					Kind:       "impl",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: containerName,
					Decorators: pendingAttrs,
					Bases:      bases,
					StartLine:  t.Line,
					EndLine:    toks[closeImpl].Line,
				})
				_ = isNearImpl
				pendingAttrs = nil
				parseRustScope(ctx, implTarget, toks, bIdx+1, closeImpl, inProgramMod)
				i = closeImpl + 1
				continue
			}
		}

		// struct Name { ... } (NEAR #[near(contract_state)], Anchor #[account], #[derive(Accounts)])
		if kw == "struct" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			sName := toks[itemIdx+1].Text
			bIdx := itemIdx + 2
			for bIdx < end && toks[bIdx].Text != "{" && toks[bIdx].Text != ";" {
				bIdx++
			}
			closeS := bIdx
			var fields []rustFieldInfo
			if bIdx < end && toks[bIdx].Text == "{" {
				closeS = lexer.FindMatching(toks, bIdx)
				fields = parseRustStructFields(toks, bIdx+1, closeS)
			}
			isNearState := hasAttrContaining(pendingAttrs, "contract_state") || hasAttrContaining(pendingAttrs, "near_bindgen")
			isAnchorAccount := hasAttrContaining(pendingAttrs, "account")
			isAnchorAccounts := hasAttrContaining(pendingAttrs, "Accounts")
			isAnchorEvent := hasAttrContaining(pendingAttrs, "event")
			symKind := "struct"
			if isAnchorEvent {
				symKind = "event"
			}
			fqn := makeFQN(ctx.repo, containerName, sName)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        fqn,
				Name:       sName,
				Kind:       symKind,
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: containerName,
				Visibility: vis,
				Decorators: pendingAttrs,
				StartLine:  t.Line,
				EndLine:    toks[minInt(closeS, end-1)].Line,
				Meta: map[string]any{
					"near_state":      isNearState,
					"anchor_account":  isAnchorAccount,
					"anchor_accounts": isAnchorAccounts,
					"anchor_event":    isAnchorEvent,
				},
			})
			if isAnchorEvent && ctx.vm == "solana" {
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   "anchor_idl_ts",
					Role:       "producer",
					SymbolFQN:  fqn,
					SymbolName: sName,
					SharedKey:  toSnakeCase(sName),
					Line:       t.Line,
				})
			}

			if isNearState || isAnchorAccount || isAnchorAccounts || strings.Contains(sName, "State") || strings.Contains(sName, "Config") || strings.Contains(sName, "Contract") {
				ns := "rust_struct"
				if isNearState {
					ns = "near_contract_state"
				} else if isAnchorAccount {
					ns = "anchor_account_disc8"
				} else if isAnchorAccounts {
					ns = "anchor_accounts_ctx"
				}
				for idx, f := range fields {
					fieldNS := ns
					if f.Attr != "" {
						fieldNS += "|" + f.Attr
					}
					ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
						ContractName:       sName,
						Language:           ctx.lang,
						VMFamily:           ctx.vm,
						VarName:            f.Name,
						VarType:            f.Type,
						SlotIndex:          idx,
						ByteSize:           estimateBorshSize(f.Type),
						IsMappingOrDynamic: strings.Contains(f.Type, "Map") || strings.Contains(f.Type, "Vec") || strings.Contains(f.Type, "String") || strings.Contains(f.Type, "Lookup"),
						StorageNamespace:   fieldNS,
						Line:               f.Line,
					})
				}
			}

			// Anchor Accounts context guards (Signer<'info>, #[account(mut, seeds=..., has_one=...)])
			if isAnchorAccounts {
				for _, f := range fields {
					if strings.Contains(f.Type, "Signer") || strings.Contains(f.Attr, "signer") || strings.Contains(f.Attr, "has_one") || strings.Contains(f.Attr, "constraint") || strings.Contains(f.Attr, "seeds") {
						ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
							FunctionFQN:     fqn,
							GuardKind:       "anchor_constraint",
							GuardName:       f.Name,
							ConditionExpr:   f.Type + " " + f.Attr,
							RoleOrAuthority: f.Name,
							Line:            f.Line,
						})
					}
				}
			}

			pendingAttrs = nil
			i = closeS + 1
			continue
		}

		// enum Name { ... } (StorageKey / Role / Event)
		if kw == "enum" && itemIdx+1 < end && toks[itemIdx+1].Kind == lexer.TokIdent {
			eName := toks[itemIdx+1].Text
			bIdx := itemIdx + 2
			for bIdx < end && toks[bIdx].Text != "{" {
				bIdx++
			}
			if bIdx < end {
				closeE := lexer.FindMatching(toks, bIdx)
				ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
					FQN:        makeFQN(ctx.repo, containerName, eName),
					Name:       eName,
					Kind:       "enum",
					Language:   ctx.lang,
					VMFamily:   ctx.vm,
					Repo:       ctx.repo,
					ParentName: containerName,
					Visibility: vis,
					Decorators: pendingAttrs,
					StartLine:  t.Line,
					EndLine:    toks[closeE].Line,
				})
				pendingAttrs = nil
				i = closeE + 1
				continue
			}
		}

		// [async] fn name(...) { ... }
		fnIdx := itemIdx
		if kw == "async" && fnIdx+1 < end {
			fnIdx++
		}
		if fnIdx < end && toks[fnIdx].Text == "fn" && fnIdx+1 < end && toks[fnIdx+1].Kind == lexer.TokIdent {
			fnName := toks[fnIdx+1].Text
			pIdx := fnIdx + 2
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

			// Convert NEAR/Anchor function attributes into Guards
			for _, attr := range pendingAttrs {
				al := strings.ToLower(attr)
				switch {
				case strings.Contains(al, "access_control"):
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:     fqn,
						GuardKind:       "access_control",
						GuardName:       "access_control",
						ConditionExpr:   attr,
						RoleOrAuthority: attr,
						Line:            t.Line,
					})
				case strings.Contains(al, "private"):
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:     fqn,
						GuardKind:       "access_control",
						GuardName:       "#[private]",
						ConditionExpr:   attr,
						RoleOrAuthority: "self_callback",
						Line:            t.Line,
					})
				case strings.Contains(al, "pause"):
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:   fqn,
						GuardKind:     "pause_check",
						GuardName:     "#[pause]",
						ConditionExpr: attr,
						Line:          t.Line,
					})
				case strings.Contains(al, "trusted_relayer"):
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:     fqn,
						GuardKind:       "access_control",
						GuardName:       "trusted_relayer",
						ConditionExpr:   attr,
						RoleOrAuthority: "trusted_relayer",
						Line:            t.Line,
					})
				}
			}

			if bIdx < end && toks[bIdx].Text == "{" {
				analyzeRustBody(ctx, containerName, fqn, toks, bIdx+1, closeFn)
			}

			isTest := hasAttrContaining(pendingAttrs, "test") || hasAttrContaining(pendingAttrs, "cfg(test)")
			isEntry := !isTest && (vis == "public" || inProgramMod || fnName == "ft_on_transfer" || fnName == "new")

			hasAuth := false
			for _, g := range ctx.fir.Guards {
				if g.FunctionFQN == fqn && (g.RoleOrAuthority != "" || isAuthGuardName(g.GuardName, g.ConditionExpr)) {
					hasAuth = true
					break
				}
			}
			// Check Anchor Context<Accounts> parameter for Signer/has_one guards
			if strings.Contains(sig, "Context <") || strings.Contains(sig, "Context<") {
				for _, g := range ctx.fir.Guards {
					if g.GuardKind == "anchor_constraint" && strings.Contains(sig, strings.Split(g.FunctionFQN, "::")[len(strings.Split(g.FunctionFQN, "::"))-1]) {
						if strings.Contains(strings.ToLower(g.ConditionExpr), "signer") || strings.Contains(strings.ToLower(g.ConditionExpr), "authority") || strings.Contains(strings.ToLower(g.ConditionExpr), "admin") {
							hasAuth = true
						}
					}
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

			// Cross-VM Seam Hints
			if isEntry {
				switch ctx.vm {
				case "solana":
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "anchor_idl_ts",
						Role:       "producer",
						SymbolFQN:  fqn,
						SymbolName: fnName,
						SharedKey:  fnName,
						Signature:  sig,
						Line:       t.Line,
					})
				case "near":
					sk := "near_ext_contract"
					if fnName == "ft_on_transfer" || fnName == "mt_on_transfer" || fnName == "nft_on_transfer" {
						sk = "near_ft_callback"
					}
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   sk,
						Role:       "producer",
						SymbolFQN:  fqn,
						SymbolName: fnName,
						SharedKey:  fnName,
						Signature:  sig,
						Line:       t.Line,
					})
				}
				if fnName == "init_transfer" || fnName == "fin_transfer" || fnName == "deploy_token" || fnName == "log_metadata" || fnName == "verify_proof" {
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "move_bcs_bridge",
						Role:       "consumer",
						SymbolFQN:  fqn,
						SymbolName: fnName,
						SharedKey:  fnName,
						Signature:  sig,
						Line:       t.Line,
					})
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "cairo_bridge",
						Role:       "consumer",
						SymbolFQN:  fqn,
						SymbolName: fnName,
						SharedKey:  fnName,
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

func parseRustTraitMethods(ctx *parseCtx, traitName string, toks []lexer.Token, start, end int, isExtContract bool) {
	i := start
	for i < end {
		if toks[i].Text == "fn" && i+1 < end && toks[i+1].Kind == lexer.TokIdent {
			fnName := toks[i+1].Text
			stmtEnd := findStmtEnd(toks, i)
			sig := lexer.JoinRange(toks, i+1, stmtEnd)
			fqn := makeFQN(ctx.repo, traitName, fnName)
			ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
				FQN:        fqn,
				Name:       fnName,
				Kind:       "function",
				Language:   ctx.lang,
				VMFamily:   ctx.vm,
				Repo:       ctx.repo,
				ParentName: traitName,
				Visibility: "public",
				Signature:  sig,
				StartLine:  toks[i].Line,
				EndLine:    toks[stmtEnd].Line,
			})
			if isExtContract {
				sk := "near_ext_contract"
				if fnName == "ft_on_transfer" || fnName == "mt_on_transfer" || fnName == "nft_on_transfer" {
					sk = "near_ft_callback"
				}
				ctx.addSeamHint(ir.SeamHintIR{
					SeamKind:   sk,
					Role:       "consumer",
					SymbolFQN:  fqn,
					SymbolName: fnName,
					SharedKey:  fnName,
					Signature:  sig,
					Line:       toks[i].Line,
				})
			}
			i = stmtEnd + 1
			continue
		}
		i++
	}
}

type rustFieldInfo struct {
	Name string
	Type string
	Attr string
	Line int
}

func parseRustStructFields(toks []lexer.Token, start, end int) []rustFieldInfo {
	var out []rustFieldInfo
	var attrs []string
	i := start
	for i < end {
		if toks[i].Text == "#" && i+1 < end && toks[i+1].Text == "[" {
			closeB := lexer.FindMatching(toks, i+1)
			attrs = append(attrs, lexer.JoinRange(toks, i, closeB+1))
			i = closeB + 1
			continue
		}
		k := i
		if toks[k].Text == "pub" {
			k++
			if k < end && toks[k].Text == "(" {
				k = lexer.FindMatching(toks, k) + 1
			}
		}
		if k+2 < end && toks[k].Kind == lexer.TokIdent && toks[k+1].Text == ":" {
			fName := toks[k].Text
			c := k + 2
			depth := 0
			for c < end {
				if toks[c].Text == "<" || toks[c].Text == "(" || toks[c].Text == "[" {
					depth++
				} else if toks[c].Text == ">" || toks[c].Text == ")" || toks[c].Text == "]" {
					if depth > 0 {
						depth--
					}
				} else if toks[c].Text == "," && depth == 0 {
					break
				}
				c++
			}
			out = append(out, rustFieldInfo{
				Name: fName,
				Type: lexer.JoinRange(toks, k+2, c),
				Attr: strings.Join(attrs, " "),
				Line: toks[k].Line,
			})
			attrs = nil
			i = c + 1
			continue
		}
		attrs = nil
		i++
	}
	return out
}

func analyzeRustBody(ctx *parseCtx, containerName, fnFQN string, toks []lexer.Token, start, end int) {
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

		// require!(...) / require_keys_eq!(...) / assert!(...)
		if (t.Text == "require" || t.Text == "require_keys_eq" || t.Text == "require_eq" || t.Text == "assert" || t.Text == "assert_eq") && i+2 < end && toks[i+1].Text == "!" && toks[i+2].Text == "(" {
			cond, closeP := extractBalancedExpr(toks, i+2)
			gKind := "require"
			if strings.HasPrefix(t.Text, "assert") {
				gKind = "assert"
			}
			role := ""
			if isAuthGuardName(t.Text, cond) {
				role = cond
			}
			ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
				FunctionFQN:     fnFQN,
				GuardKind:       gKind,
				GuardName:       t.Text + "!",
				ConditionExpr:   cond,
				RoleOrAuthority: role,
				Line:            t.Line,
			})
			fnHasGuard = true
			i = closeP
			continue
		}

		// Anchor CPI: invoke / invoke_signed / CpiContext::new
		if (t.Text == "invoke" || t.Text == "invoke_signed") && i+1 < end && toks[i+1].Text == "(" {
			closeP := lexer.FindMatching(toks, i+1)
			expr := lexer.JoinRange(toks, i, closeP+1)
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          t.Text,
				DstQualifier:     "solana_program",
				EdgeKind:         "cpi",
				ResolutionStatus: "dynamic",
				Line:             t.Line,
				CallExpr:         expr,
			})
			ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
				FunctionFQN:   fnFQN,
				StateName:     "cpi_" + t.Text,
				ContainerName: containerName,
				OpKind:        "transfer_out",
				ValueSource:   detectValueSource(expr),
				ValueSink:     detectValueSink(expr),
				IsGuarded:     fnHasGuard,
				GuardSummary:  guardSummary,
				Line:          t.Line,
				Snippet:       expr,
			})
			continue
		}

		// NEAR promise chain: ext_x::ext(...).method(...) or .then(Self::ext(...).callback(...))
		if t.Text == "ext" && i >= 2 && toks[i-1].Text == "::" && i+1 < end && toks[i+1].Text == "(" {
			qual := toks[i-2].Text
			closeExt := lexer.FindMatching(toks, i+1)
			if closeExt+2 < end && toks[closeExt+1].Text == "." && toks[closeExt+2].Kind == lexer.TokIdent {
				method := toks[closeExt+2].Text
				ek := "near_promise"
				if qual != "Self" && qual != "self" {
					ek = "calls_external"
				}
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          method,
					DstQualifier:     qual,
					EdgeKind:         ek,
					ResolutionStatus: "external_unknown",
					Line:             t.Line,
					CallExpr:         qual + "::ext(...)." + method,
				})
				if qual != "Self" && qual != "self" {
					sk := "near_ext_contract"
					if method == "ft_on_transfer" || method == "mt_on_transfer" || method == "nft_on_transfer" {
						sk = "near_ft_callback"
					}
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   sk,
						Role:       "consumer",
						SymbolFQN:  fnFQN,
						SymbolName: method,
						SharedKey:  method,
						Line:       t.Line,
					})
				}
			}
		}

		// self.field.insert / remove / insert_... / self.field = ...
		if t.Text == "self" && i+2 < end && toks[i+1].Text == "." && toks[i+2].Kind == lexer.TokIdent {
			field := toks[i+2].Text
			if i+3 < end {
				next := toks[i+3].Text
				if next == "=" || next == "+=" || next == "-=" {
					op := "write"
					if next == "+=" {
						op = "increment"
					} else if next == "-=" {
						op = "decrement"
					}
					snip := lexer.JoinRange(toks, i, minInt(end, i+8))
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
				} else if next == "." && i+4 < end && toks[i+4].Kind == lexer.TokIdent {
					meth := toks[i+4].Text
					op := ""
					switch meth {
					case "insert", "push", "set":
						op = "insert"
					case "remove", "pop":
						op = "remove"
					case "get", "contains_key", "contains":
						op = "read"
					}
					if op != "" {
						snip := lexer.JoinRange(toks, i, minInt(end, i+8))
						ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
							FunctionFQN:   fnFQN,
							StateName:     field,
							ContainerName: containerName,
							OpKind:        op,
							IsGuarded:     fnHasGuard,
							GuardSummary:  guardSummary,
							Line:          t.Line,
							Snippet:       snip,
						})
					}
				}
			}
		}

		// General function/method calls: foo(...) or Mod::foo(...) or obj.foo(...)
		if t.Kind == lexer.TokIdent && i+1 < end && toks[i+1].Text == "(" && !isControlKeyword(t.Text) {
			if t.Text == "ext" && i >= 2 && toks[i-1].Text == "::" {
				continue
			}
			closeP := lexer.FindMatching(toks, i+1)
			qual := ""
			ek := "calls"
			if i >= 2 && toks[i-1].Text == "::" {
				qual = toks[i-2].Text
				if qual != "Self" && qual != "self" {
					ek = "calls_external"
				}
			} else if i >= 2 && toks[i-1].Text == "." {
				qual = toks[i-2].Text
			}
			callExpr := lexer.JoinRange(toks, i, closeP+1)
			ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
				SrcFQN:           fnFQN,
				DstName:          t.Text,
				DstQualifier:     qual,
				EdgeKind:         ek,
				ResolutionStatus: "external_unknown",
				Line:             t.Line,
				CallExpr:         callExpr,
			})
			if vop := classifyValueOp(t.Text, qual); vop != "" {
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
	}
}

func hasAttrContaining(attrs []string, substr string) bool {
	low := strings.ToLower(substr)
	for _, a := range attrs {
		if strings.Contains(strings.ToLower(a), low) {
			return true
		}
	}
	return false
}

func stripRustGenerics(s string) string {
	if idx := strings.Index(s, "<"); idx >= 0 {
		s = s[:idx]
	}
	return strings.TrimSpace(s)
}

func estimateBorshSize(t string) int {
	l := strings.ToLower(strings.TrimSpace(t))
	switch l {
	case "bool", "u8", "i8":
		return 1
	case "u16", "i16":
		return 2
	case "u32", "i32":
		return 4
	case "u64", "i64":
		return 8
	case "u128", "i128":
		return 16
	case "pubkey", "accountid", "[u8; 32]", "[u8 ; 32]":
		return 32
	case "[u8; 20]", "[u8 ; 20]":
		return 20
	default:
		return 32
	}
}
