package analyze

import (
	"encoding/json"
	"fmt"
	"strings"

	"ase/store"
)

type seamHintRow struct {
	SeamKind   string
	Role       string
	SymbolID   int64
	SymbolFQN  string
	SymbolName string
	SharedKey  string
	Signature  string
	Repo       string
	Language   string
	VMFamily   string
	RelPath    string
	Line       int
	Details    string
}

// ResolveSeams links producers and consumers across all 8 cross-file/cross-repo/cross-VM seam families:
// evm_abi_ts, evm_event_ts, anchor_idl_ts, near_ext_contract, near_ft_callback,
// ton_opcode_ts, ton_getter_ts, move_bcs_bridge, cairo_bridge, bridge_domain_sep,
// sql_orm_backend, shell_cast_abi.
func ResolveSeams(db *store.DB) (int, error) {
	producers := make(map[string][]seamHintRow) // "kind|normKey" -> []seamHintRow
	consumers := make(map[string][]seamHintRow)
	evmProdsBySnake := make(map[string][]seamHintRow)

	st, err := db.Prepare(`SELECT seam_kind, role, COALESCE(symbol_id, 0), symbol_fqn, symbol_name, shared_key, signature, repo, language, vm_family, rel_path, line, details_json FROM seam_hints`)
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
		row := seamHintRow{
			SeamKind:   st.ColText(0),
			Role:       st.ColText(1),
			SymbolID:   st.ColInt64(2),
			SymbolFQN:  st.ColText(3),
			SymbolName: st.ColText(4),
			SharedKey:  st.ColText(5),
			Signature:  st.ColText(6),
			Repo:       st.ColText(7),
			Language:   st.ColText(8),
			VMFamily:   st.ColText(9),
			RelPath:    st.ColText(10),
			Line:       st.ColInt(11),
			Details:    st.ColText(12),
		}
		bucketKey := row.SeamKind + "|" + normalizeSeamKey(row.SeamKind, row.SharedKey)
		if row.Role == "producer" {
			producers[bucketKey] = append(producers[bucketKey], row)
			if row.SeamKind == "evm_abi_ts" {
				sk := seamSnakeCase(row.SharedKey)
				evmProdsBySnake[sk] = append(evmProdsBySnake[sk], row)
			}
		} else {
			consumers[bucketKey] = append(consumers[bucketKey], row)
		}
	}
	_ = st.Finalize()

	if err := db.Exec(`BEGIN IMMEDIATE`); err != nil {
		return 0, err
	}
	if err := db.Exec(`DELETE FROM seams`); err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}

	ins, err := db.Prepare(`INSERT INTO seams(seam_kind, producer_symbol_id, producer_repo, producer_lang, producer_vm, producer_name, consumer_symbol_id, consumer_repo, consumer_lang, consumer_vm, consumer_name, shared_key, confidence, evidence_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}
	defer ins.Finalize()

	seenPairs := make(map[string]bool)
	seenSymPairs := make(map[string]bool)
	bucketRepoCounts := make(map[string]int)
	count := 0
	for bKey, prods := range producers {
		consList := consumers[bKey]
		if len(consList) == 0 {
			continue
		}
		cartesianSize := len(prods) * len(consList)
		for _, p := range prods {
			prodContract := extractProducerContract(p)
			prodMod := extractHintDetail(p, "module")
			for _, c := range consList {
				if p.RelPath == c.RelPath && p.Repo == c.Repo && p.Line == c.Line {
					continue
				}
				consMod := extractHintDetail(c, "module")
				if p.SeamKind == "move_bcs_bridge" && consMod != "" && prodMod != "" && !strings.EqualFold(prodMod, consMod) {
					continue
				}
				normKey := normalizeSeamKey(p.SeamKind, p.SharedKey)
				if !allowSeamPair(p, c, prodContract, normKey) {
					continue
				}
				if p.SymbolID > 0 && c.SymbolID > 0 {
					symKey := fmt.Sprintf("%d|%d|%s|%s", p.SymbolID, c.SymbolID, p.SeamKind, normKey)
					if seenSymPairs[symKey] {
						continue
					}
					seenSymPairs[symKey] = true
				}
				pairKey := p.SeamKind + "|" + p.SymbolFQN + "|" + c.SymbolFQN + "|" + normKey
				if seenPairs[pairKey] {
					continue
				}

				// Suppress low-confidence bare-name explosion inside huge repos when contract/table isn't matched
				if cartesianSize > 100 && isBareNameSeamKind(p.SeamKind) {
					contractMatched := prodContract != "" && consumerMentionsContract(c, prodContract)
					if !contractMatched {
						brKey := bKey + "|" + p.Repo
						if bucketRepoCounts[brKey] >= 20 {
							continue
						}
						bucketRepoCounts[brKey]++
					}
				}
				seenPairs[pairKey] = true

				conf := computeSeamConfidence(p, c)
				ev, _ := json.Marshal(map[string]any{
					"producer_location":  p.RelPath,
					"producer_line":      p.Line,
					"producer_signature": p.Signature,
					"consumer_location":  c.RelPath,
					"consumer_line":      c.Line,
					"consumer_signature": c.Signature,
				})

				ins.BindText(1, p.SeamKind)
				ins.BindNullableInt64(2, p.SymbolID)
				ins.BindText(3, p.Repo)
				ins.BindText(4, p.Language)
				ins.BindText(5, p.VMFamily)
				ins.BindText(6, p.SymbolFQN)
				ins.BindNullableInt64(7, c.SymbolID)
				ins.BindText(8, c.Repo)
				ins.BindText(9, c.Language)
				ins.BindText(10, c.VMFamily)
				ins.BindText(11, c.SymbolFQN)
				ins.BindText(12, p.SharedKey)
				ins.BindDouble(13, conf)
				ins.BindText(14, string(ev))
				if err := ins.ExecStep(); err == nil {
					count++
				}
			}
		}
	}

	// Same-repo NEAR ext_contract (snake_case) <-> EVM ABI (camelCase) cross-VM matching
	for bKey, consList := range consumers {
		if !strings.HasPrefix(bKey, "near_ext_contract|") {
			continue
		}
		normKey := strings.TrimPrefix(bKey, "near_ext_contract|")
		snakeKey := seamSnakeCase(normKey)
		evmProds := evmProdsBySnake[snakeKey]
		if len(evmProds) == 0 {
			continue
		}
		for _, p := range evmProds {
			for _, c := range consList {
				if p.Repo != c.Repo {
					continue
				}
				if p.SymbolID > 0 && c.SymbolID > 0 {
					symKey := fmt.Sprintf("%d|%d|near_ext_contract|%s", p.SymbolID, c.SymbolID, snakeKey)
					if seenSymPairs[symKey] {
						continue
					}
					seenSymPairs[symKey] = true
				}
				pairKey := "near_ext_contract|" + p.SymbolFQN + "|" + c.SymbolFQN + "|" + snakeKey
				if seenPairs[pairKey] {
					continue
				}
				seenPairs[pairKey] = true

				conf := computeSeamConfidence(p, c)
				ev, _ := json.Marshal(map[string]any{
					"producer_location":  p.RelPath,
					"producer_line":      p.Line,
					"producer_signature": p.Signature,
					"consumer_location":  c.RelPath,
					"consumer_line":      c.Line,
					"consumer_signature": c.Signature,
				})
				ins.BindText(1, "near_ext_contract")
				ins.BindNullableInt64(2, p.SymbolID)
				ins.BindText(3, p.Repo)
				ins.BindText(4, p.Language)
				ins.BindText(5, p.VMFamily)
				ins.BindText(6, p.SymbolFQN)
				ins.BindNullableInt64(7, c.SymbolID)
				ins.BindText(8, c.Repo)
				ins.BindText(9, c.Language)
				ins.BindText(10, c.VMFamily)
				ins.BindText(11, c.SymbolFQN)
				ins.BindText(12, c.SharedKey)
				ins.BindDouble(13, conf)
				ins.BindText(14, string(ev))
				if err := ins.ExecStep(); err == nil {
					count++
				}
			}
		}
	}

	if err := db.Exec(`COMMIT`); err != nil {
		return count, err
	}
	return count, nil
}

func normalizeSeamKey(kind, key string) string {
	k := strings.TrimSpace(key)
	switch kind {
	case "ton_opcode_ts", "sql_orm_backend":
		return strings.ToLower(k)
	case "anchor_idl_ts":
		return strings.ToLower(k)
	default:
		return k
	}
}

func computeSeamConfidence(p, c seamHintRow) float64 {
	conf := 0.75
	if p.SeamKind == "ton_opcode_ts" || p.SeamKind == "bridge_domain_sep" {
		conf = 0.98
	} else if p.Signature != "" && c.Signature != "" {
		conf = 0.90
	} else if p.Repo == c.Repo {
		conf = 0.85
	}
	return conf
}

func isBareNameSeamKind(kind string) bool {
	switch kind {
	case "evm_abi_ts", "evm_event_ts", "shell_cast_abi", "sql_orm_backend", "anchor_idl_ts", "ton_getter_ts":
		return true
	default:
		return false
	}
}

func extractProducerContract(p seamHintRow) string {
	if p.Details != "" && p.Details != "{}" {
		var d map[string]any
		if err := json.Unmarshal([]byte(p.Details), &d); err == nil {
			if c, ok := d["contract"].(string); ok && c != "" {
				return c
			}
		}
	}
	parts := strings.Split(p.SymbolFQN, "::")
	if len(parts) >= 3 {
		return parts[len(parts)-2]
	}
	return ""
}

func consumerMentionsContract(c seamHintRow, prodContract string) bool {
	if prodContract == "" {
		return false
	}
	lc := strings.ToLower(prodContract)
	if len(lc) < 3 {
		return false
	}
	return strings.Contains(strings.ToLower(c.RelPath), lc) ||
		strings.Contains(strings.ToLower(c.SymbolFQN), lc) ||
		strings.Contains(strings.ToLower(c.Details), lc) ||
		strings.Contains(strings.ToLower(c.Signature), lc)
}

func isGenericCrossRepoKey(normKey string) bool {
	switch strings.ToLower(normKey) {
	case "withdraw", "deposit", "transfer", "transferfrom", "approve", "allowance",
		"balanceof", "totalsupply", "mint", "burn", "pause", "unpause", "owner",
		"init", "initialize", "get", "set", "upgrade", "name", "symbol", "decimals":
		return true
	default:
		return false
	}
}

func allowSeamPair(p, c seamHintRow, prodContract, normKey string) bool {
	if p.Repo == c.Repo {
		return true
	}
	// Precompile addresses, canonical Starknet L1<->L2 selectors, and TS/JS->Move targets are strictly same-repo
	if p.SeamKind == "evm_precompile" {
		return false
	}
	if p.SeamKind == "cairo_bridge" && (normKey == "starknet_l1_to_l2" || normKey == "starknet_l2_to_l1") {
		return false
	}
	if p.SeamKind == "move_bcs_bridge" && (c.Language == "typescript" || c.Language == "javascript") {
		return false
	}
	// Explicit domain separators & CRC32 opcodes are specific cross-VM identifiers
	if p.SeamKind == "bridge_domain_sep" || p.SeamKind == "ton_opcode_ts" {
		return len(normKey) >= 4 && !isGenericCrossRepoKey(normKey)
	}
	// Cross-VM bridge seams (NEAR / Rust->Move / Rust->Cairo) may legitimately cross repo boundaries,
	// unless the shared key is a bare generic token/lifecycle method without contract match.
	if p.SeamKind == "near_ext_contract" || p.SeamKind == "near_ft_callback" ||
		p.SeamKind == "move_bcs_bridge" || p.SeamKind == "cairo_bridge" {
		if !isGenericCrossRepoKey(normKey) {
			return true
		}
		return consumerMentionsContract(c, prodContract)
	}
	// ABI / Event / Cast / Anchor / TON-getter / SQL seams MUST be same-repo unless
	// the consumer explicitly references the producer contract/module name.
	return consumerMentionsContract(c, prodContract)
}

func extractHintDetail(row seamHintRow, key string) string {
	if row.Details == "" || row.Details == "{}" {
		return ""
	}
	var d map[string]any
	if err := json.Unmarshal([]byte(row.Details), &d); err == nil {
		if v, ok := d[key].(string); ok {
			return v
		}
	}
	return ""
}

func seamSnakeCase(s string) string {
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
