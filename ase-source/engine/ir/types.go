package ir

// FileMeta captures file-level metadata for incremental indexing.
type FileMeta struct {
	FileID    int64
	Repo      string
	RootPath  string
	RelPath   string
	AbsPath   string
	Language  string
	VMFamily  string
	LOC       int
	ByteSize  int64
	SHA256    string
	MTimeNs   int64
	IndexedAt string
}

// SymbolIR represents a normalized UPSIR symbol (contract, module, struct, function, state_var, etc.).
type SymbolIR struct {
	SymbolID               int64
	FQN                    string
	Name                   string
	Kind                   string // contract|interface|library|module|program|struct|enum|trait|impl|function|modifier|event|error|state_var|constant|table|abi_entry|instruction
	Language               string
	VMFamily               string
	Repo                   string
	FileID                 int64
	ParentSymbolID         int64  // 0 if top-level
	ParentName             string // local parent container name for resolution before DB IDs are assigned
	Visibility             string // public|external|internal|private|entry|friend|view|pure|payable
	Signature              string
	Decorators             []string
	Bases                  []string
	StartLine              int
	EndLine                int
	IsEntrypoint           bool
	IsUnprivilegedCallable bool
	Meta                   map[string]any
}

// EdgeIR represents a call, inheritance, import, CPI, promise, or state edge.
type EdgeIR struct {
	EdgeID           int64
	SrcSymbolID      int64
	SrcFQN           string // resolved in-file/in-memory key
	DstSymbolID      int64
	DstName          string
	DstQualifier     string
	EdgeKind         string // calls|calls_external|calls_interface|inherits|implements|imports|emits|creates_pda|cpi|near_promise|syscall|reads_state|writes_state
	ResolutionStatus string // resolved|interface_dispatched|dynamic|external_unknown
	FileID           int64
	Line             int
	CallExpr         string
	IsInTryCatch     bool
}

// StateFlowIR captures state mutations, lifecycle transitions, and value flows.
type StateFlowIR struct {
	FlowID           int64
	FunctionSymbolID int64
	FunctionFQN      string
	StateSymbolID    int64
	StateName        string
	ContainerName    string
	OpKind           string // read|write|init|increment|decrement|insert|remove|delete|pause|unpause|upgrade|transfer_in|transfer_out|mint|burn|lock|unlock
	ValueSource      string
	ValueSink        string
	IsGuarded        bool
	GuardSummary     string
	FileID           int64
	Line             int
	Snippet          string
}

// GuardIR captures auth, RBAC, modifier, and invariant guards inside or attached to a function.
type GuardIR struct {
	GuardID          int64
	FunctionSymbolID int64
	FunctionFQN      string
	GuardKind        string // modifier|require|revert_if|assert|access_control|anchor_constraint|signer_check|reentrancy_lock|pause_check|throw_if|throw_unless
	GuardName        string
	ConditionExpr    string
	RoleOrAuthority  string
	ErrorName        string
	FileID           int64
	Line             int
}

// StorageFieldIR represents a storage slot / resource / struct field / DB column.
type StorageFieldIR struct {
	LayoutID           int64
	ContractSymbolID   int64
	ContractName       string
	Language           string
	VMFamily           string
	InheritanceC3      []string
	VarName            string
	VarType            string
	SlotIndex          int
	ByteOffset         int
	ByteSize           int
	IsPacked           bool
	IsMappingOrDynamic bool
	StorageNamespace   string
	CollisionWarning   string
	FileID             int64
	Line               int
	IsConstantOrImmut  bool
	StructFields       []StructMemberIR
}

// StructMemberIR represents nested fields inside a Solidity struct or Move/Rust/Cairo struct.
type StructMemberIR struct {
	Name string `json:"name"`
	Type string `json:"type"`
	Line int    `json:"line"`
}

// RecoveryPathIR represents an identified recovery / escape-hatch / admin lifecycle path.
type RecoveryPathIR struct {
	RecoveryID                 int64
	FunctionSymbolID           int64
	FQN                        string
	RecoveryKind               string // withdraw|emergency_withdraw|cancel|refund|rescue|pause|unpause|upgrade|migrate|set_role|close_account
	Authority                  string
	DependsOnState             []string
	WritesState                []string
	BlockedWhenPaused          bool
	IndependentOfCorruptedState bool
	FileID                     int64
	Line                       int
}

// SeamHintIR records an intra-file producer or consumer hint used by the Phase-2 cross-VM seam linker.
type SeamHintIR struct {
	SeamKind   string // evm_abi_ts|evm_event_ts|anchor_idl_ts|near_ext_contract|near_ft_callback|ton_opcode_ts|ton_getter_ts|move_bcs_bridge|cairo_bridge|bridge_domain_sep|sql_orm_backend|shell_cast_abi
	Role       string // producer|consumer
	SymbolFQN  string
	SymbolName string
	SharedKey  string
	Signature  string
	Repo       string
	Language   string
	VMFamily   string
	RelPath    string
	Line       int
	Details    map[string]any
}

// SeamIR represents a resolved cross-file / cross-repo / cross-VM seam link.
type SeamIR struct {
	SeamID           int64          `json:"seam_id"`
	SeamKind         string         `json:"seam_kind"`
	ProducerSymbolID int64          `json:"producer_symbol_id,omitempty"`
	ProducerRepo     string         `json:"producer_repo"`
	ProducerLang     string         `json:"producer_lang"`
	ProducerVM       string         `json:"producer_vm"`
	ProducerName     string         `json:"producer_name"`
	ConsumerSymbolID int64          `json:"consumer_symbol_id,omitempty"`
	ConsumerRepo     string         `json:"consumer_repo"`
	ConsumerLang     string         `json:"consumer_lang"`
	ConsumerVM       string         `json:"consumer_vm"`
	ConsumerName     string         `json:"consumer_name"`
	SharedKey        string         `json:"shared_key"`
	Confidence       float64        `json:"confidence"`
	Evidence         map[string]any `json:"evidence"`
}

// FileIR is the complete UPSIR output of parsing one source file.
type FileIR struct {
	File       FileMeta
	Symbols    []SymbolIR
	Edges      []EdgeIR
	StateFlows []StateFlowIR
	Guards     []GuardIR
	Storage    []StorageFieldIR
	SeamHints  []SeamHintIR
	Imports    []ImportBinding
	Skipped    bool
	ParseErr   string
}

// ImportBinding captures an import/using directive for cross-file call resolution.
type ImportBinding struct {
	Path      string
	Alias     string
	Names     []string
	Line      int
}
