package parsers

import (
	"path/filepath"
	"strings"

	"ase/ir"
	"ase/lexer"
)

func makeFQN(repo, container, name string) string {
	parts := make([]string, 0, 3)
	if repo != "" {
		parts = append(parts, repo)
	}
	if container != "" {
		parts = append(parts, container)
	}
	if name != "" {
		parts = append(parts, name)
	}
	return strings.Join(parts, "::")
}

func isAuthGuardName(name, cond string) bool {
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

func isPauseGuardName(name, cond string) bool {
	l := strings.ToLower(name + " " + cond)
	return strings.Contains(l, "pause") || strings.Contains(l, "whennotpaused") || strings.Contains(l, "when_not_paused") || strings.Contains(l, "paused")
}

func isReentrancyGuardName(name string) bool {
	l := strings.ToLower(name)
	return strings.Contains(l, "nonreentrant") || strings.Contains(l, "non_reentrant") || strings.Contains(l, "reentrancy") || strings.Contains(l, "lock")
}

func classifyValueOp(callName, stateName string) string {
	l := strings.ToLower(callName + " " + stateName)
	switch {
	case strings.Contains(l, "unpause"):
		return "unpause"
	case strings.Contains(l, "pause"):
		return "pause"
	case strings.Contains(l, "upgrade") || strings.Contains(l, "replace_class"):
		return "upgrade"
	case strings.Contains(l, "mint"):
		return "mint"
	case strings.Contains(l, "burn"):
		return "burn"
	case strings.Contains(l, "unlock") || strings.Contains(l, "release"):
		return "unlock"
	case strings.Contains(l, "lock") || strings.Contains(l, "escrow"):
		return "lock"
	case strings.Contains(l, "transferfrom") || strings.Contains(l, "transfer_from") || strings.Contains(l, "deposit"):
		return "transfer_in"
	case strings.Contains(l, "safetransfer") || strings.Contains(l, "transfer") || strings.Contains(l, "send_raw_message") || strings.Contains(l, "send_tons") || strings.Contains(l, "withdraw") || strings.Contains(l, "payout"):
		return "transfer_out"
	default:
		return ""
	}
}

func detectValueSource(expr string) string {
	sources := []string{
		"msg.value", "msg_value", "attached_deposit", "env::attached_deposit",
		"amount_in", "amountIn", "params.amountIn", "params.amount", "amount",
		"value", "deposit_amount", "coin::value", "ton_amount",
	}
	l := strings.ToLower(expr)
	for _, s := range sources {
		if strings.Contains(l, strings.ToLower(s)) {
			return s
		}
	}
	return ""
}

func detectValueSink(expr string) string {
	sinks := []string{
		"recipient", "receiver", "to", "vault", "beneficiary", "payee",
		"destination", "dst", "account_id", "owner", "allocator", "relayer",
	}
	l := strings.ToLower(expr)
	for _, s := range sinks {
		if strings.Contains(l, s) {
			return s
		}
	}
	return ""
}

// extractBalancedExpr extracts comma-separated/parenthesized expression text starting at openParenIdx.
func extractBalancedExpr(toks []lexer.Token, openParenIdx int) (string, int) {
	if openParenIdx >= len(toks) || toks[openParenIdx].Text != "(" {
		return "", openParenIdx
	}
	closeIdx := lexer.FindMatching(toks, openParenIdx)
	return lexer.JoinRange(toks, openParenIdx+1, closeIdx), closeIdx
}

// isKeyword returns true for common control/builtin keywords that are not call targets.
func isControlKeyword(s string) bool {
	switch s {
	case "if", "else", "for", "while", "loop", "switch", "match", "return", "returns", "emit",
		"revert", "require", "assert", "sizeof", "typeof", "delete", "new", "try", "catch",
		"let", "var", "const", "mut", "pub", "fn", "fun", "function", "def", "async",
		"await", "import", "from", "export", "use", "mod", "struct", "enum", "trait",
		"impl", "contract", "interface", "library", "mapping", "memory", "storage", "calldata",
		"pure", "view", "payable", "external", "public", "internal", "private", "virtual", "override",
		"true", "false", "null", "nil", "none", "None", "True", "False", "self", "Self", "super", "this":
		return true
	}
	return false
}

// addSymbolAndIndex tracks parent/state symbols conveniently during file parsing.
type parseCtx struct {
	fir        *ir.FileIR
	repo       string
	lang       string
	vm         string
	src        []byte
	stateNames map[string]string // varName -> containerName
	contracts  map[string]bool
	interfaces map[string]bool
}

func newParseCtx(meta ir.FileMeta, src []byte) *parseCtx {
	return &parseCtx{
		fir:        &ir.FileIR{File: meta},
		repo:       meta.Repo,
		lang:       meta.Language,
		vm:         meta.VMFamily,
		src:        src,
		stateNames: make(map[string]string),
		contracts:  make(map[string]bool),
		interfaces: make(map[string]bool),
	}
}

func (c *parseCtx) addImport(path, alias string, names []string, line int) {
	c.fir.Imports = append(c.fir.Imports, ir.ImportBinding{
		Path:  path,
		Alias: alias,
		Names: names,
		Line:  line,
	})
}

func (c *parseCtx) addSeamHint(h ir.SeamHintIR) {
	if h.Repo == "" {
		h.Repo = c.repo
	}
	if h.Language == "" {
		h.Language = c.lang
	}
	if h.VMFamily == "" {
		h.VMFamily = c.vm
	}
	if h.RelPath == "" {
		h.RelPath = c.fir.File.RelPath
	}
	c.fir.SeamHints = append(c.fir.SeamHints, h)
}

func (c *parseCtx) enclosingFuncFQN(modName string, line int, fallbackName string) string {
	bestFQN := ""
	bestSpan := 1 << 30
	for _, sym := range c.fir.Symbols {
		if sym.Kind != "function" {
			continue
		}
		if sym.StartLine <= line && line <= sym.EndLine {
			span := sym.EndLine - sym.StartLine
			if span < bestSpan {
				bestSpan = span
				bestFQN = sym.FQN
			}
		}
	}
	if bestFQN != "" {
		return bestFQN
	}
	return makeFQN(c.repo, modName, fallbackName)
}

func defaultContainerFromPath(relPath string) string {
	base := filepath.Base(relPath)
	ext := filepath.Ext(base)
	return strings.TrimSuffix(base, ext)
}
