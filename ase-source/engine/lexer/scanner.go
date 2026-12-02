package lexer

import (
	"hash/crc32"
	"strings"
)

type TokKind uint8

const (
	TokIdent TokKind = iota + 1
	TokNumber
	TokString
	TokPunct
	TokOp
	TokNewline
	TokAttr // e.g. #[...] in Rust/Cairo or @... in Py/Vyper/TS
)

// Token is a lightweight view into the source buffer.
type Token struct {
	Kind   TokKind
	Text   string
	Line   int
	Col    int // 1-based byte column (also indentation width for line-start tokens)
	Start  int
	End    int
	Suffix string // e.g. "c" in FunC "op::set"c
}

// CommentMode configures comment syntax for a language.
type CommentMode uint8

const (
	CommentCStyle CommentMode = iota // // and /* */
	CommentFunC                      // ;; and {- -}
	CommentSQL                       // -- and /* */
	CommentHash                      // # only (Python, Vyper, Shell)
)

// ScanConfig controls language-specific lexing rules.
type ScanConfig struct {
	CommentMode    CommentMode
	EmitNewlines   bool
	TripleQuotes   bool
	Backticks      bool
	RustRawStrings bool
	FuncLiterals   bool
	SingleQuotes   bool // treat '...' as string (false for Rust lifetimes unless single-char)
}

func DefaultConfig(lang string) ScanConfig {
	switch lang {
	case "func":
		return ScanConfig{CommentMode: CommentFunC, FuncLiterals: true, SingleQuotes: false}
	case "sql":
		return ScanConfig{CommentMode: CommentSQL, SingleQuotes: true}
	case "python", "vyper":
		return ScanConfig{CommentMode: CommentHash, EmitNewlines: true, TripleQuotes: true, SingleQuotes: true}
	case "shell":
		return ScanConfig{CommentMode: CommentHash, EmitNewlines: true, Backticks: true, SingleQuotes: true}
	case "rust", "cairo":
		return ScanConfig{CommentMode: CommentCStyle, RustRawStrings: true, SingleQuotes: false}
	case "typescript", "javascript":
		return ScanConfig{CommentMode: CommentCStyle, Backticks: true, SingleQuotes: true}
	default: // solidity, move, go, etc.
		return ScanConfig{CommentMode: CommentCStyle, Backticks: true, SingleQuotes: true}
	}
}

func isIdentStart(b byte) bool {
	return (b >= 'a' && b <= 'z') || (b >= 'A' && b <= 'Z') || b == '_' || b == '$'
}

func isIdentCont(b byte) bool {
	return isIdentStart(b) || (b >= '0' && b <= '9')
}

func isDigit(b byte) bool {
	return b >= '0' && b <= '9'
}

func isHex(b byte) bool {
	return isDigit(b) || (b >= 'a' && b <= 'f') || (b >= 'A' && b <= 'F') || b == '_'
}

// Scan tokenizes src in a single O(N) pass, skipping comments while preserving exact 1-based lines.
func Scan(src []byte, cfg ScanConfig) []Token {
	n := len(src)
	tokens := make([]Token, 0, n/8+16)
	line := 1
	lineStart := 0
	i := 0

	advanceLine := func(pos int) {
		line++
		lineStart = pos + 1
	}

	for i < n {
		b := src[i]

		if b == '\n' {
			if cfg.EmitNewlines {
				tokens = append(tokens, Token{Kind: TokNewline, Text: "\n", Line: line, Col: i - lineStart + 1, Start: i, End: i + 1})
			}
			advanceLine(i)
			i++
			continue
		}
		if b == ' ' || b == '\t' || b == '\r' {
			i++
			continue
		}

		// Comments
		if cfg.CommentMode == CommentCStyle && b == '/' && i+1 < n {
			if src[i+1] == '/' {
				i += 2
				for i < n && src[i] != '\n' {
					i++
				}
				continue
			}
			if src[i+1] == '*' {
				i += 2
				for i < n {
					if src[i] == '\n' {
						advanceLine(i)
					} else if src[i] == '*' && i+1 < n && src[i+1] == '/' {
						i += 2
						break
					}
					i++
				}
				continue
			}
		} else if cfg.CommentMode == CommentFunC {
			if b == ';' && i+1 < n && src[i+1] == ';' {
				i += 2
				for i < n && src[i] != '\n' {
					i++
				}
				continue
			}
			if b == '{' && i+1 < n && src[i+1] == '-' {
				i += 2
				depth := 1
				for i < n && depth > 0 {
					if src[i] == '\n' {
						advanceLine(i)
					} else if src[i] == '{' && i+1 < n && src[i+1] == '-' {
						depth++
						i++
					} else if src[i] == '-' && i+1 < n && src[i+1] == '}' {
						depth--
						i++
					}
					i++
				}
				continue
			}
		} else if cfg.CommentMode == CommentSQL {
			if b == '-' && i+1 < n && src[i+1] == '-' {
				i += 2
				for i < n && src[i] != '\n' {
					i++
				}
				continue
			}
			if b == '/' && i+1 < n && src[i+1] == '*' {
				i += 2
				for i < n {
					if src[i] == '\n' {
						advanceLine(i)
					} else if src[i] == '*' && i+1 < n && src[i+1] == '/' {
						i += 2
						break
					}
					i++
				}
				continue
			}
		} else if cfg.CommentMode == CommentHash && b == '#' {
			// In shell, $# or ${#x} is not a comment
			isShellParam := (i > 0 && (src[i-1] == '$' || src[i-1] == '{'))
			if !isShellParam {
				i++
				for i < n && src[i] != '\n' {
					i++
				}
				continue
			}
		}

		// Rust raw string r#"..."# / r"..." / br#"..."#
		if cfg.RustRawStrings && (b == 'r' || (b == 'b' && i+1 < n && src[i+1] == 'r')) {
			j := i + 1
			if b == 'b' {
				j++
			}
			hashes := 0
			for j < n && src[j] == '#' {
				hashes++
				j++
			}
			if j < n && src[j] == '"' {
				start := i
				startLine := line
				col := i - lineStart + 1
				j++
				for j < n {
					if src[j] == '\n' {
						advanceLine(j)
					} else if src[j] == '"' {
						k := j + 1
						h := 0
						for h < hashes && k < n && src[k] == '#' {
							h++
							k++
						}
						if h == hashes {
							j = k
							break
						}
					}
					j++
				}
				tokens = append(tokens, Token{Kind: TokString, Text: string(src[start:j]), Line: startLine, Col: col, Start: start, End: j})
				i = j
				continue
			}
		}

		// Triple quoted strings (Python/Vyper)
		if cfg.TripleQuotes && (b == '"' || b == '\'') && i+2 < n && src[i+1] == b && src[i+2] == b {
			q := b
			start := i
			startLine := line
			col := i - lineStart + 1
			i += 3
			for i < n {
				if src[i] == '\\' && i+1 < n {
					if src[i+1] == '\n' {
						advanceLine(i + 1)
					}
					i += 2
					continue
				}
				if src[i] == '\n' {
					advanceLine(i)
				} else if src[i] == q && i+2 < n && src[i+1] == q && src[i+2] == q {
					i += 3
					break
				}
				i++
			}
			tokens = append(tokens, Token{Kind: TokString, Text: string(src[start:i]), Line: startLine, Col: col, Start: start, End: i})
			continue
		}

		// Quoted strings
		if b == '"' || (b == '\'' && cfg.SingleQuotes) || (b == '`' && cfg.Backticks) {
			q := b
			start := i
			startLine := line
			col := i - lineStart + 1
			i++
			for i < n {
				if src[i] == '\\' && i+1 < n {
					if src[i+1] == '\n' {
						advanceLine(i + 1)
					}
					i += 2
					continue
				}
				if src[i] == '\n' {
					advanceLine(i)
					if q != '`' {
						// Unterminated single-line string guard
						i++
						break
					}
				} else if src[i] == q {
					i++
					break
				}
				i++
			}
			suffix := ""
			if cfg.FuncLiterals && q == '"' && i < n && (src[i] == 'c' || src[i] == 's' || src[i] == 'u' || src[i] == 'H') {
				if i+1 >= n || !isIdentCont(src[i+1]) {
					suffix = string(src[i : i+1])
					i++
				}
			}
			tokens = append(tokens, Token{Kind: TokString, Text: string(src[start:i]), Line: startLine, Col: col, Start: start, End: i, Suffix: suffix})
			continue
		}

		// Rust/Cairo char literal or lifetime `'a`
		if b == '\'' && !cfg.SingleQuotes {
			start := i
			col := i - lineStart + 1
			if i+2 < n && src[i+1] != '\\' && src[i+2] == '\'' {
				i += 3
				tokens = append(tokens, Token{Kind: TokString, Text: string(src[start:i]), Line: line, Col: col, Start: start, End: i})
				continue
			}
			if i+3 < n && src[i+1] == '\\' && src[i+3] == '\'' {
				i += 4
				tokens = append(tokens, Token{Kind: TokString, Text: string(src[start:i]), Line: line, Col: col, Start: start, End: i})
				continue
			}
			// Lifetime e.g. 'info, 'a
			i++
			for i < n && isIdentCont(src[i]) {
				i++
			}
			tokens = append(tokens, Token{Kind: TokIdent, Text: string(src[start:i]), Line: line, Col: col, Start: start, End: i})
			continue
		}

		// Move/Python byte string b"..." or f"..."
		if (b == 'b' || b == 'f' || b == 'r') && i+1 < n && (src[i+1] == '"' || (cfg.SingleQuotes && src[i+1] == '\'')) {
			q := src[i+1]
			start := i
			startLine := line
			col := i - lineStart + 1
			i += 2
			for i < n {
				if src[i] == '\\' && i+1 < n {
					i += 2
					continue
				}
				if src[i] == '\n' {
					advanceLine(i)
					i++
					break
				}
				if src[i] == q {
					i++
					break
				}
				i++
			}
			tokens = append(tokens, Token{Kind: TokString, Text: string(src[start:i]), Line: startLine, Col: col, Start: start, End: i})
			continue
		}

		// Numbers
		if isDigit(b) {
			start := i
			col := i - lineStart + 1
			if b == '0' && i+1 < n && (src[i+1] == 'x' || src[i+1] == 'X') {
				i += 2
				for i < n && isHex(src[i]) {
					i++
				}
			} else {
				for i < n && (isDigit(src[i]) || src[i] == '_' || (src[i] == '.' && i+1 < n && isDigit(src[i+1]))) {
					i++
				}
			}
			tokens = append(tokens, Token{Kind: TokNumber, Text: string(src[start:i]), Line: line, Col: col, Start: start, End: i})
			continue
		}

		// Identifiers (Note: in FunC, identifiers can include `:` or `-` like `op::set`? Usually `op::x` is ident `op` `::` `x`, let's keep `::` as operator!)
		if isIdentStart(b) {
			start := i
			col := i - lineStart + 1
			i++
			for i < n && isIdentCont(src[i]) {
				i++
			}
			tokens = append(tokens, Token{Kind: TokIdent, Text: string(src[start:i]), Line: line, Col: col, Start: start, End: i})
			continue
		}

		// Multi-char operators
		col := i - lineStart + 1
		if i+2 < n {
			three := string(src[i : i+3])
			if three == "===" || three == "!==" || three == "<<=" || three == ">>=" || three == "..." {
				tokens = append(tokens, Token{Kind: TokOp, Text: three, Line: line, Col: col, Start: i, End: i + 3})
				i += 3
				continue
			}
		}
		if i+1 < n {
			two := string(src[i : i+2])
			switch two {
			case "::", "=>", "->", "==", "!=", "<=", ">=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "&&", "||", "<<", ">>", "++", "--", ":=":
				tokens = append(tokens, Token{Kind: TokOp, Text: two, Line: line, Col: col, Start: i, End: i + 2})
				i += 2
				continue
			}
		}

		// Punctuation vs single-char Op
		switch b {
		case '{', '}', '(', ')', '[', ']', ';', ',', '.', ':', '@', '#':
			tokens = append(tokens, Token{Kind: TokPunct, Text: string(src[i : i+1]), Line: line, Col: col, Start: i, End: i + 1})
		default:
			tokens = append(tokens, Token{Kind: TokOp, Text: string(src[i : i+1]), Line: line, Col: col, Start: i, End: i + 1})
		}
		i++
	}
	return tokens
}

// FindMatching finds the closing delimiter index matching openIdx (`{`/`}`, `(`/`)`, `[`/`]`).
// Returns len(toks)-1 if unmatched.
func FindMatching(toks []Token, openIdx int) int {
	if openIdx < 0 || openIdx >= len(toks) {
		return openIdx
	}
	open := toks[openIdx].Text
	var closeStr string
	switch open {
	case "{":
		closeStr = "}"
	case "(":
		closeStr = ")"
	case "[":
		closeStr = "]"
	default:
		return openIdx
	}
	depth := 1
	for i := openIdx + 1; i < len(toks); i++ {
		if toks[i].Text == open {
			depth++
		} else if toks[i].Text == closeStr {
			depth--
			if depth == 0 {
				return i
			}
		}
	}
	return len(toks) - 1
}

// JoinRange reconstructs readable compact source from tokens [start, end).
func JoinRange(toks []Token, start, end int) string {
	if start < 0 {
		start = 0
	}
	if end > len(toks) {
		end = len(toks)
	}
	if start >= end {
		return ""
	}
	var sb strings.Builder
	for i := start; i < end; i++ {
		t := toks[i].Text
		if t == "\n" {
			continue
		}
		if i > start {
			prev := toks[i-1].Text
			if prev != "." && prev != "::" && prev != "(" && prev != "[" && t != "." && t != "::" && t != "(" && t != ")" && t != "[" && t != "]" && t != "," && t != ";" {
				sb.WriteByte(' ')
			}
		}
		sb.WriteString(t)
	}
	return sb.String()
}

// Unquote strips surrounding quotes and optional FunC suffix (`"..."c`).
func Unquote(s string) string {
	if len(s) >= 2 && (s[len(s)-1] == 'c' || s[len(s)-1] == 's' || s[len(s)-1] == 'u' || s[len(s)-1] == 'H') {
		if len(s) >= 3 && s[len(s)-2] == '"' {
			s = s[:len(s)-1]
		}
	}
	if strings.HasPrefix(s, `"""`) && strings.HasSuffix(s, `"""`) && len(s) >= 6 {
		return s[3 : len(s)-3]
	}
	if strings.HasPrefix(s, `'''`) && strings.HasSuffix(s, `'''`) && len(s) >= 6 {
		return s[3 : len(s)-3]
	}
	if len(s) >= 2 && ((s[0] == '"' && s[len(s)-1] == '"') || (s[0] == '\'' && s[len(s)-1] == '\'') || (s[0] == '`' && s[len(s)-1] == '`')) {
		return s[1 : len(s)-1]
	}
	return s
}

// FuncCRC32 computes the standard IEEE CRC32 used by FunC `"..."c` opcode literals.
func FuncCRC32(lit string) uint32 {
	return crc32.ChecksumIEEE([]byte(lit))
}

// CountLOC counts newline-delimited lines in src.
func CountLOC(src []byte) int {
	if len(src) == 0 {
		return 0
	}
	lines := 1
	for _, b := range src {
		if b == '\n' {
			lines++
		}
	}
	if src[len(src)-1] == '\n' && lines > 1 {
		lines--
	}
	return lines
}
