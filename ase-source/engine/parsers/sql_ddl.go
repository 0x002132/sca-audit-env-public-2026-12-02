package parsers

import (
	"regexp"
	"strings"

	"ase/ir"
)

var (
	reSQLCreateTable = regexp.MustCompile(`(?is)CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["'\x60]?(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?\s*\((.*?)\)\s*;`)
	reSQLCreateIdx   = regexp.MustCompile(`(?is)CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?\s+ON\s+["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?`)
	reSQLCreateView  = regexp.MustCompile(`(?is)CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?`)
	reSQLAlterTable  = regexp.MustCompile(`(?is)ALTER\s+TABLE\s+["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?\s+ADD\s+(?:COLUMN\s+)?["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?\s+([^,;]+)`)
)

func parseSQL(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	s := string(src)
	schemaName := defaultContainerFromPath(meta.RelPath)

	for _, m := range reSQLCreateTable.FindAllStringSubmatchIndex(s, -1) {
		tblName := s[m[2]:m[3]]
		colsBody := s[m[4]:m[5]]
		startLine := 1 + strings.Count(s[:m[0]], "\n")
		endLine := 1 + strings.Count(s[:m[1]], "\n")
		fqn := makeFQN(ctx.repo, schemaName, tblName)
		ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
			FQN:       fqn,
			Name:      tblName,
			Kind:      "table",
			Language:  ctx.lang,
			VMFamily:  ctx.vm,
			Repo:      ctx.repo,
			StartLine: startLine,
			EndLine:   endLine,
		})
		ctx.addSeamHint(ir.SeamHintIR{
			SeamKind:   "sql_orm_backend",
			Role:       "producer",
			SymbolFQN:  fqn,
			SymbolName: tblName,
			SharedKey:  strings.ToLower(tblName),
			Line:       startLine,
		})

		colOrd := 0
		for _, rawLine := range strings.Split(colsBody, "\n") {
			clean := strings.TrimSpace(rawLine)
			if clean == "" || strings.HasPrefix(clean, "--") {
				continue
			}
			upper := strings.ToUpper(clean)
			if strings.HasPrefix(upper, "PRIMARY KEY") || strings.HasPrefix(upper, "FOREIGN KEY") || strings.HasPrefix(upper, "UNIQUE") || strings.HasPrefix(upper, "CONSTRAINT") || strings.HasPrefix(upper, "CHECK") {
				continue
			}
			clean = strings.TrimSuffix(clean, ",")
			fields := strings.Fields(clean)
			if len(fields) >= 2 {
				colName := strings.Trim(fields[0], "\"`'")
				colType := strings.Join(fields[1:], " ")
				ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
					ContractName:     tblName,
					Language:         ctx.lang,
					VMFamily:         ctx.vm,
					VarName:          colName,
					VarType:          colType,
					SlotIndex:        colOrd,
					StorageNamespace: "sql_column",
					Line:             startLine,
				})
				colOrd++
			}
		}
	}

	for _, m := range reSQLCreateIdx.FindAllStringSubmatchIndex(s, -1) {
		idxName := s[m[2]:m[3]]
		tblName := s[m[4]:m[5]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
			FQN:        makeFQN(ctx.repo, tblName, idxName),
			Name:       idxName,
			Kind:       "state_var",
			Language:   ctx.lang,
			VMFamily:   ctx.vm,
			Repo:       ctx.repo,
			ParentName: tblName,
			StartLine:  lineNum,
			EndLine:    lineNum,
		})
	}

	for _, m := range reSQLCreateView.FindAllStringSubmatchIndex(s, -1) {
		vName := s[m[2]:m[3]]
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
			FQN:       makeFQN(ctx.repo, schemaName, vName),
			Name:      vName,
			Kind:      "table",
			Language:  ctx.lang,
			VMFamily:  ctx.vm,
			Repo:      ctx.repo,
			StartLine: lineNum,
			EndLine:   lineNum,
		})
	}

	for _, m := range reSQLAlterTable.FindAllStringSubmatchIndex(s, -1) {
		tblName := s[m[2]:m[3]]
		colName := strings.Trim(s[m[4]:m[5]], "\"`'")
		colType := strings.TrimSpace(s[m[6]:m[7]])
		lineNum := 1 + strings.Count(s[:m[0]], "\n")
		ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
			ContractName:     tblName,
			Language:         ctx.lang,
			VMFamily:         ctx.vm,
			VarName:          colName,
			VarType:          colType,
			StorageNamespace: "sql_alter_column",
			Line:             lineNum,
		})
	}
	return ctx.fir
}
