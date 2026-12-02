package parsers

import (
	"regexp"
	"strings"

	"ase/ir"
)

var (
	reShFunc     = regexp.MustCompile(`(?m)^(?:function\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(\))?|([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*\))\s*\{`)
	reShCastCall = regexp.MustCompile(`\bcast\s+(?:send|call)\b[^\n]*["']([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)["']`)
	reShNearCall = regexp.MustCompile(`\bnear\s+(?:call|view)\s+\S+\s+([A-Za-z_][A-Za-z0-9_]*)`)
	reShSuiCall  = regexp.MustCompile(`\bsui\s+client\s+call\b[^\n]*--function\s+([A-Za-z_][A-Za-z0-9_]*)`)
)

func parseShell(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	s := string(src)
	scriptName := defaultContainerFromPath(meta.RelPath)

	for _, m := range reShFunc.FindAllStringSubmatchIndex(s, -1) {
		fnName := ""
		if m[2] >= 0 {
			fnName = s[m[2]:m[3]]
		} else if m[4] >= 0 {
			fnName = s[m[4]:m[5]]
		}
		if fnName == "" {
			continue
		}
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
			FQN:          makeFQN(ctx.repo, scriptName, fnName),
			Name:         fnName,
			Kind:         "function",
			Language:     ctx.lang,
			VMFamily:     ctx.vm,
			Repo:         ctx.repo,
			ParentName:   scriptName,
			Visibility:   "public",
			StartLine:    lineNum,
			EndLine:      lineNum,
			IsEntrypoint: true,
		})
	}

	for _, m := range reShCastCall.FindAllStringSubmatchIndex(s, -1) {
		fnName := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		fqn := makeFQN(ctx.repo, scriptName, fnName)
		ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
			SrcFQN:           makeFQN(ctx.repo, "", scriptName),
			DstName:          fnName,
			DstQualifier:     "cast",
			EdgeKind:         "calls_external",
			ResolutionStatus: "external_unknown",
			Line:             lineNum,
			CallExpr:         s[m[0]:m[1]],
		})
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "shell_cast_abi",
			Role:       "consumer",
			SymbolFQN:  fqn,
			SymbolName: fnName,
			SharedKey:  fnName,
			Signature:  s[m[0]:m[1]],
			Line:       lineNum,
		})
	}

	for _, m := range reShNearCall.FindAllStringSubmatchIndex(s, -1) {
		meth := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "near_ext_contract",
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, scriptName, meth),
			SymbolName: meth,
			SharedKey:  meth,
			Line:       lineNum,
		})
	}

	for _, m := range reShSuiCall.FindAllStringSubmatchIndex(s, -1) {
		meth := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "move_bcs_bridge",
			Role:       "consumer",
			SymbolFQN:  makeFQN(ctx.repo, scriptName, meth),
			SymbolName: meth,
			SharedKey:  meth,
			Line:       lineNum,
		})
	}

	return ctx.fir
}
