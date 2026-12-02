package parsers

import (
	"path/filepath"
	"strings"

	"ase/ir"
)

// ClassifyFile determines language and vm_family from file path and optional content sniff.
// Returns ("", "") if the file is not an indexed source/ABI/schema language.
func ClassifyFile(absPath string, content []byte) (language, vmFamily string) {
	base := strings.ToLower(filepath.Base(absPath))
	ext := strings.ToLower(filepath.Ext(base))

	switch ext {
	case ".sol":
		return "solidity", "evm"
	case ".move":
		vm := "move_aptos"
		low := strings.ToLower(absPath)
		if strings.Contains(low, "sui") || (len(content) > 0 && (strings.Contains(string(content), "sui::") || strings.Contains(string(content), "TxContext"))) {
			vm = "move_sui"
		}
		return "move", vm
	case ".rs":
		vm := "rust_native"
		s := string(content)
		low := strings.ToLower(absPath)
		switch {
		case strings.Contains(s, "anchor_lang") || strings.Contains(s, "#[program]") || strings.Contains(low, "solana"):
			vm = "solana"
		case strings.Contains(s, "near_sdk") || strings.Contains(s, "#[near") || strings.Contains(s, "#[ext_contract") || strings.Contains(low, "near"):
			vm = "near"
		}
		return "rust", vm
	case ".cairo":
		return "cairo", "starknet"
	case ".fc", ".func":
		return "func", "ton"
	case ".ts", ".tsx", ".mts", ".cts":
		return "typescript", "offchain"
	case ".js", ".jsx", ".mjs", ".cjs":
		return "javascript", "offchain"
	case ".py":
		return "python", "offchain"
	case ".go":
		return "go", "offchain"
	case ".vy":
		return "vyper", "evm"
	case ".sql":
		return "sql", "db"
	case ".sh", ".bash":
		return "shell", "offchain"
	case ".json":
		// Parse ABI / Anchor IDL JSON artifacts for cross-VM seam linking
		if isABIOrIDLJSON(base, content) {
			return "json_abi", "offchain"
		}
		return "", ""
	default:
		return "", ""
	}
}

func isABIOrIDLJSON(base string, content []byte) bool {
	if base == "package.json" || base == "package-lock.json" || base == "tsconfig.json" || base == "foundry.toml" {
		return false
	}
	if strings.Contains(base, "abi") || strings.Contains(base, "idl") {
		return true
	}
	if len(content) == 0 || len(content) > 2*1024*1024 {
		return false
	}
	s := string(content)
	if strings.Contains(s, `"abi"`) && (strings.Contains(s, `"type":"function"`) || strings.Contains(s, `"type": "function"`)) {
		return true
	}
	if strings.Contains(s, `"instructions"`) && (strings.Contains(s, `"discriminator"`) || strings.Contains(s, `"accounts"`)) {
		return true
	}
	if strings.HasPrefix(strings.TrimSpace(s), "[") && (strings.Contains(s, `"type":"function"`) || strings.Contains(s, `"type": "function"`)) {
		return true
	}
	return false
}

// ParseFile dispatches a file to its language-specific parser and returns normalized FileIR.
func ParseFile(meta ir.FileMeta, src []byte) *ir.FileIR {
	switch meta.Language {
	case "solidity":
		return parseSolidity(meta, src)
	case "move":
		return parseMove(meta, src)
	case "rust":
		return parseRust(meta, src)
	case "cairo":
		return parseCairo(meta, src)
	case "func":
		return parseFunC(meta, src)
	case "typescript", "javascript":
		return parseTSJS(meta, src)
	case "json_abi":
		return parseJSONABI(meta, src)
	case "python":
		return parsePython(meta, src)
	case "go":
		return parseGo(meta, src)
	case "vyper":
		return parseVyper(meta, src)
	case "sql":
		return parseSQL(meta, src)
	case "shell":
		return parseShell(meta, src)
	default:
		return &ir.FileIR{File: meta, Skipped: true}
	}
}
