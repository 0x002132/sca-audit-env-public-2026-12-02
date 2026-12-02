package parsers

import (
	"bytes"
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"path"
	"regexp"
	"strconv"
	"strings"

	"ase/ir"
)

var (
	reGoSQL        = regexp.MustCompile(`(?i)\b(?:FROM|INTO|UPDATE|JOIN|DELETE\s+FROM)\s+["'\x60]?([A-Za-z_][A-Za-z0-9_]*)["'\x60]?`)
	reGoABISig     = regexp.MustCompile(`\b([A-Za-z_][A-Za-z0-9_]*)\(([^()]{1,200})\)`)
	reGoPrintfVerb = regexp.MustCompile(`^%[#+0\- .0-9]*[a-zA-Z]$`)
	reGoIdent      = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_]*$`)
)

func parseGo(meta ir.FileMeta, src []byte) *ir.FileIR {
	ctx := newParseCtx(meta, src)
	fset := token.NewFileSet()
	fileAST, err := parser.ParseFile(fset, meta.AbsPath, src, parser.ParseComments)
	if err != nil {
		ctx.fir.ParseErr = err.Error()
		return ctx.fir
	}

	pkgName := fileAST.Name.Name
	importAliases := make(map[string]bool)
	for _, imp := range fileAST.Imports {
		p := strings.Trim(imp.Path.Value, `"`)
		alias := ""
		if imp.Name != nil {
			alias = imp.Name.Name
		}
		if alias != "" && alias != "." && alias != "_" {
			importAliases[alias] = true
		} else if p != "" {
			importAliases[path.Base(p)] = true
		}
		ctx.addImport(p, alias, nil, fset.Position(imp.Pos()).Line)
	}

	for _, decl := range fileAST.Decls {
		switch d := decl.(type) {
		case *ast.GenDecl:
			for _, spec := range d.Specs {
				switch sp := spec.(type) {
				case *ast.TypeSpec:
					tName := sp.Name.Name
					startL := fset.Position(sp.Pos()).Line
					endL := fset.Position(sp.End()).Line
					fqn := makeFQN(ctx.repo, pkgName, tName)
					switch typ := sp.Type.(type) {
					case *ast.StructType:
						ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
							FQN:        fqn,
							Name:       tName,
							Kind:       "struct",
							Language:   ctx.lang,
							VMFamily:   ctx.vm,
							Repo:       ctx.repo,
							ParentName: pkgName,
							Visibility: goVis(tName),
							StartLine:  startL,
							EndLine:    endL,
						})
						if typ.Fields != nil {
							slotIdx := 0
							for _, f := range typ.Fields.List {
								fType := exprString(src, fset, f.Type)
								fLine := fset.Position(f.Pos()).Line
								if len(f.Names) == 0 {
									ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
										ContractName:     tName,
										Language:         ctx.lang,
										VMFamily:         ctx.vm,
										VarName:          fType,
										VarType:          fType,
										SlotIndex:        slotIdx,
										StorageNamespace: "go_struct_embedded",
										Line:             fLine,
									})
									slotIdx++
								} else {
									for _, fn := range f.Names {
										ctx.fir.Storage = append(ctx.fir.Storage, ir.StorageFieldIR{
											ContractName:     tName,
											Language:         ctx.lang,
											VMFamily:         ctx.vm,
											VarName:          fn.Name,
											VarType:          fType,
											SlotIndex:        slotIdx,
											StorageNamespace: "go_struct",
											Line:             fLine,
										})
										slotIdx++
									}
								}
							}
						}
					case *ast.InterfaceType:
						ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
							FQN:        fqn,
							Name:       tName,
							Kind:       "interface",
							Language:   ctx.lang,
							VMFamily:   ctx.vm,
							Repo:       ctx.repo,
							ParentName: pkgName,
							Visibility: goVis(tName),
							StartLine:  startL,
							EndLine:    endL,
						})
					}
				case *ast.ValueSpec:
					kind := "state_var"
					if d.Tok == token.CONST {
						kind = "constant"
					}
					for _, vn := range sp.Names {
						ctx.fir.Symbols = append(ctx.fir.Symbols, ir.SymbolIR{
							FQN:        makeFQN(ctx.repo, pkgName, vn.Name),
							Name:       vn.Name,
							Kind:       kind,
							Language:   ctx.lang,
							VMFamily:   ctx.vm,
							Repo:       ctx.repo,
							ParentName: pkgName,
							Visibility: goVis(vn.Name),
							StartLine:  fset.Position(vn.Pos()).Line,
							EndLine:    fset.Position(vn.End()).Line,
						})
					}
				}
			}

		case *ast.FuncDecl:
			container := pkgName
			if d.Recv != nil && len(d.Recv.List) > 0 {
				recvType := exprString(src, fset, d.Recv.List[0].Type)
				recvType = strings.TrimPrefix(recvType, "*")
				if idx := strings.Index(recvType, "["); idx >= 0 {
					recvType = recvType[:idx]
				}
				if recvType != "" {
					container = recvType
				}
			}
			fnName := d.Name.Name
			fqn := makeFQN(ctx.repo, container, fnName)
			startL := fset.Position(d.Pos()).Line
			endL := fset.Position(d.End()).Line
			sig := exprString(src, fset, d.Type)
			vis := goVis(fnName)
			isTest := strings.HasPrefix(fnName, "Test") || strings.HasPrefix(fnName, "Benchmark")
			isEntry := vis == "public" && !isTest

			if d.Body != nil {
				inspectGoBody(ctx, container, fqn, src, fset, d.Body, importAliases)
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
				ParentName:             container,
				Visibility:             vis,
				Signature:              fnName + strings.TrimPrefix(sig, "func"),
				StartLine:              startL,
				EndLine:                endL,
				IsEntrypoint:           isEntry,
				IsUnprivilegedCallable: isEntry && !hasAuth,
			})
		}
	}
	return ctx.fir
}

func inspectGoBody(ctx *parseCtx, containerName, fnFQN string, src []byte, fset *token.FileSet, body *ast.BlockStmt, importAliases map[string]bool) {
	callFunNodes := make(map[ast.Node]bool)
	lhsExprNodes := make(map[ast.Node]bool)
	parentSelNodes := make(map[ast.Node]bool)

	ast.Inspect(body, func(n ast.Node) bool {
		switch node := n.(type) {
		case *ast.CallExpr:
			callFunNodes[node.Fun] = true
		case *ast.AssignStmt:
			for _, lhs := range node.Lhs {
				lhsExprNodes[lhs] = true
				if idx, ok := lhs.(*ast.IndexExpr); ok {
					lhsExprNodes[idx.X] = true
				}
			}
		case *ast.IncDecStmt:
			lhsExprNodes[node.X] = true
			if idx, ok := node.X.(*ast.IndexExpr); ok {
				lhsExprNodes[idx.X] = true
			}
		case *ast.SelectorExpr:
			parentSelNodes[node.X] = true
		}
		return true
	})

	fnHasGuard := false
	guardSummary := ""

	ast.Inspect(body, func(n ast.Node) bool {
		if n == nil {
			return false
		}
		switch node := n.(type) {
		case *ast.CallExpr:
			line := fset.Position(node.Pos()).Line
			callText := exprString(src, fset, node)
			dstName := ""
			dstQual := ""
			switch fn := node.Fun.(type) {
			case *ast.Ident:
				dstName = fn.Name
			case *ast.SelectorExpr:
				dstName = fn.Sel.Name
				dstQual = exprString(src, fset, fn.X)
			}
			if dstName != "" {
				ctx.fir.Edges = append(ctx.fir.Edges, ir.EdgeIR{
					SrcFQN:           fnFQN,
					DstName:          dstName,
					DstQualifier:     dstQual,
					EdgeKind:         "calls",
					ResolutionStatus: "external_unknown",
					Line:             line,
					CallExpr:         callText,
				})
				if isAuthGuardName(dstName, callText) {
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:     fnFQN,
						GuardKind:       "access_control",
						GuardName:       dstName,
						ConditionExpr:   callText,
						RoleOrAuthority: dstName,
						Line:            line,
					})
					fnHasGuard = true
					if guardSummary == "" {
						guardSummary = dstName
					}
				} else if isPauseGuardName(dstName, callText) {
					ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
						FunctionFQN:   fnFQN,
						GuardKind:     "pause_check",
						GuardName:     dstName,
						ConditionExpr: callText,
						Line:          line,
					})
					fnHasGuard = true
					if guardSummary == "" {
						guardSummary = dstName
					}
				}
				// go-ethereum / abigen Pack/Transact/Call/Unpack seam consumers
				if dstQual != "" && len(node.Args) >= 1 {
					var argIdx int
					okAbigen := false
					switch dstName {
					case "Pack":
						argIdx = 0
						okAbigen = true
					case "Transact", "Unpack":
						if len(node.Args) >= 2 {
							argIdx = 1
							okAbigen = true
						} else if _, isLit := node.Args[0].(*ast.BasicLit); isLit {
							argIdx = 0
							okAbigen = true
						}
					case "Call":
						if len(node.Args) >= 3 {
							argIdx = 2
							okAbigen = true
						} else if len(node.Args) >= 2 {
							if _, isLit := node.Args[1].(*ast.BasicLit); isLit {
								argIdx = 1
								okAbigen = true
							}
						}
					}
					if okAbigen {
						if lit, isLit := node.Args[argIdx].(*ast.BasicLit); isLit && lit.Kind == token.STRING {
							method := strings.Trim(lit.Value, "\"`")
							if len(method) >= 2 && reGoIdent.MatchString(method) {
								sk := "evm_abi_ts"
								if dstName == "Unpack" && method[0] >= 'A' && method[0] <= 'Z' {
									sk = "evm_event_ts"
								}
								ctx.addSeamHint(ir.SeamHintIR{
									SeamKind:   sk,
									Role:       "consumer",
									SymbolFQN:  fnFQN,
									SymbolName: method,
									SharedKey:  method,
									Signature:  callText,
									Line:       line,
								})
							}
						}
					}
				}
			}
		case *ast.IndexExpr:
			if sel, ok := node.X.(*ast.SelectorExpr); ok && (sel.Sel.Name == "Methods" || sel.Sel.Name == "Events") {
				if lit, ok := node.Index.(*ast.BasicLit); ok && lit.Kind == token.STRING {
					name := strings.Trim(lit.Value, "\"`")
					if len(name) >= 2 && reGoIdent.MatchString(name) {
						sk := "evm_abi_ts"
						if sel.Sel.Name == "Events" {
							sk = "evm_event_ts"
						}
						ctx.addSeamHint(ir.SeamHintIR{
							SeamKind:   sk,
							Role:       "consumer",
							SymbolFQN:  fnFQN,
							SymbolName: name,
							SharedKey:  name,
							Signature:  exprString(src, fset, node),
							Line:       fset.Position(node.Pos()).Line,
						})
					}
				}
			}
		case *ast.AssignStmt:
			line := fset.Position(node.Pos()).Line
			snip := exprString(src, fset, node)
			for _, lhs := range node.Lhs {
				if sel := unwrapGoSelector(lhs); sel != nil {
					field := sel.Sel.Name
					op := "write"
					if node.Tok == token.ADD_ASSIGN {
						op = "increment"
					} else if node.Tok == token.SUB_ASSIGN {
						op = "decrement"
					}
					if strings.Contains(strings.ToLower(field), "pause") {
						op = "pause"
					}
					ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
						FunctionFQN:   fnFQN,
						StateName:     field,
						ContainerName: containerName,
						OpKind:        op,
						ValueSource:   detectValueSource(snip),
						ValueSink:     detectValueSink(snip),
						IsGuarded:     fnHasGuard,
						GuardSummary:  guardSummary,
						Line:          line,
						Snippet:       snip,
					})
				}
			}
		case *ast.IncDecStmt:
			if sel := unwrapGoSelector(node.X); sel != nil {
				field := sel.Sel.Name
				op := "increment"
				if node.Tok == token.DEC {
					op = "decrement"
				}
				snip := exprString(src, fset, node)
				ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
					FunctionFQN:   fnFQN,
					StateName:     field,
					ContainerName: containerName,
					OpKind:        op,
					ValueSource:   detectValueSource(snip),
					ValueSink:     detectValueSink(snip),
					IsGuarded:     fnHasGuard,
					GuardSummary:  guardSummary,
					Line:          fset.Position(node.Pos()).Line,
					Snippet:       snip,
				})
			}
		case *ast.SelectorExpr:
			if !callFunNodes[node] && !lhsExprNodes[node] && !parentSelNodes[node] {
				root := rootGoIdent(node.X)
				if root != "" && !importAliases[root] && node.Sel.Name != "" {
					snip := exprString(src, fset, node)
					ctx.fir.StateFlows = append(ctx.fir.StateFlows, ir.StateFlowIR{
						FunctionFQN:   fnFQN,
						StateName:     node.Sel.Name,
						ContainerName: containerName,
						OpKind:        "read",
						IsGuarded:     fnHasGuard,
						GuardSummary:  guardSummary,
						Line:          fset.Position(node.Pos()).Line,
						Snippet:       snip,
					})
				}
			}
		case *ast.BasicLit:
			if node.Kind == token.STRING {
				val := strings.Trim(node.Value, "\"`")
				line := fset.Position(node.Pos()).Line
				if m := reGoSQL.FindStringSubmatch(val); len(m) == 2 {
					tbl := strings.ToLower(m[1])
					ctx.addSeamHint(ir.SeamHintIR{
						SeamKind:   "sql_orm_backend",
						Role:       "consumer",
						SymbolFQN:  fnFQN,
						SymbolName: tbl,
						SharedKey:  tbl,
						Line:       line,
					})
				} else {
					for _, m := range reGoABISig.FindAllStringSubmatch(val, -1) {
						fnName := m[1]
						argsStr := m[2]
						if isSolidityABICallTemplate(fnName, argsStr) {
							ctx.addSeamHint(ir.SeamHintIR{
								SeamKind:   "evm_abi_ts",
								Role:       "consumer",
								SymbolFQN:  fnFQN,
								SymbolName: fnName,
								SharedKey:  fnName,
								Signature:  m[0],
								Line:       line,
							})
						}
					}
				}
			}
		case *ast.IfStmt:
			cond := exprString(src, fset, node.Cond)
			line := fset.Position(node.Pos()).Line
			if isAuthGuardName("", cond) {
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:     fnFQN,
					GuardKind:       "require",
					GuardName:       "if_auth_check",
					ConditionExpr:   cond,
					RoleOrAuthority: cond,
					Line:            line,
				})
				fnHasGuard = true
				if guardSummary == "" {
					guardSummary = "if_auth_check"
				}
			} else if node.Else == nil && goIfEndsWithReturnOrPanic(node.Body) {
				gKind := "require"
				if isPauseGuardName("", cond) {
					gKind = "pause_check"
				}
				ctx.fir.Guards = append(ctx.fir.Guards, ir.GuardIR{
					FunctionFQN:   fnFQN,
					GuardKind:     gKind,
					GuardName:     "if_early_exit",
					ConditionExpr: cond,
					Line:          line,
				})
				fnHasGuard = true
				if guardSummary == "" {
					guardSummary = "if_early_exit"
				}
			}
		}
		return true
	})
}

func unwrapGoSelector(expr ast.Expr) *ast.SelectorExpr {
	for {
		switch e := expr.(type) {
		case *ast.SelectorExpr:
			return e
		case *ast.IndexExpr:
			expr = e.X
		case *ast.ParenExpr:
			expr = e.X
		default:
			return nil
		}
	}
}

func rootGoIdent(expr ast.Expr) string {
	for {
		switch e := expr.(type) {
		case *ast.Ident:
			return e.Name
		case *ast.SelectorExpr:
			expr = e.X
		case *ast.IndexExpr:
			expr = e.X
		case *ast.ParenExpr:
			expr = e.X
		case *ast.StarExpr:
			expr = e.X
		default:
			return ""
		}
	}
}

func goIfEndsWithReturnOrPanic(body *ast.BlockStmt) bool {
	if body == nil || len(body.List) == 0 {
		return false
	}
	last := body.List[len(body.List)-1]
	switch st := last.(type) {
	case *ast.ReturnStmt:
		return true
	case *ast.ExprStmt:
		if call, ok := st.X.(*ast.CallExpr); ok {
			if id, ok := call.Fun.(*ast.Ident); ok && id.Name == "panic" {
				return true
			}
		}
	}
	return false
}

func isSolidityABICallTemplate(fnName, argsStr string) bool {
	if len(fnName) < 3 {
		return false
	}
	switch strings.ToLower(fnName) {
	case "select", "from", "into", "where", "values", "insert", "update", "delete",
		"create", "alter", "drop", "join", "count", "sum", "avg", "min", "max",
		"error", "warn", "info", "debug", "panic", "fatal", "print", "printf", "sprintf",
		"format", "fmt", "len", "cap", "make", "new", "string", "bytes", "uint256", "address":
		return false
	}
	parts := strings.Split(argsStr, ",")
	if len(parts) == 0 {
		return false
	}
	solCount := 0
	printfCount := 0
	for _, p := range parts {
		arg := strings.TrimSpace(p)
		if arg == "" {
			return false
		}
		if isSolidityABIType(arg) {
			solCount++
		} else if reGoPrintfVerb.MatchString(arg) {
			printfCount++
		} else {
			return false
		}
	}
	if solCount > 0 {
		return true
	}
	// Pure printf template (e.g. "submitBatch(%d,%s,%d)"): require camelCase or >=2 args
	if printfCount >= 2 {
		return true
	}
	hasUpper := false
	hasLower := false
	for _, r := range fnName {
		if r >= 'A' && r <= 'Z' {
			hasUpper = true
		} else if r >= 'a' && r <= 'z' {
			hasLower = true
		}
	}
	return hasUpper && hasLower
}

func isSolidityABIType(t string) bool {
	s := strings.TrimSpace(t)
	if idx := strings.Index(s, "["); idx >= 0 && strings.HasSuffix(s, "]") {
		s = s[:idx]
	}
	switch s {
	case "address", "bool", "string", "bytes", "uint", "int":
		return true
	}
	if strings.HasPrefix(s, "uint") {
		if bits, err := strconv.Atoi(strings.TrimPrefix(s, "uint")); err == nil && bits >= 8 && bits <= 256 && bits%8 == 0 {
			return true
		}
	}
	if strings.HasPrefix(s, "int") {
		if bits, err := strconv.Atoi(strings.TrimPrefix(s, "int")); err == nil && bits >= 8 && bits <= 256 && bits%8 == 0 {
			return true
		}
	}
	if strings.HasPrefix(s, "bytes") {
		if n, err := strconv.Atoi(strings.TrimPrefix(s, "bytes")); err == nil && n >= 1 && n <= 32 {
			return true
		}
	}
	return false
}

func goVis(name string) string {
	if name == "" {
		return "private"
	}
	if name[0] >= 'A' && name[0] <= 'Z' {
		return "public"
	}
	return "private"
}

func exprString(src []byte, fset *token.FileSet, node ast.Node) string {
	if node == nil {
		return ""
	}
	p := fset.Position(node.Pos())
	e := fset.Position(node.End())
	if p.Offset < 0 || e.Offset > len(src) || p.Offset >= e.Offset {
		return fmt.Sprintf("%T", node)
	}
	return string(bytes.TrimSpace(src[p.Offset:e.Offset]))
}
