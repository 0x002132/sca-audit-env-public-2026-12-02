package analyze

import (
	"encoding/json"
	"fmt"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"

	"ase/ir"
	"ase/store"
)

// SolC3Linearize computes Solidity C3 linearization.
// In Solidity `contract C is A, B`, bases are ordered most-base-like (A) to most-derived (B).
// Solidity reverses the base list `[B, A]` before C3 merge, returning most-derived -> most-base.
// Storage layout allocation uses reverse(SolC3Linearize(C)) = base-to-derived order.
func SolC3Linearize(name string, directBases map[string][]string, memo map[string][]string, visiting map[string]bool) []string {
	if cached, ok := memo[name]; ok {
		return cached
	}
	if visiting[name] {
		return []string{name}
	}
	visiting[name] = true
	defer delete(visiting, name)

	bases := directBases[name]
	if len(bases) == 0 {
		res := []string{name}
		memo[name] = res
		return res
	}

	// Reverse bases for Solidity C3 priority (most-derived base first)
	revBases := make([]string, len(bases))
	for i := range bases {
		revBases[i] = bases[len(bases)-1-i]
	}

	seqs := make([][]string, 0, len(revBases)+1)
	for _, b := range revBases {
		sub := SolC3Linearize(b, directBases, memo, visiting)
		cp := make([]string, len(sub))
		copy(cp, sub)
		seqs = append(seqs, cp)
	}
	seqs = append(seqs, revBases)

	merged := c3Merge(seqs)
	res := append([]string{name}, merged...)
	memo[name] = res
	return res
}

// SolStorageOrder returns the base-to-derived storage allocation order for Solidity contract `name`.
func SolStorageOrder(name string, directBases map[string][]string) []string {
	mro := SolC3Linearize(name, directBases, make(map[string][]string), make(map[string]bool))
	out := make([]string, len(mro))
	for i := range mro {
		out[i] = mro[len(mro)-1-i]
	}
	return out
}

func c3Merge(seqs [][]string) []string {
	var out []string
	for {
		// Remove empty sequences
		nonEmpty := make([][]string, 0, len(seqs))
		for _, s := range seqs {
			if len(s) > 0 {
				nonEmpty = append(nonEmpty, s)
			}
		}
		seqs = nonEmpty
		if len(seqs) == 0 {
			break
		}
		var cand string
		for _, s := range seqs {
			h := s[0]
			inTail := false
			for _, other := range seqs {
				for k := 1; k < len(other); k++ {
					if other[k] == h {
						inTail = true
						break
					}
				}
				if inTail {
					break
				}
			}
			if !inTail {
				cand = h
				break
			}
		}
		if cand == "" {
			// Fallback deterministic head pick on cycle/inconsistent hierarchy
			cand = seqs[0][0]
		}
		out = append(out, cand)
		for i := range seqs {
			if len(seqs[i]) > 0 && seqs[i][0] == cand {
				seqs[i] = seqs[i][1:]
			}
		}
	}
	return out
}

var reFixedArray = regexp.MustCompile(`^(.+?)\[(\d+)\]$`)

// evmPrimitiveTypeSize resolves built-in EVM primitive/dynamic/array types.
// Returns (byteSize, isMappingOrDynamic, isStructOrArray, matched).
func evmPrimitiveTypeSize(varType string) (int, bool, bool, bool) {
	t := strings.TrimSpace(varType)
	low := strings.ToLower(t)
	if strings.HasPrefix(low, "mapping") || strings.HasSuffix(t, "[]") || low == "string" || low == "bytes" || strings.HasPrefix(low, "hashmap[") || strings.HasPrefix(low, "dynarray[") {
		return 32, true, true, true
	}
	if m := reFixedArray.FindStringSubmatch(t); len(m) == 3 {
		return 32, false, true, true
	}
	if low == "bool" || low == "uint8" || low == "int8" || low == "bytes1" {
		return 1, false, false, true
	}
	if low == "address" || low == "address payable" || low == "uint160" || low == "int160" || low == "bytes20" || strings.HasPrefix(low, "contract ") {
		return 20, false, false, true
	}
	if low == "uint" || low == "int" || low == "uint256" || low == "int256" || low == "bytes32" {
		return 32, false, false, true
	}
	if strings.HasPrefix(low, "uint") {
		if bits, err := strconv.Atoi(strings.TrimPrefix(low, "uint")); err == nil && bits >= 8 && bits <= 256 && bits%8 == 0 {
			return bits / 8, false, false, true
		}
	}
	if strings.HasPrefix(low, "int") {
		if bits, err := strconv.Atoi(strings.TrimPrefix(low, "int")); err == nil && bits >= 8 && bits <= 256 && bits%8 == 0 {
			return bits / 8, false, false, true
		}
	}
	if strings.HasPrefix(low, "bytes") {
		if n, err := strconv.Atoi(strings.TrimPrefix(low, "bytes")); err == nil && n >= 1 && n <= 32 {
			return n, false, false, true
		}
	}
	return 32, false, false, false
}

func isInterfaceNaming(t string) bool {
	if dot := strings.LastIndex(t, "."); dot >= 0 {
		t = strings.TrimSpace(t[dot+1:])
	}
	return len(t) > 1 && t[0] == 'I' && t[1] >= 'A' && t[1] <= 'Z'
}

// EVMTypeSize returns (byteSize, isMappingOrDynamic, isStructOrArray).
func EVMTypeSize(varType string, enums map[string]bool) (int, bool, bool) {
	t := strings.TrimSpace(varType)
	if sz, dyn, arr, ok := evmPrimitiveTypeSize(t); ok {
		return sz, dyn, arr
	}
	if enums != nil && enums[t] {
		return 1, false, false
	}
	// Interfaces (e.g. IERC20) are stored as 20-byte addresses in Solidity!
	if isInterfaceNaming(t) {
		return 20, false, false
	}
	return 32, false, false
}

type evmTypeResolver interface {
	varsForNode(nodeKey string) []ir.StorageFieldIR
	nodeDisplayName(nodeKey string) string
	lookupStruct(ownerKey, rawType string, orderKeys []string) (string, string, []ir.StructMemberIR, bool)
	resolveScalar(ownerKey, rawType string, orderKeys []string) (int, bool, bool)
}

type legacyTypeResolver struct {
	varsByContract map[string][]ir.StorageFieldIR
	structs        map[string][]ir.StructMemberIR
	enums          map[string]bool
	interfaces     map[string]bool
}

func (r *legacyTypeResolver) varsForNode(nodeKey string) []ir.StorageFieldIR {
	return r.varsByContract[nodeKey]
}

func (r *legacyTypeResolver) nodeDisplayName(nodeKey string) string {
	return nodeKey
}

func (r *legacyTypeResolver) lookupStruct(ownerKey, rawType string, orderKeys []string) (string, string, []ir.StructMemberIR, bool) {
	return lookupStruct(ownerKey, rawType, orderKeys, r.structs)
}

func (r *legacyTypeResolver) resolveScalar(_ string, rawType string, _ []string) (int, bool, bool) {
	tClean := strings.TrimSpace(rawType)
	size, isDyn, isArr := EVMTypeSize(tClean, r.enums)
	if r.interfaces != nil && r.interfaces[tClean] {
		size = 20
	}
	return size, isDyn, isArr
}

// ComputeEVMContractLayout computes exact 32-byte slot & byte-offset packing for an EVM contract
// across its base-to-derived C3 inheritance chain, including nested structs and fixed arrays.
func ComputeEVMContractLayout(
	contractName string,
	contractSymID int64,
	c3StorageOrder []string,
	varsByContract map[string][]ir.StorageFieldIR,
	structs map[string][]ir.StructMemberIR,
	enums map[string]bool,
	interfaces map[string]bool,
) []ir.StorageFieldIR {
	res := &legacyTypeResolver{
		varsByContract: varsByContract,
		structs:        structs,
		enums:          enums,
		interfaces:     interfaces,
	}
	return computeEVMContractLayoutWithResolver(contractName, contractName, contractSymID, c3StorageOrder, c3StorageOrder, res)
}

func computeEVMContractLayoutWithResolver(
	contractName string,
	selfKey string,
	contractSymID int64,
	orderKeys []string,
	c3Names []string,
	res evmTypeResolver,
) []ir.StorageFieldIR {
	var out []ir.StorageFieldIR
	curSlot := 0
	curOffset := 0

	// Detect upgradeable contract without __gap warning
	hasGap := false
	isUpgradeable := false
	for _, baseKey := range orderKeys {
		bl := strings.ToLower(res.nodeDisplayName(baseKey))
		if strings.Contains(bl, "upgradeable") || strings.Contains(bl, "initializable") {
			isUpgradeable = true
		}
		for _, v := range res.varsForNode(baseKey) {
			if strings.Contains(v.VarName, "__gap") {
				hasGap = true
			}
		}
	}

	prevIdxInSlot := -1
	for _, clsKey := range orderKeys {
		clsName := res.nodeDisplayName(clsKey)
		for _, v := range res.varsForNode(clsKey) {
			if v.IsConstantOrImmut {
				continue
			}
			// ERC-7201 namespaced storage lives outside sequential slot 0
			if strings.HasPrefix(v.StorageNamespace, "erc7201:") {
				entry := v
				entry.ContractSymbolID = contractSymID
				entry.ContractName = contractName
				entry.InheritanceC3 = c3Names
				entry.SlotIndex = -1
				entry.ByteOffset = 0
				entry.ByteSize = 32
				out = append(out, entry)
				continue
			}

			// Nested struct layout (scoped by declaring contract/C3 hierarchy, recursive for struct-in-struct)
			tClean := strings.TrimSpace(v.VarType)
			if sOwner, sName, members, isStruct := res.lookupStruct(clsKey, tClean, orderKeys); isStruct && len(members) > 0 {
				if curOffset > 0 {
					curSlot++
					curOffset = 0
				}
				visiting := map[string]bool{sOwner + "::" + sName: true}
				nestedEntries, nextSlot := layoutStructMembersWithResolver(
					v.VarName, sOwner, sName, members, curSlot,
					contractName, contractSymID, orderKeys, c3Names,
					v.Language, v.VMFamily, v.FileID,
					res, visiting,
				)
				curSlot = nextSlot
				curOffset = 0
				prevIdxInSlot = -1
				out = append(out, nestedEntries...)
				continue
			}

			// Fixed array T[N]
			if m := reFixedArray.FindStringSubmatch(tClean); len(m) == 3 {
				elemType := strings.TrimSpace(m[1])
				count, _ := strconv.Atoi(m[2])
				if curOffset > 0 {
					curSlot++
					curOffset = 0
					prevIdxInSlot = -1
				}
				slotsUsed := fixedArraySlotCountWithResolver(clsKey, elemType, count, orderKeys, res)
				elemSize, _, _ := res.resolveScalar(clsKey, elemType, orderKeys)
				_, _, _, isStructElem := res.lookupStruct(clsKey, elemType, orderKeys)
				entry := v
				entry.ContractSymbolID = contractSymID
				entry.ContractName = contractName
				entry.InheritanceC3 = c3Names
				entry.SlotIndex = curSlot
				entry.ByteOffset = 0
				entry.ByteSize = slotsUsed * 32
				entry.IsPacked = !isStructElem && elemSize <= 16 && count > 1
				out = append(out, entry)
				curSlot += slotsUsed
				curOffset = 0
				prevIdxInSlot = -1
				continue
			}

			// Scalar or dynamic mapping/array
			size, isDyn, _ := res.resolveScalar(clsKey, tClean, orderKeys)
			if isDyn || curOffset+size > 32 {
				if curOffset > 0 {
					curSlot++
					curOffset = 0
					prevIdxInSlot = -1
				}
			}

			isPacked := false
			if !isDyn && curOffset > 0 && curOffset+size <= 32 {
				isPacked = true
				if prevIdxInSlot >= 0 {
					out[prevIdxInSlot].IsPacked = true
				}
			}

			warn := v.CollisionWarning
			if isUpgradeable && !hasGap && clsKey != selfKey && len(orderKeys) > 1 && warn == "" {
				if strings.Contains(strings.ToLower(clsName), "upgradeable") {
					warn = "non_gap_upgradeable_shadow:" + clsName
				}
			}

			entry := v
			entry.ContractSymbolID = contractSymID
			entry.ContractName = contractName
			entry.InheritanceC3 = c3Names
			entry.SlotIndex = curSlot
			entry.ByteOffset = curOffset
			entry.ByteSize = size
			entry.IsPacked = isPacked
			entry.IsMappingOrDynamic = isDyn
			entry.CollisionWarning = warn

			out = append(out, entry)

			if isDyn {
				curSlot++
				curOffset = 0
				prevIdxInSlot = -1
			} else {
				prevIdxInSlot = len(out) - 1
				curOffset += size
				if curOffset >= 32 {
					curSlot++
					curOffset = 0
					prevIdxInSlot = -1
				}
			}
		}
	}
	return out
}

func fixedArraySlotCountWithResolver(
	ownerKey, elemType string,
	count int,
	orderKeys []string,
	res evmTypeResolver,
) int {
	if count <= 0 {
		return 1
	}
	if sOwner, sName, members, ok := res.lookupStruct(ownerKey, elemType, orderKeys); ok && len(members) > 0 {
		visiting := map[string]bool{sOwner + "::" + sName: true}
		_, endSlot := layoutStructMembersWithResolver(
			"", sOwner, sName, members, 0,
			"", 0, orderKeys, orderKeys,
			"", "", 0,
			res, visiting,
		)
		return maxInt(1, endSlot) * count
	}
	elemSize, _, _ := res.resolveScalar(ownerKey, elemType, orderKeys)
	elemsPerSlot := 32 / maxInt(1, elemSize)
	return (count + elemsPerSlot - 1) / elemsPerSlot
}

func layoutStructMembersWithResolver(
	prefix string,
	structOwnerKey string,
	structName string,
	members []ir.StructMemberIR,
	startSlot int,
	contractName string,
	contractSymID int64,
	orderKeys []string,
	c3Names []string,
	lang, vmFamily string,
	fileID int64,
	res evmTypeResolver,
	visiting map[string]bool,
) ([]ir.StorageFieldIR, int) {
	sSlot := startSlot
	sOff := 0
	sPrev := -1
	var nestedEntries []ir.StorageFieldIR

	for _, m := range members {
		mType := strings.TrimSpace(m.Type)
		fieldName := m.Name
		if prefix != "" {
			fieldName = prefix + "." + m.Name
		}

		// Nested struct-in-struct (recursive, cycle-safe)
		if subOwner, subName, subMembers, isSubStruct := res.lookupStruct(structOwnerKey, mType, orderKeys); isSubStruct && len(subMembers) > 0 {
			visitKey := subOwner + "::" + subName
			if !visiting[visitKey] {
				if sOff > 0 {
					sSlot++
					sOff = 0
					sPrev = -1
				}
				visiting[visitKey] = true
				subEntries, nextSlot := layoutStructMembersWithResolver(
					fieldName, subOwner, subName, subMembers, sSlot,
					contractName, contractSymID, orderKeys, c3Names,
					lang, vmFamily, fileID,
					res, visiting,
				)
				delete(visiting, visitKey)
				nestedEntries = append(nestedEntries, subEntries...)
				sSlot = nextSlot
				sOff = 0
				sPrev = -1
				continue
			}
		}

		// Fixed array inside struct
		if arrM := reFixedArray.FindStringSubmatch(mType); len(arrM) == 3 {
			elemType := strings.TrimSpace(arrM[1])
			count, _ := strconv.Atoi(arrM[2])
			if sOff > 0 {
				sSlot++
				sOff = 0
				sPrev = -1
			}
			slotsUsed := fixedArraySlotCountWithResolver(structOwnerKey, elemType, count, orderKeys, res)
			elemSize, _, _ := res.resolveScalar(structOwnerKey, elemType, orderKeys)
			_, _, _, isStructElem := res.lookupStruct(structOwnerKey, elemType, orderKeys)
			nestedEntries = append(nestedEntries, ir.StorageFieldIR{
				ContractSymbolID:   contractSymID,
				ContractName:       contractName,
				Language:           lang,
				VMFamily:           vmFamily,
				InheritanceC3:      c3Names,
				VarName:            fieldName,
				VarType:            m.Type,
				SlotIndex:          sSlot,
				ByteOffset:         0,
				ByteSize:           slotsUsed * 32,
				IsPacked:           !isStructElem && elemSize <= 16 && count > 1,
				IsMappingOrDynamic: false,
				StorageNamespace:   fmt.Sprintf("struct:%s@slot=%d", structName, startSlot),
				FileID:             fileID,
				Line:               m.Line,
			})
			sSlot += slotsUsed
			sOff = 0
			sPrev = -1
			continue
		}

		mSize, mDyn, mArr := res.resolveScalar(structOwnerKey, m.Type, orderKeys)
		if mDyn || mArr || sOff+mSize > 32 {
			if sOff > 0 {
				sSlot++
				sOff = 0
				sPrev = -1
			}
		}
		isPacked := false
		if !mDyn && !mArr && sOff > 0 && sOff+mSize <= 32 {
			isPacked = true
			if sPrev >= 0 {
				nestedEntries[sPrev].IsPacked = true
			}
		}
		nestedEntries = append(nestedEntries, ir.StorageFieldIR{
			ContractSymbolID:   contractSymID,
			ContractName:       contractName,
			Language:           lang,
			VMFamily:           vmFamily,
			InheritanceC3:      c3Names,
			VarName:            fieldName,
			VarType:            m.Type,
			SlotIndex:          sSlot,
			ByteOffset:         sOff,
			ByteSize:           mSize,
			IsPacked:           isPacked,
			IsMappingOrDynamic: mDyn,
			StorageNamespace:   fmt.Sprintf("struct:%s@slot=%d", structName, startSlot),
			FileID:             fileID,
			Line:               m.Line,
		})
		if mDyn || mArr {
			sSlot++
			sOff = 0
			sPrev = -1
		} else {
			sPrev = len(nestedEntries) - 1
			sOff += mSize
			if sOff >= 32 {
				sSlot++
				sOff = 0
				sPrev = -1
			}
		}
	}
	if sOff > 0 {
		sSlot++
	}
	return nestedEntries, sSlot
}

func lookupStruct(ownerCls, rawType string, c3Order []string, structs map[string][]ir.StructMemberIR) (string, string, []ir.StructMemberIR, bool) {
	t := strings.TrimSpace(rawType)
	if t == "" || len(structs) == 0 {
		return "", "", nil, false
	}
	if dot := strings.LastIndex(t, "."); dot >= 0 {
		qual := strings.TrimSpace(t[:dot])
		sName := strings.TrimSpace(t[dot+1:])
		if m, ok := structs[qual+"::"+sName]; ok && len(m) > 0 {
			return qual, sName, m, true
		}
		if m, ok := structs[sName]; ok && len(m) > 0 {
			return qual, sName, m, true
		}
		return "", "", nil, false
	}
	if ownerCls != "" {
		if m, ok := structs[ownerCls+"::"+t]; ok && len(m) > 0 {
			return ownerCls, t, m, true
		}
	}
	for i := len(c3Order) - 1; i >= 0; i-- {
		anc := c3Order[i]
		if m, ok := structs[anc+"::"+t]; ok && len(m) > 0 {
			return anc, t, m, true
		}
	}
	if m, ok := structs["::"+t]; ok && len(m) > 0 {
		return "", t, m, true
	}
	if m, ok := structs[t]; ok && len(m) > 0 {
		return ownerCls, t, m, true
	}
	return "", "", nil, false
}

type storFileInfo struct {
	ID           int64
	Repo         string
	RootPath     string
	RelPath      string
	AbsPath      string
	IsTestOrMock bool
}

type storSymMeta struct {
	ID         int64
	Name       string
	Kind       string
	Language   string
	Repo       string
	FileID     int64
	ParentID   int64
	ParentName string
	Bases      []string
	Fields     []ir.StructMemberIR
	Underlying string
}

type globalScopeEnv struct {
	files                 map[int64]storFileInfo
	importedFiles         map[int64]map[int64]bool
	symByID               map[int64]*storSymMeta
	containersByName      map[string][]*storSymMeta
	containersByFileName  map[int64]map[string]*storSymMeta
	varsByContractID      map[int64][]ir.StorageFieldIR
	structsByParentID     map[int64]map[string][]ir.StructMemberIR
	fileStructs           map[int64]map[string][]ir.StructMemberIR
	structsByRepo         map[string]map[string][]ir.StructMemberIR
	structRepoCount       map[string]map[string]int
	enumsByParentID       map[int64]map[string]bool
	fileEnums             map[int64]map[string]bool
	enumsByRepo           map[string]map[string]bool
	udvtsByParentID       map[int64]map[string]string
	fileUDVTs             map[int64]map[string]string
	udvtsByRepo           map[string]map[string]string
	nodeDisplayNames      map[string]string
}

type contractScopeResolver struct {
	target *storSymMeta
	env    *globalScopeEnv
}

func storNodeKey(id int64) string {
	return "id:" + strconv.FormatInt(id, 10)
}

func parseStorNodeID(key string) (int64, bool) {
	if !strings.HasPrefix(key, "id:") {
		return 0, false
	}
	id, err := strconv.ParseInt(strings.TrimPrefix(key, "id:"), 10, 64)
	return id, err == nil && id > 0
}

func isTestOrMockPath(relPath string) bool {
	slash := filepath.ToSlash(strings.ToLower(relPath))
	parts := strings.Split(slash, "/")
	for _, seg := range parts {
		if seg == "test" || seg == "tests" || seg == "mock" || seg == "mocks" || seg == "fixture" || seg == "fixtures" {
			return true
		}
	}
	base := filepath.Base(slash)
	return strings.HasSuffix(base, ".t.sol") || strings.HasPrefix(base, "mock") || strings.Contains(base, ".mock.")
}

func isContainerKind(kind string) bool {
	switch kind {
	case "contract", "abstract", "interface", "library":
		return true
	}
	return false
}

func (env *globalScopeEnv) resolveScopedContainer(from *storSymMeta, rawName string) *storSymMeta {
	if from == nil {
		return nil
	}
	name := strings.TrimSpace(rawName)
	if dot := strings.LastIndex(name, "."); dot >= 0 {
		name = strings.TrimSpace(name[dot+1:])
	}
	cands := env.containersByName[name]
	if len(cands) == 0 {
		return nil
	}

	pickBest := func(list []*storSymMeta) *storSymMeta {
		if len(list) == 0 {
			return nil
		}
		if len(list) == 1 {
			return list[0]
		}
		var nonTest []*storSymMeta
		for _, c := range list {
			if !env.files[c.FileID].IsTestOrMock {
				nonTest = append(nonTest, c)
			}
		}
		if len(nonTest) > 0 {
			list = nonTest
		}
		sort.Slice(list, func(i, j int) bool {
			// Prefer concrete contract/abstract/library over interface if tied
			ki := list[i].Kind != "interface"
			kj := list[j].Kind != "interface"
			if ki != kj {
				return ki
			}
			return list[i].ID < list[j].ID
		})
		return list[0]
	}

	// (1) Same file_id
	var sameFile []*storSymMeta
	for _, c := range cands {
		if c.FileID == from.FileID {
			sameFile = append(sameFile, c)
		}
	}
	if best := pickBest(sameFile); best != nil {
		return best
	}

	// (2) Imported files (edges edge_kind='imports' from from.FileID)
	if imps := env.importedFiles[from.FileID]; len(imps) > 0 {
		var fromImps []*storSymMeta
		for _, c := range cands {
			if imps[c.FileID] {
				fromImps = append(fromImps, c)
			}
		}
		if best := pickBest(fromImps); best != nil {
			return best
		}
	}

	// (3) Same repo (preferring non-test/non-mock paths if multiple)
	var sameRepo []*storSymMeta
	for _, c := range cands {
		if c.Repo == from.Repo {
			sameRepo = append(sameRepo, c)
		}
	}
	if best := pickBest(sameRepo); best != nil {
		return best
	}

	// (4) Unique global match
	if len(cands) == 1 {
		return cands[0]
	}
	return nil
}

func (r *contractScopeResolver) varsForNode(nodeKey string) []ir.StorageFieldIR {
	if id, ok := parseStorNodeID(nodeKey); ok {
		return r.env.varsByContractID[id]
	}
	return nil
}

func (r *contractScopeResolver) nodeDisplayName(nodeKey string) string {
	if name, ok := r.env.nodeDisplayNames[nodeKey]; ok {
		return name
	}
	return strings.TrimPrefix(nodeKey, "ext:")
}

func (r *contractScopeResolver) lookupStruct(ownerKey, rawType string, orderKeys []string) (string, string, []ir.StructMemberIR, bool) {
	t := strings.TrimSpace(rawType)
	if t == "" {
		return "", "", nil, false
	}
	ownerID, hasOwnerID := parseStorNodeID(ownerKey)
	ownerSym := r.env.symByID[ownerID]
	if ownerSym == nil {
		ownerSym = r.target
	}

	if dot := strings.LastIndex(t, "."); dot >= 0 {
		qual := strings.TrimSpace(t[:dot])
		sName := strings.TrimSpace(t[dot+1:])
		if qSym := r.env.resolveScopedContainer(ownerSym, qual); qSym != nil {
			if m := r.env.structsByParentID[qSym.ID][sName]; len(m) > 0 {
				return storNodeKey(qSym.ID), sName, m, true
			}
		}
		if ownerSym != nil {
			if m := r.env.structsByRepo[ownerSym.Repo][qual+"::"+sName]; len(m) > 0 {
				return qual, sName, m, true
			}
		}
		return "", "", nil, false
	}

	if hasOwnerID {
		if m := r.env.structsByParentID[ownerID][t]; len(m) > 0 {
			return ownerKey, t, m, true
		}
	}
	for i := len(orderKeys) - 1; i >= 0; i-- {
		if ancID, ok := parseStorNodeID(orderKeys[i]); ok {
			if m := r.env.structsByParentID[ancID][t]; len(m) > 0 {
				return orderKeys[i], t, m, true
			}
		}
	}
	if ownerSym != nil {
		if m := r.env.fileStructs[ownerSym.FileID][t]; len(m) > 0 {
			return "file:" + strconv.FormatInt(ownerSym.FileID, 10), t, m, true
		}
		for impFID := range r.env.importedFiles[ownerSym.FileID] {
			if m := r.env.fileStructs[impFID][t]; len(m) > 0 {
				return "file:" + strconv.FormatInt(impFID, 10), t, m, true
			}
		}
	}
	if r.target != nil {
		if m := r.env.fileStructs[r.target.FileID][t]; len(m) > 0 {
			return "file:" + strconv.FormatInt(r.target.FileID, 10), t, m, true
		}
		for impFID := range r.env.importedFiles[r.target.FileID] {
			if m := r.env.fileStructs[impFID][t]; len(m) > 0 {
				return "file:" + strconv.FormatInt(impFID, 10), t, m, true
			}
		}
		if r.env.structRepoCount[r.target.Repo][t] == 1 {
			if m := r.env.structsByRepo[r.target.Repo][t]; len(m) > 0 {
				return r.target.Repo, t, m, true
			}
		}
	}
	return "", "", nil, false
}

func (r *contractScopeResolver) lookupUDVT(ownerKey, rawType string, orderKeys []string) (string, bool) {
	t := strings.TrimSpace(rawType)
	if t == "" {
		return "", false
	}
	ownerID, hasOwnerID := parseStorNodeID(ownerKey)
	ownerSym := r.env.symByID[ownerID]
	if ownerSym == nil {
		ownerSym = r.target
	}

	if dot := strings.LastIndex(t, "."); dot >= 0 {
		qual := strings.TrimSpace(t[:dot])
		uName := strings.TrimSpace(t[dot+1:])
		if qSym := r.env.resolveScopedContainer(ownerSym, qual); qSym != nil {
			if u, ok := r.env.udvtsByParentID[qSym.ID][uName]; ok && u != "" {
				return u, true
			}
		}
		if ownerSym != nil {
			if u, ok := r.env.udvtsByRepo[ownerSym.Repo][qual+"::"+uName]; ok && u != "" {
				return u, true
			}
		}
		return "", false
	}

	if hasOwnerID {
		if u, ok := r.env.udvtsByParentID[ownerID][t]; ok && u != "" {
			return u, true
		}
	}
	for i := len(orderKeys) - 1; i >= 0; i-- {
		if ancID, ok := parseStorNodeID(orderKeys[i]); ok {
			if u, ok := r.env.udvtsByParentID[ancID][t]; ok && u != "" {
				return u, true
			}
		}
	}
	if ownerSym != nil {
		if u, ok := r.env.fileUDVTs[ownerSym.FileID][t]; ok && u != "" {
			return u, true
		}
		for impFID := range r.env.importedFiles[ownerSym.FileID] {
			if u, ok := r.env.fileUDVTs[impFID][t]; ok && u != "" {
				return u, true
			}
		}
	}
	if r.target != nil {
		if u, ok := r.env.fileUDVTs[r.target.FileID][t]; ok && u != "" {
			return u, true
		}
		for impFID := range r.env.importedFiles[r.target.FileID] {
			if u, ok := r.env.fileUDVTs[impFID][t]; ok && u != "" {
				return u, true
			}
		}
		if u, ok := r.env.udvtsByRepo[r.target.Repo][t]; ok && u != "" {
			return u, true
		}
	}
	return "", false
}

func (r *contractScopeResolver) lookupEnum(ownerKey, rawType string, orderKeys []string) bool {
	t := strings.TrimSpace(rawType)
	if t == "" {
		return false
	}
	ownerID, hasOwnerID := parseStorNodeID(ownerKey)
	ownerSym := r.env.symByID[ownerID]
	if ownerSym == nil {
		ownerSym = r.target
	}

	if dot := strings.LastIndex(t, "."); dot >= 0 {
		qual := strings.TrimSpace(t[:dot])
		eName := strings.TrimSpace(t[dot+1:])
		if qSym := r.env.resolveScopedContainer(ownerSym, qual); qSym != nil {
			if r.env.enumsByParentID[qSym.ID][eName] {
				return true
			}
		}
		if ownerSym != nil && r.env.enumsByRepo[ownerSym.Repo][qual+"::"+eName] {
			return true
		}
		return false
	}

	if hasOwnerID && r.env.enumsByParentID[ownerID][t] {
		return true
	}
	for i := len(orderKeys) - 1; i >= 0; i-- {
		if ancID, ok := parseStorNodeID(orderKeys[i]); ok {
			if r.env.enumsByParentID[ancID][t] {
				return true
			}
		}
	}
	if ownerSym != nil {
		if r.env.fileEnums[ownerSym.FileID][t] {
			return true
		}
		for impFID := range r.env.importedFiles[ownerSym.FileID] {
			if r.env.fileEnums[impFID][t] {
				return true
			}
		}
	}
	if r.target != nil {
		if r.env.fileEnums[r.target.FileID][t] {
			return true
		}
		for impFID := range r.env.importedFiles[r.target.FileID] {
			if r.env.fileEnums[impFID][t] {
				return true
			}
		}
		if r.env.enumsByRepo[r.target.Repo][t] {
			return true
		}
	}
	return false
}

func (r *contractScopeResolver) resolveScalar(ownerKey, rawType string, orderKeys []string) (int, bool, bool) {
	t := strings.TrimSpace(rawType)
	for depth := 0; depth < 8; depth++ {
		if underlying, ok := r.lookupUDVT(ownerKey, t, orderKeys); ok && underlying != t {
			t = strings.TrimSpace(underlying)
			continue
		}
		break
	}
	if sz, dyn, arr, ok := evmPrimitiveTypeSize(t); ok {
		return sz, dyn, arr
	}
	if r.lookupEnum(ownerKey, t, orderKeys) {
		return 1, false, false
	}
	ownerID, _ := parseStorNodeID(ownerKey)
	ownerSym := r.env.symByID[ownerID]
	if ownerSym == nil {
		ownerSym = r.target
	}
	if cSym := r.env.resolveScopedContainer(ownerSym, t); cSym != nil && isContainerKind(cSym.Kind) {
		return 20, false, false
	}
	if isInterfaceNaming(t) {
		return 20, false, false
	}
	return 32, false, false
}

func resolveImportPathToFiles(src storFileInfo, impPath string, fileByAbs map[string]int64, filesByRepo map[string][]storFileInfo, allFiles []storFileInfo) []int64 {
	impPath = strings.TrimSpace(impPath)
	if impPath == "" {
		return nil
	}
	cleanSlash := filepath.ToSlash(impPath)
	var matched []int64
	seen := make(map[int64]bool)
	addMatch := func(fid int64) {
		if fid > 0 && fid != src.ID && !seen[fid] {
			seen[fid] = true
			matched = append(matched, fid)
		}
	}

	if strings.HasPrefix(cleanSlash, ".") && src.AbsPath != "" {
		candAbs := filepath.Clean(filepath.Join(filepath.Dir(src.AbsPath), impPath))
		if fid, ok := fileByAbs[candAbs]; ok {
			addMatch(fid)
			return matched
		}
	}
	if src.RootPath != "" {
		candAbs := filepath.Clean(filepath.Join(src.RootPath, impPath))
		if fid, ok := fileByAbs[candAbs]; ok {
			addMatch(fid)
			return matched
		}
	}

	trimmed := strings.TrimPrefix(strings.TrimPrefix(cleanSlash, "./"), "/")
	for _, f := range filesByRepo[src.Repo] {
		rel := filepath.ToSlash(f.RelPath)
		if rel == trimmed || strings.HasSuffix("/"+rel, "/"+trimmed) {
			addMatch(f.ID)
		}
	}
	if len(matched) > 0 {
		return matched
	}

	// Cross-root / remapped dependency suffix fallback (only if unique globally)
	var globalCands []int64
	for _, f := range allFiles {
		absSlash := filepath.ToSlash(f.AbsPath)
		if strings.HasSuffix("/"+absSlash, "/"+trimmed) {
			globalCands = append(globalCands, f.ID)
		}
	}
	if len(globalCands) == 1 {
		addMatch(globalCands[0])
	}
	return matched
}

// AnalyzeGlobalStorage resolves EVM C3 inheritance & slot/byte packing globally across indexed files.
func AnalyzeGlobalStorage(db *store.DB) (int, error) {
	env := &globalScopeEnv{
		files:                make(map[int64]storFileInfo),
		importedFiles:        make(map[int64]map[int64]bool),
		symByID:              make(map[int64]*storSymMeta),
		containersByName:     make(map[string][]*storSymMeta),
		containersByFileName: make(map[int64]map[string]*storSymMeta),
		varsByContractID:     make(map[int64][]ir.StorageFieldIR),
		structsByParentID:    make(map[int64]map[string][]ir.StructMemberIR),
		fileStructs:          make(map[int64]map[string][]ir.StructMemberIR),
		structsByRepo:        make(map[string]map[string][]ir.StructMemberIR),
		structRepoCount:      make(map[string]map[string]int),
		enumsByParentID:      make(map[int64]map[string]bool),
		fileEnums:            make(map[int64]map[string]bool),
		enumsByRepo:          make(map[string]map[string]bool),
		udvtsByParentID:      make(map[int64]map[string]string),
		fileUDVTs:            make(map[int64]map[string]string),
		udvtsByRepo:          make(map[string]map[string]string),
		nodeDisplayNames:     make(map[string]string),
	}

	fileByAbs := make(map[string]int64)
	filesByRepo := make(map[string][]storFileInfo)
	var allFiles []storFileInfo

	flSt, err := db.Prepare(`SELECT file_id, repo, root_path, rel_path, abs_path FROM files`)
	if err != nil {
		return 0, err
	}
	for {
		ok, err := flSt.Step()
		if err != nil {
			_ = flSt.Finalize()
			return 0, err
		}
		if !ok {
			break
		}
		fi := storFileInfo{
			ID:           flSt.ColInt64(0),
			Repo:         flSt.ColText(1),
			RootPath:     flSt.ColText(2),
			RelPath:      flSt.ColText(3),
			AbsPath:      flSt.ColText(4),
			IsTestOrMock: isTestOrMockPath(flSt.ColText(3)),
		}
		env.files[fi.ID] = fi
		fileByAbs[filepath.Clean(fi.AbsPath)] = fi.ID
		filesByRepo[fi.Repo] = append(filesByRepo[fi.Repo], fi)
		allFiles = append(allFiles, fi)
	}
	_ = flSt.Finalize()

	impSt, err := db.Prepare(`SELECT file_id, dst_name FROM edges WHERE edge_kind = 'imports'`)
	if err == nil {
		for {
			ok, err := impSt.Step()
			if err != nil {
				break
			}
			if !ok {
				break
			}
			srcFID := impSt.ColInt64(0)
			impPath := impSt.ColText(1)
			srcInfo, hasSrc := env.files[srcFID]
			if !hasSrc {
				continue
			}
			targets := resolveImportPathToFiles(srcInfo, impPath, fileByAbs, filesByRepo, allFiles)
			if len(targets) > 0 {
				if env.importedFiles[srcFID] == nil {
					env.importedFiles[srcFID] = make(map[int64]bool)
				}
				for _, tid := range targets {
					env.importedFiles[srcFID][tid] = true
				}
			}
		}
		_ = impSt.Finalize()
	}

	var containers []*storSymMeta
	var structSyms []*storSymMeta
	var enumSyms []*storSymMeta
	var udvtSyms []*storSymMeta

	st, err := db.Prepare(`SELECT symbol_id, name, kind, language, bases_json, meta_json, parent_name, file_id, repo, COALESCE(parent_symbol_id, 0) FROM symbols WHERE language IN ('solidity', 'vyper')`)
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
		id := st.ColInt64(0)
		name := st.ColText(1)
		kind := st.ColText(2)
		lang := st.ColText(3)
		var bases []string
		_ = json.Unmarshal([]byte(st.ColText(4)), &bases)
		metaStr := st.ColText(5)
		parentName := st.ColText(6)
		fileID := st.ColInt64(7)
		repo := st.ColText(8)
		parentID := st.ColInt64(9)

		sm := &storSymMeta{
			ID:         id,
			Name:       name,
			Kind:       kind,
			Language:   lang,
			Repo:       repo,
			FileID:     fileID,
			ParentID:   parentID,
			ParentName: parentName,
			Bases:      bases,
		}
		env.symByID[id] = sm

		switch kind {
		case "contract", "abstract", "interface", "library":
			containers = append(containers, sm)
			env.containersByName[name] = append(env.containersByName[name], sm)
			if env.containersByFileName[fileID] == nil {
				env.containersByFileName[fileID] = make(map[string]*storSymMeta)
			}
			// Prefer concrete contract/abstract/library over interface if same name in one file
			if prev, exists := env.containersByFileName[fileID][name]; !exists || prev.Kind == "interface" {
				env.containersByFileName[fileID][name] = sm
			}
			env.nodeDisplayNames[storNodeKey(id)] = name
		case "enum":
			enumSyms = append(enumSyms, sm)
		case "struct":
			var metaMap struct {
				Fields []ir.StructMemberIR `json:"fields"`
			}
			_ = json.Unmarshal([]byte(metaStr), &metaMap)
			if len(metaMap.Fields) > 0 {
				sm.Fields = metaMap.Fields
				structSyms = append(structSyms, sm)
			}
		case "type_alias":
			var metaMap struct {
				UnderlyingType string `json:"underlying_type"`
			}
			_ = json.Unmarshal([]byte(metaStr), &metaMap)
			if metaMap.UnderlyingType != "" {
				sm.Underlying = metaMap.UnderlyingType
				udvtSyms = append(udvtSyms, sm)
			}
		}
	}
	_ = st.Finalize()

	resolveParentSymID := func(sm *storSymMeta) int64 {
		if sm.ParentID > 0 {
			return sm.ParentID
		}
		if sm.ParentName != "" {
			if c := env.containersByFileName[sm.FileID][sm.ParentName]; c != nil {
				return c.ID
			}
		}
		return 0
	}

	for _, sm := range structSyms {
		pid := resolveParentSymID(sm)
		if pid > 0 {
			if env.structsByParentID[pid] == nil {
				env.structsByParentID[pid] = make(map[string][]ir.StructMemberIR)
			}
			env.structsByParentID[pid][sm.Name] = sm.Fields
		} else {
			if env.fileStructs[sm.FileID] == nil {
				env.fileStructs[sm.FileID] = make(map[string][]ir.StructMemberIR)
			}
			env.fileStructs[sm.FileID][sm.Name] = sm.Fields
		}
		if env.structsByRepo[sm.Repo] == nil {
			env.structsByRepo[sm.Repo] = make(map[string][]ir.StructMemberIR)
			env.structRepoCount[sm.Repo] = make(map[string]int)
		}
		if sm.ParentName != "" {
			env.structsByRepo[sm.Repo][sm.ParentName+"::"+sm.Name] = sm.Fields
		}
		env.structsByRepo[sm.Repo][sm.Name] = sm.Fields
		env.structRepoCount[sm.Repo][sm.Name]++
	}

	for _, sm := range enumSyms {
		pid := resolveParentSymID(sm)
		if pid > 0 {
			if env.enumsByParentID[pid] == nil {
				env.enumsByParentID[pid] = make(map[string]bool)
			}
			env.enumsByParentID[pid][sm.Name] = true
		} else {
			if env.fileEnums[sm.FileID] == nil {
				env.fileEnums[sm.FileID] = make(map[string]bool)
			}
			env.fileEnums[sm.FileID][sm.Name] = true
		}
		if env.enumsByRepo[sm.Repo] == nil {
			env.enumsByRepo[sm.Repo] = make(map[string]bool)
		}
		if sm.ParentName != "" {
			env.enumsByRepo[sm.Repo][sm.ParentName+"::"+sm.Name] = true
		}
		env.enumsByRepo[sm.Repo][sm.Name] = true
	}

	udvtRepoCount := make(map[string]map[string]int)
	for _, sm := range udvtSyms {
		pid := resolveParentSymID(sm)
		if pid > 0 {
			if env.udvtsByParentID[pid] == nil {
				env.udvtsByParentID[pid] = make(map[string]string)
			}
			env.udvtsByParentID[pid][sm.Name] = sm.Underlying
		} else {
			if env.fileUDVTs[sm.FileID] == nil {
				env.fileUDVTs[sm.FileID] = make(map[string]string)
			}
			env.fileUDVTs[sm.FileID][sm.Name] = sm.Underlying
		}
		if env.udvtsByRepo[sm.Repo] == nil {
			env.udvtsByRepo[sm.Repo] = make(map[string]string)
			udvtRepoCount[sm.Repo] = make(map[string]int)
		}
		if sm.ParentName != "" {
			env.udvtsByRepo[sm.Repo][sm.ParentName+"::"+sm.Name] = sm.Underlying
		}
		udvtRepoCount[sm.Repo][sm.Name]++
		if udvtRepoCount[sm.Repo][sm.Name] == 1 {
			env.udvtsByRepo[sm.Repo][sm.Name] = sm.Underlying
		} else {
			delete(env.udvtsByRepo[sm.Repo], sm.Name)
		}
	}

	// Load raw EVM storage fields exclusively from raw_storage_fields (never from computed storage_slots),
	// keyed strictly by contract_symbol_id.
	fst, err := db.Prepare(`SELECT contract_symbol_id, contract_name, language, vm_family, var_name, var_type, storage_namespace, collision_warning, file_id, line FROM raw_storage_fields WHERE language IN ('solidity', 'vyper') ORDER BY raw_id ASC`)
	if err != nil {
		return 0, err
	}
	for {
		ok, err := fst.Step()
		if err != nil {
			_ = fst.Finalize()
			return 0, err
		}
		if !ok {
			break
		}
		cSymID := fst.ColInt64(0)
		cName := fst.ColText(1)
		fID := fst.ColInt64(8)
		if cSymID == 0 && cName != "" {
			if c := env.containersByFileName[fID][cName]; c != nil {
				cSymID = c.ID
			}
		}
		if cSymID == 0 {
			continue
		}
		env.varsByContractID[cSymID] = append(env.varsByContractID[cSymID], ir.StorageFieldIR{
			ContractSymbolID: cSymID,
			ContractName:     cName,
			Language:         fst.ColText(2),
			VMFamily:         fst.ColText(3),
			VarName:          fst.ColText(4),
			VarType:          fst.ColText(5),
			StorageNamespace: fst.ColText(6),
			CollisionWarning: fst.ColText(7),
			FileID:           fID,
			Line:             fst.ColInt(9),
		})
	}
	_ = fst.Finalize()

	// Build scoped inheritance graph keyed by contract_symbol_id nodeKey ("id:<id>").
	directBasesByKey := make(map[string][]string, len(containers))
	var targetContracts []*storSymMeta
	for _, c := range containers {
		ckey := storNodeKey(c.ID)
		var baseKeys []string
		for _, b := range c.Bases {
			if resolved := env.resolveScopedContainer(c, b); resolved != nil {
				baseKeys = append(baseKeys, storNodeKey(resolved.ID))
			} else {
				extKey := "ext:" + b
				env.nodeDisplayNames[extKey] = b
				baseKeys = append(baseKeys, extKey)
			}
		}
		directBasesByKey[ckey] = baseKeys
		if c.Kind == "contract" || c.Kind == "abstract" {
			targetContracts = append(targetContracts, c)
		}
	}
	sort.Slice(targetContracts, func(i, j int) bool {
		return targetContracts[i].ID < targetContracts[j].ID
	})

	if err := db.Exec(`BEGIN IMMEDIATE`); err != nil {
		return 0, err
	}
	if err := db.Exec(`DELETE FROM storage_slots WHERE language IN ('solidity', 'vyper')`); err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}
	if len(targetContracts) == 0 {
		if err := db.Exec(`COMMIT`); err != nil {
			return 0, err
		}
		return 0, nil
	}

	ins, err := db.Prepare(`INSERT INTO storage_slots(contract_symbol_id, contract_name, language, vm_family, inheritance_c3_json, var_name, var_type, slot_index, byte_offset, byte_size, is_packed, is_mapping_or_dynamic, storage_namespace, collision_warning, file_id, line) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		_ = db.Exec(`ROLLBACK`)
		return 0, err
	}
	defer ins.Finalize()

	totalSlots := 0
	for _, c := range targetContracts {
		cKey := storNodeKey(c.ID)
		orderKeys := SolStorageOrder(cKey, directBasesByKey)
		c3Names := make([]string, len(orderKeys))
		for i, k := range orderKeys {
			if name, ok := env.nodeDisplayNames[k]; ok {
				c3Names[i] = name
			} else {
				c3Names[i] = strings.TrimPrefix(k, "ext:")
			}
		}
		resolver := &contractScopeResolver{target: c, env: env}
		layout := computeEVMContractLayoutWithResolver(c.Name, cKey, c.ID, orderKeys, c3Names, resolver)
		c3JSON, _ := json.Marshal(c3Names)
		for _, slot := range layout {
			ins.BindInt64(1, slot.ContractSymbolID)
			ins.BindText(2, slot.ContractName)
			ins.BindText(3, slot.Language)
			ins.BindText(4, slot.VMFamily)
			ins.BindText(5, string(c3JSON))
			ins.BindText(6, slot.VarName)
			ins.BindText(7, slot.VarType)
			ins.BindInt(8, slot.SlotIndex)
			ins.BindInt(9, slot.ByteOffset)
			ins.BindInt(10, slot.ByteSize)
			ins.BindBool(11, slot.IsPacked)
			ins.BindBool(12, slot.IsMappingOrDynamic)
			ins.BindText(13, slot.StorageNamespace)
			ins.BindText(14, slot.CollisionWarning)
			ins.BindInt64(15, slot.FileID)
			ins.BindInt(16, slot.Line)
			if err := ins.ExecStep(); err == nil {
				totalSlots++
			}
		}
	}

	if err := db.Exec(`COMMIT`); err != nil {
		return totalSlots, err
	}
	return totalSlots, nil
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
