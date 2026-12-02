package store

/*
#cgo LDFLAGS: -ldl
#include "sqlite_dl.h"
#include <stdlib.h>
*/
import "C"

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sync"
	"unsafe"

	"ase/ir"
)

var (
	initOnce sync.Once
	initErr  error
)

func ensureInit() error {
	initOnce.Do(func() {
		buf := make([]byte, 512)
		rc := C.ase_sqlite_init((*C.char)(unsafe.Pointer(&buf[0])), C.int(len(buf)))
		if rc != 0 {
			n := 0
			for n < len(buf) && buf[n] != 0 {
				n++
			}
			initErr = fmt.Errorf("sqlite dlopen init failed (%d): %s", int(rc), string(buf[:n]))
		}
	})
	return initErr
}

// DB wraps a dlopen'd sqlite3 database handle.
type DB struct {
	ptr *C.sqlite3
	mu  sync.Mutex
}

// Stmt wraps a prepared sqlite3_stmt.
type Stmt struct {
	ptr *C.sqlite3_stmt
	db  *DB
}

// Open opens (and optionally creates) a SQLite database with WAL + performance pragmas.
func Open(path string, readOnly bool) (*DB, error) {
	if err := ensureInit(); err != nil {
		return nil, err
	}
	if !readOnly {
		dir := filepath.Dir(path)
		if dir != "" && dir != "." {
			if err := os.MkdirAll(dir, 0o755); err != nil {
				return nil, fmt.Errorf("mkdir %s: %w", dir, err)
			}
		}
	}
	cPath := C.CString(path)
	defer C.free(unsafe.Pointer(cPath))

	flags := C.int(C.ASE_SQLITE_OPEN_READWRITE | C.ASE_SQLITE_OPEN_CREATE | C.ASE_SQLITE_OPEN_FULLMUTEX)
	if readOnly {
		flags = C.int(C.ASE_SQLITE_OPEN_READONLY | C.ASE_SQLITE_OPEN_FULLMUTEX)
	}
	var dbPtr *C.sqlite3
	rc := C.ase_sqlite_open_v2(cPath, &dbPtr, flags, nil)
	if rc != C.ASE_SQLITE_OK {
		msg := "open failed"
		if dbPtr != nil {
			msg = C.GoString(C.ase_sqlite_errmsg(dbPtr))
			C.ase_sqlite_close_v2(dbPtr)
		}
		return nil, fmt.Errorf("sqlite open(%s): %s (rc=%d)", path, msg, int(rc))
	}
	C.ase_sqlite_busy_timeout(dbPtr, 10000)

	db := &DB{ptr: dbPtr}
	if !readOnly {
		pragmas := `
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA temp_store = MEMORY;
PRAGMA cache_size = -65536;
PRAGMA mmap_size = 268435456;
PRAGMA foreign_keys = OFF;
`
		if err := db.Exec(pragmas); err != nil {
			_ = db.Close()
			return nil, err
		}
	} else {
		_ = db.Exec(`PRAGMA temp_store = MEMORY; PRAGMA cache_size = -32768; PRAGMA mmap_size = 268435456;`)
	}
	return db, nil
}

// Close closes the database handle.
func (d *DB) Close() error {
	d.mu.Lock()
	defer d.mu.Unlock()
	if d.ptr == nil {
		return nil
	}
	rc := C.ase_sqlite_close_v2(d.ptr)
	d.ptr = nil
	if rc != C.ASE_SQLITE_OK {
		return fmt.Errorf("sqlite close failed (rc=%d)", int(rc))
	}
	return nil
}

// Exec executes one or more SQL statements.
func (d *DB) Exec(sql string) error {
	if d == nil || d.ptr == nil {
		return errors.New("db is closed")
	}
	cSQL := C.CString(sql)
	defer C.free(unsafe.Pointer(cSQL))
	var errMsg *C.char
	rc := C.ase_sqlite_exec(d.ptr, cSQL, &errMsg)
	if rc != C.ASE_SQLITE_OK {
		msg := C.GoString(C.ase_sqlite_errmsg(d.ptr))
		if errMsg != nil {
			msg = C.GoString(errMsg)
			C.ase_sqlite_free(unsafe.Pointer(errMsg))
		}
		return fmt.Errorf("sqlite exec error (rc=%d): %s", int(rc), msg)
	}
	return nil
}

// LastInsertRowID returns the rowid of the most recent INSERT.
func (d *DB) LastInsertRowID() int64 {
	return int64(C.ase_sqlite_last_insert_rowid(d.ptr))
}

// Prepare compiles a SQL statement.
func (d *DB) Prepare(sql string) (*Stmt, error) {
	if d == nil || d.ptr == nil {
		return nil, errors.New("db is closed")
	}
	cSQL := C.CString(sql)
	defer C.free(unsafe.Pointer(cSQL))
	var stmtPtr *C.sqlite3_stmt
	rc := C.ase_sqlite_prepare_v2(d.ptr, cSQL, C.int(len(sql)), &stmtPtr)
	if rc != C.ASE_SQLITE_OK {
		return nil, fmt.Errorf("sqlite prepare error (rc=%d): %s [sql=%s]", int(rc), C.GoString(C.ase_sqlite_errmsg(d.ptr)), sql)
	}
	return &Stmt{ptr: stmtPtr, db: d}, nil
}

func (s *Stmt) Finalize() error {
	if s == nil || s.ptr == nil {
		return nil
	}
	rc := C.ase_sqlite_finalize(s.ptr)
	s.ptr = nil
	if rc != C.ASE_SQLITE_OK {
		return fmt.Errorf("sqlite finalize error (rc=%d)", int(rc))
	}
	return nil
}

func (s *Stmt) Reset() error {
	rc := C.ase_sqlite_reset(s.ptr)
	if rc != C.ASE_SQLITE_OK {
		return fmt.Errorf("sqlite reset error (rc=%d)", int(rc))
	}
	_ = C.ase_sqlite_clear_bindings(s.ptr)
	return nil
}

func (s *Stmt) Step() (bool, error) {
	rc := C.ase_sqlite_step(s.ptr)
	switch rc {
	case C.ASE_SQLITE_ROW:
		return true, nil
	case C.ASE_SQLITE_DONE:
		return false, nil
	default:
		return false, fmt.Errorf("sqlite step error (rc=%d): %s", int(rc), C.GoString(C.ase_sqlite_errmsg(s.db.ptr)))
	}
}

func (s *Stmt) ExecStep() error {
	_, err := s.Step()
	if err != nil {
		_ = s.Reset()
		return err
	}
	return s.Reset()
}

func (s *Stmt) BindNull(idx int) {
	C.ase_sqlite_bind_null(s.ptr, C.int(idx))
}

func (s *Stmt) BindInt64(idx int, v int64) {
	C.ase_sqlite_bind_int64(s.ptr, C.int(idx), C.int64_t(v))
}

func (s *Stmt) BindInt(idx int, v int) {
	C.ase_sqlite_bind_int64(s.ptr, C.int(idx), C.int64_t(v))
}

func (s *Stmt) BindBool(idx int, b bool) {
	if b {
		C.ase_sqlite_bind_int64(s.ptr, C.int(idx), 1)
	} else {
		C.ase_sqlite_bind_int64(s.ptr, C.int(idx), 0)
	}
}

func (s *Stmt) BindNullableInt64(idx int, v int64) {
	if v <= 0 {
		C.ase_sqlite_bind_null(s.ptr, C.int(idx))
	} else {
		C.ase_sqlite_bind_int64(s.ptr, C.int(idx), C.int64_t(v))
	}
}

func (s *Stmt) BindDouble(idx int, v float64) {
	C.ase_sqlite_bind_double(s.ptr, C.int(idx), C.double(v))
}

func (s *Stmt) BindText(idx int, v string) {
	if len(v) == 0 {
		empty := C.CString("")
		C.ase_sqlite_bind_text(s.ptr, C.int(idx), empty, 0)
		C.free(unsafe.Pointer(empty))
		return
	}
	cStr := C.CString(v)
	C.ase_sqlite_bind_text(s.ptr, C.int(idx), cStr, C.int(len(v)))
	C.free(unsafe.Pointer(cStr))
}

func (s *Stmt) ColInt64(col int) int64 {
	return int64(C.ase_sqlite_column_int64(s.ptr, C.int(col)))
}

func (s *Stmt) ColInt(col int) int {
	return int(C.ase_sqlite_column_int64(s.ptr, C.int(col)))
}

func (s *Stmt) ColDouble(col int) float64 {
	return float64(C.ase_sqlite_column_double(s.ptr, C.int(col)))
}

func (s *Stmt) ColText(col int) string {
	if C.ase_sqlite_column_type(s.ptr, C.int(col)) == C.ASE_SQLITE_NULL {
		return ""
	}
	p := C.ase_sqlite_column_text(s.ptr, C.int(col))
	if p == nil {
		return ""
	}
	n := C.ase_sqlite_column_bytes(s.ptr, C.int(col))
	return C.GoStringN(p, n)
}

func (s *Stmt) ColIsNull(col int) bool {
	return C.ase_sqlite_column_type(s.ptr, C.int(col)) == C.ASE_SQLITE_NULL
}

const SchemaSQL = `
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files (
    file_id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo TEXT NOT NULL,
    root_path TEXT NOT NULL,
    rel_path TEXT NOT NULL,
    abs_path TEXT NOT NULL UNIQUE,
    language TEXT NOT NULL,
    vm_family TEXT NOT NULL,
    loc INTEGER NOT NULL,
    byte_size INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    mtime_ns INTEGER NOT NULL,
    indexed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_files_repo_lang ON files(repo, language);
CREATE INDEX IF NOT EXISTS idx_files_sha ON files(sha256);

CREATE TABLE IF NOT EXISTS symbols (
    symbol_id INTEGER PRIMARY KEY AUTOINCREMENT,
    fqn TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    language TEXT NOT NULL,
    vm_family TEXT NOT NULL,
    repo TEXT NOT NULL,
    file_id INTEGER NOT NULL,
    parent_symbol_id INTEGER,
    parent_name TEXT NOT NULL DEFAULT '',
    visibility TEXT NOT NULL DEFAULT '',
    signature TEXT NOT NULL DEFAULT '',
    decorators_json TEXT NOT NULL DEFAULT '[]',
    bases_json TEXT NOT NULL DEFAULT '[]',
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    is_entrypoint INTEGER NOT NULL DEFAULT 0,
    is_unprivileged_callable INTEGER NOT NULL DEFAULT 0,
    meta_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_sym_fqn ON symbols(fqn);
CREATE INDEX IF NOT EXISTS idx_sym_name ON symbols(name);
CREATE INDEX IF NOT EXISTS idx_sym_file ON symbols(file_id);
CREATE INDEX IF NOT EXISTS idx_sym_parent ON symbols(parent_symbol_id);
CREATE INDEX IF NOT EXISTS idx_sym_kind_repo ON symbols(kind, repo);

CREATE TABLE IF NOT EXISTS edges (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    src_symbol_id INTEGER NOT NULL,
    dst_symbol_id INTEGER,
    dst_name TEXT NOT NULL,
    dst_qualifier TEXT NOT NULL DEFAULT '',
    edge_kind TEXT NOT NULL,
    resolution_status TEXT NOT NULL,
    file_id INTEGER NOT NULL,
    line INTEGER NOT NULL,
    call_expr TEXT NOT NULL DEFAULT '',
    is_in_try_catch INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src_symbol_id, edge_kind);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst_symbol_id, edge_kind);
CREATE INDEX IF NOT EXISTS idx_edges_dst_name ON edges(dst_name);
CREATE INDEX IF NOT EXISTS idx_edges_file ON edges(file_id);

CREATE TABLE IF NOT EXISTS state_flows (
    flow_id INTEGER PRIMARY KEY AUTOINCREMENT,
    function_symbol_id INTEGER NOT NULL,
    state_symbol_id INTEGER,
    state_name TEXT NOT NULL,
    container_name TEXT NOT NULL DEFAULT '',
    op_kind TEXT NOT NULL,
    value_source TEXT NOT NULL DEFAULT '',
    value_sink TEXT NOT NULL DEFAULT '',
    is_guarded INTEGER NOT NULL DEFAULT 0,
    guard_summary TEXT NOT NULL DEFAULT '',
    file_id INTEGER NOT NULL,
    line INTEGER NOT NULL,
    snippet TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_sf_fn ON state_flows(function_symbol_id);
CREATE INDEX IF NOT EXISTS idx_sf_state ON state_flows(state_name);
CREATE INDEX IF NOT EXISTS idx_sf_op ON state_flows(op_kind);
CREATE INDEX IF NOT EXISTS idx_sf_file ON state_flows(file_id);

CREATE TABLE IF NOT EXISTS guards (
    guard_id INTEGER PRIMARY KEY AUTOINCREMENT,
    function_symbol_id INTEGER NOT NULL,
    guard_kind TEXT NOT NULL,
    guard_name TEXT NOT NULL,
    condition_expr TEXT NOT NULL DEFAULT '',
    role_or_authority TEXT NOT NULL DEFAULT '',
    error_name TEXT NOT NULL DEFAULT '',
    file_id INTEGER NOT NULL,
    line INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_guards_fn ON guards(function_symbol_id);
CREATE INDEX IF NOT EXISTS idx_guards_kind ON guards(guard_kind, guard_name);
CREATE INDEX IF NOT EXISTS idx_guards_file ON guards(file_id);

CREATE TABLE IF NOT EXISTS storage_slots (
    layout_id INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_symbol_id INTEGER NOT NULL,
    contract_name TEXT NOT NULL,
    language TEXT NOT NULL,
    vm_family TEXT NOT NULL,
    inheritance_c3_json TEXT NOT NULL DEFAULT '[]',
    var_name TEXT NOT NULL,
    var_type TEXT NOT NULL,
    slot_index INTEGER NOT NULL DEFAULT -1,
    byte_offset INTEGER NOT NULL DEFAULT 0,
    byte_size INTEGER NOT NULL DEFAULT 32,
    is_packed INTEGER NOT NULL DEFAULT 0,
    is_mapping_or_dynamic INTEGER NOT NULL DEFAULT 0,
    storage_namespace TEXT NOT NULL DEFAULT '',
    collision_warning TEXT NOT NULL DEFAULT '',
    file_id INTEGER NOT NULL,
    line INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_storage_contract ON storage_slots(contract_name);
CREATE INDEX IF NOT EXISTS idx_storage_sym ON storage_slots(contract_symbol_id);
CREATE INDEX IF NOT EXISTS idx_storage_file ON storage_slots(file_id);

CREATE TABLE IF NOT EXISTS raw_storage_fields (
    raw_id INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_symbol_id INTEGER NOT NULL,
    contract_name TEXT NOT NULL,
    language TEXT NOT NULL,
    vm_family TEXT NOT NULL,
    var_name TEXT NOT NULL,
    var_type TEXT NOT NULL,
    is_mapping_or_dynamic INTEGER NOT NULL DEFAULT 0,
    storage_namespace TEXT NOT NULL DEFAULT '',
    collision_warning TEXT NOT NULL DEFAULT '',
    file_id INTEGER NOT NULL,
    line INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_raw_storage_file ON raw_storage_fields(file_id);
CREATE INDEX IF NOT EXISTS idx_raw_storage_lang ON raw_storage_fields(language);

CREATE TABLE IF NOT EXISTS recovery_paths (
    recovery_id INTEGER PRIMARY KEY AUTOINCREMENT,
    function_symbol_id INTEGER NOT NULL,
    fqn TEXT NOT NULL,
    recovery_kind TEXT NOT NULL,
    authority TEXT NOT NULL DEFAULT '',
    depends_on_state_json TEXT NOT NULL DEFAULT '[]',
    writes_state_json TEXT NOT NULL DEFAULT '[]',
    blocked_when_paused INTEGER NOT NULL DEFAULT 0,
    independent_of_corrupted_state INTEGER NOT NULL DEFAULT 1,
    file_id INTEGER NOT NULL,
    line INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_recovery_sym ON recovery_paths(function_symbol_id);
CREATE INDEX IF NOT EXISTS idx_recovery_kind ON recovery_paths(recovery_kind);
CREATE INDEX IF NOT EXISTS idx_recovery_file ON recovery_paths(file_id);

CREATE TABLE IF NOT EXISTS seams (
    seam_id INTEGER PRIMARY KEY AUTOINCREMENT,
    seam_kind TEXT NOT NULL,
    producer_symbol_id INTEGER,
    producer_repo TEXT NOT NULL,
    producer_lang TEXT NOT NULL,
    producer_vm TEXT NOT NULL,
    producer_name TEXT NOT NULL,
    consumer_symbol_id INTEGER,
    consumer_repo TEXT NOT NULL,
    consumer_lang TEXT NOT NULL,
    consumer_vm TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    shared_key TEXT NOT NULL,
    confidence REAL NOT NULL,
    evidence_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_seams_key ON seams(shared_key);
CREATE INDEX IF NOT EXISTS idx_seams_kind ON seams(seam_kind);
CREATE INDEX IF NOT EXISTS idx_seams_prod ON seams(producer_symbol_id);
CREATE INDEX IF NOT EXISTS idx_seams_cons ON seams(consumer_symbol_id);

CREATE VIRTUAL TABLE IF NOT EXISTS symbols_fts USING fts5(
    fqn,
    name,
    kind,
    signature,
    decorators_json,
    repo,
    content='symbols',
    content_rowid='symbol_id',
    tokenize="unicode61 tokenchars '_:'"
);

CREATE TABLE IF NOT EXISTS seam_hints (
    hint_id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id INTEGER NOT NULL,
    seam_kind TEXT NOT NULL,
    role TEXT NOT NULL,
    symbol_id INTEGER,
    symbol_fqn TEXT NOT NULL,
    symbol_name TEXT NOT NULL,
    shared_key TEXT NOT NULL,
    signature TEXT NOT NULL DEFAULT '',
    repo TEXT NOT NULL,
    language TEXT NOT NULL,
    vm_family TEXT NOT NULL,
    rel_path TEXT NOT NULL,
    line INTEGER NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_sh_file ON seam_hints(file_id);
CREATE INDEX IF NOT EXISTS idx_sh_kind_key ON seam_hints(seam_kind, shared_key);
`

// InitSchema initializes all 10 tables and indexes.
func (d *DB) InitSchema() error {
	return d.Exec(SchemaSQL)
}

// ExistingFileRecord stores cached file stats for incremental delta indexing.
type ExistingFileRecord struct {
	FileID   int64
	AbsPath  string
	ByteSize int64
	MTimeNs  int64
	SHA256   string
}

// LoadExistingFiles loads existing file records keyed by abs_path.
func (d *DB) LoadExistingFiles() (map[string]ExistingFileRecord, error) {
	out := make(map[string]ExistingFileRecord)
	stmt, err := d.Prepare(`SELECT file_id, abs_path, byte_size, mtime_ns, sha256 FROM files`)
	if err != nil {
		return nil, err
	}
	defer stmt.Finalize()
	for {
		ok, err := stmt.Step()
		if err != nil {
			return nil, err
		}
		if !ok {
			break
		}
		rec := ExistingFileRecord{
			FileID:   stmt.ColInt64(0),
			AbsPath:  stmt.ColText(1),
			ByteSize: stmt.ColInt64(2),
			MTimeNs:  stmt.ColInt64(3),
			SHA256:   stmt.ColText(4),
		}
		out[rec.AbsPath] = rec
	}
	return out, nil
}

// DeleteFileCascade deletes all rows associated with fileID (plus recovery_paths/edges)
// and cleans/resets any inbound edges from unchanged files pointing to deleted symbols.
func (d *DB) DeleteFileCascade(fileID int64) error {
	tables := []string{
		`DELETE FROM edges WHERE resolution_status = 'interface_dispatched' AND dst_symbol_id IN (SELECT s.symbol_id FROM symbols s LEFT JOIN symbols p ON p.symbol_id = s.parent_symbol_id WHERE s.file_id = ? AND COALESCE(p.kind, '') != 'interface')`,
		`UPDATE edges SET dst_symbol_id = NULL, resolution_status = 'external_unknown' WHERE dst_symbol_id IN (SELECT symbol_id FROM symbols WHERE file_id = ?)`,
		`DELETE FROM seam_hints WHERE file_id = ?`,
		`DELETE FROM edges WHERE file_id = ?`,
		`DELETE FROM state_flows WHERE file_id = ?`,
		`DELETE FROM guards WHERE file_id = ?`,
		`DELETE FROM raw_storage_fields WHERE file_id = ?`,
		`DELETE FROM storage_slots WHERE file_id = ?`,
		`DELETE FROM recovery_paths WHERE file_id = ?`,
		`DELETE FROM symbols WHERE file_id = ?`,
		`DELETE FROM files WHERE file_id = ?`,
	}
	for _, q := range tables {
		st, err := d.Prepare(q)
		if err != nil {
			return err
		}
		st.BindInt64(1, fileID)
		err = st.ExecStep()
		_ = st.Finalize()
		if err != nil {
			return err
		}
	}
	return nil
}

// ResetAllData clears all indexed tables for a clean full reindex.
func (d *DB) ResetAllData() error {
	return d.Exec(`
DELETE FROM seams;
DELETE FROM seam_hints;
DELETE FROM recovery_paths;
DELETE FROM raw_storage_fields;
DELETE FROM storage_slots;
DELETE FROM guards;
DELETE FROM state_flows;
DELETE FROM edges;
DELETE FROM symbols;
DELETE FROM files;
DELETE FROM meta;
`)
}

// RebuildFTS rebuilds the FTS5 index from symbols.
func (d *DB) RebuildFTS() error {
	return d.Exec(`INSERT INTO symbols_fts(symbols_fts) VALUES('rebuild');`)
}

// SetMeta inserts or updates a key in the meta table.
func (d *DB) SetMeta(key, value string) error {
	st, err := d.Prepare(`INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value`)
	if err != nil {
		return err
	}
	defer st.Finalize()
	st.BindText(1, key)
	st.BindText(2, value)
	return st.ExecStep()
}

// GetMeta reads a key from the meta table, returning ("", nil) if absent.
func (d *DB) GetMeta(key string) (string, error) {
	st, err := d.Prepare(`SELECT value FROM meta WHERE key = ?`)
	if err != nil {
		return "", err
	}
	defer st.Finalize()
	st.BindText(1, key)
	ok, err := st.Step()
	if err != nil {
		return "", err
	}
	if !ok {
		return "", nil
	}
	return st.ColText(0), nil
}

// WriterBatch manages prepared statements inside a transaction for high-throughput persistence.
type WriterBatch struct {
	db         *DB
	insFile    *Stmt
	insSym     *Stmt
	updPar     *Stmt
	insEdge    *Stmt
	insSF      *Stmt
	insGuard   *Stmt
	insRawStor *Stmt
	insStor    *Stmt
	insHint    *Stmt
	inTx       bool
}

// NewWriterBatch creates prepared statements for single-writer batching.
func NewWriterBatch(db *DB) (*WriterBatch, error) {
	wb := &WriterBatch{db: db}
	var err error
	wb.insFile, err = db.Prepare(`INSERT INTO files(repo, root_path, rel_path, abs_path, language, vm_family, loc, byte_size, sha256, mtime_ns, indexed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		return nil, err
	}
	wb.insSym, err = db.Prepare(`INSERT INTO symbols(fqn, name, kind, language, vm_family, repo, file_id, parent_symbol_id, parent_name, visibility, signature, decorators_json, bases_json, start_line, end_line, is_entrypoint, is_unprivileged_callable, meta_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	wb.updPar, err = db.Prepare(`UPDATE symbols SET parent_symbol_id = ? WHERE symbol_id = ?`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	wb.insEdge, err = db.Prepare(`INSERT INTO edges(src_symbol_id, dst_symbol_id, dst_name, dst_qualifier, edge_kind, resolution_status, file_id, line, call_expr, is_in_try_catch) VALUES(?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	wb.insSF, err = db.Prepare(`INSERT INTO state_flows(function_symbol_id, state_symbol_id, state_name, container_name, op_kind, value_source, value_sink, is_guarded, guard_summary, file_id, line, snippet) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	wb.insGuard, err = db.Prepare(`INSERT INTO guards(function_symbol_id, guard_kind, guard_name, condition_expr, role_or_authority, error_name, file_id, line) VALUES(?,?,?,?,?,?,?,?)`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	wb.insRawStor, err = db.Prepare(`INSERT INTO raw_storage_fields(contract_symbol_id, contract_name, language, vm_family, var_name, var_type, is_mapping_or_dynamic, storage_namespace, collision_warning, file_id, line) VALUES(?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	wb.insStor, err = db.Prepare(`INSERT INTO storage_slots(contract_symbol_id, contract_name, language, vm_family, inheritance_c3_json, var_name, var_type, slot_index, byte_offset, byte_size, is_packed, is_mapping_or_dynamic, storage_namespace, collision_warning, file_id, line) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	wb.insHint, err = db.Prepare(`INSERT INTO seam_hints(file_id, seam_kind, role, symbol_id, symbol_fqn, symbol_name, shared_key, signature, repo, language, vm_family, rel_path, line, details_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
	if err != nil {
		wb.Close()
		return nil, err
	}
	return wb, nil
}

func (wb *WriterBatch) Begin() error {
	if wb.inTx {
		return nil
	}
	if err := wb.db.Exec(`BEGIN IMMEDIATE`); err != nil {
		return err
	}
	wb.inTx = true
	return nil
}

func (wb *WriterBatch) Commit() error {
	if !wb.inTx {
		return nil
	}
	if err := wb.db.Exec(`COMMIT`); err != nil {
		return err
	}
	wb.inTx = false
	return nil
}

func (wb *WriterBatch) Close() {
	if wb.inTx {
		_ = wb.Commit()
	}
	for _, st := range []*Stmt{wb.insFile, wb.insSym, wb.updPar, wb.insEdge, wb.insSF, wb.insGuard, wb.insRawStor, wb.insStor, wb.insHint} {
		if st != nil {
			_ = st.Finalize()
		}
	}
}

func mustJSON(v any, fallback string) string {
	if v == nil {
		return fallback
	}
	b, err := json.Marshal(v)
	if err != nil || string(b) == "null" {
		return fallback
	}
	return string(b)
}

// WriteFileIR persists a parsed FileIR into SQLite and assigns DB IDs.
func (wb *WriterBatch) WriteFileIR(fir *ir.FileIR) error {
	if err := wb.Begin(); err != nil {
		return err
	}

	wb.insFile.BindText(1, fir.File.Repo)
	wb.insFile.BindText(2, fir.File.RootPath)
	wb.insFile.BindText(3, fir.File.RelPath)
	wb.insFile.BindText(4, fir.File.AbsPath)
	wb.insFile.BindText(5, fir.File.Language)
	wb.insFile.BindText(6, fir.File.VMFamily)
	wb.insFile.BindInt(7, fir.File.LOC)
	wb.insFile.BindInt64(8, fir.File.ByteSize)
	wb.insFile.BindText(9, fir.File.SHA256)
	wb.insFile.BindInt64(10, fir.File.MTimeNs)
	wb.insFile.BindText(11, fir.File.IndexedAt)
	if err := wb.insFile.ExecStep(); err != nil {
		return fmt.Errorf("insert file %s: %w", fir.File.AbsPath, err)
	}
	fileID := wb.db.LastInsertRowID()
	fir.File.FileID = fileID

	// Map FQN and short container names to assigned symbol IDs within this file.
	fqnToID := make(map[string]int64, len(fir.Symbols))
	containerToID := make(map[string]int64, 8)
	evmContainerToID := make(map[string]int64, 4)
	structContainerToID := make(map[string]int64, 8)
	stateVarToID := make(map[string]int64, 16)

	for i := range fir.Symbols {
		sym := &fir.Symbols[i]
		sym.FileID = fileID
		wb.insSym.BindText(1, sym.FQN)
		wb.insSym.BindText(2, sym.Name)
		wb.insSym.BindText(3, sym.Kind)
		wb.insSym.BindText(4, sym.Language)
		wb.insSym.BindText(5, sym.VMFamily)
		wb.insSym.BindText(6, sym.Repo)
		wb.insSym.BindInt64(7, fileID)
		wb.insSym.BindNullableInt64(8, sym.ParentSymbolID)
		wb.insSym.BindText(9, sym.ParentName)
		wb.insSym.BindText(10, sym.Visibility)
		wb.insSym.BindText(11, sym.Signature)
		wb.insSym.BindText(12, mustJSON(sym.Decorators, "[]"))
		wb.insSym.BindText(13, mustJSON(sym.Bases, "[]"))
		wb.insSym.BindInt(14, sym.StartLine)
		wb.insSym.BindInt(15, sym.EndLine)
		wb.insSym.BindBool(16, sym.IsEntrypoint)
		wb.insSym.BindBool(17, sym.IsUnprivilegedCallable)
		wb.insSym.BindText(18, mustJSON(sym.Meta, "{}"))
		if err := wb.insSym.ExecStep(); err != nil {
			return fmt.Errorf("insert symbol %s: %w", sym.FQN, err)
		}
		sym.SymbolID = wb.db.LastInsertRowID()
		fqnToID[sym.FQN] = sym.SymbolID
		switch sym.Kind {
		case "contract", "abstract", "library":
			evmContainerToID[sym.Name] = sym.SymbolID
			containerToID[sym.Name] = sym.SymbolID
		case "interface":
			if _, exists := evmContainerToID[sym.Name]; !exists {
				evmContainerToID[sym.Name] = sym.SymbolID
			}
			if _, exists := containerToID[sym.Name]; !exists {
				containerToID[sym.Name] = sym.SymbolID
			}
		case "struct":
			if _, exists := structContainerToID[sym.Name]; !exists {
				structContainerToID[sym.Name] = sym.SymbolID
			}
			if _, exists := containerToID[sym.Name]; !exists {
				containerToID[sym.Name] = sym.SymbolID
			}
		case "module", "program", "trait", "impl", "table":
			if _, exists := containerToID[sym.Name]; !exists {
				containerToID[sym.Name] = sym.SymbolID
			}
		case "state_var", "constant":
			stateVarToID[sym.Name] = sym.SymbolID
			if sym.ParentName != "" {
				stateVarToID[sym.ParentName+"."+sym.Name] = sym.SymbolID
			}
		}
	}

	// Resolve intra-file parent_symbol_id
	for i := range fir.Symbols {
		sym := &fir.Symbols[i]
		if sym.ParentSymbolID == 0 && sym.ParentName != "" {
			if pid, ok := fqnToID[sym.ParentName]; ok {
				sym.ParentSymbolID = pid
			} else if pid, ok := containerToID[sym.ParentName]; ok {
				sym.ParentSymbolID = pid
			}
			if sym.ParentSymbolID > 0 {
				wb.updPar.BindInt64(1, sym.ParentSymbolID)
				wb.updPar.BindInt64(2, sym.SymbolID)
				_ = wb.updPar.ExecStep()
			}
		}
	}

	resolveSym := func(fqn string) int64 {
		if id, ok := fqnToID[fqn]; ok {
			return id
		}
		if id, ok := containerToID[fqn]; ok {
			return id
		}
		return 0
	}

	for i := range fir.Edges {
		e := &fir.Edges[i]
		e.FileID = fileID
		if e.SrcSymbolID == 0 && e.SrcFQN != "" {
			e.SrcSymbolID = resolveSym(e.SrcFQN)
		}
		if e.DstSymbolID == 0 && e.DstName != "" {
			if id, ok := fqnToID[e.DstName]; ok {
				e.DstSymbolID = id
				if e.ResolutionStatus == "" || e.ResolutionStatus == "external_unknown" {
					e.ResolutionStatus = "resolved"
				}
			}
		}
		wb.insEdge.BindInt64(1, e.SrcSymbolID)
		wb.insEdge.BindNullableInt64(2, e.DstSymbolID)
		wb.insEdge.BindText(3, e.DstName)
		wb.insEdge.BindText(4, e.DstQualifier)
		wb.insEdge.BindText(5, e.EdgeKind)
		if e.ResolutionStatus == "" {
			e.ResolutionStatus = "external_unknown"
		}
		wb.insEdge.BindText(6, e.ResolutionStatus)
		wb.insEdge.BindInt64(7, fileID)
		wb.insEdge.BindInt(8, e.Line)
		wb.insEdge.BindText(9, e.CallExpr)
		wb.insEdge.BindBool(10, e.IsInTryCatch)
		if err := wb.insEdge.ExecStep(); err != nil {
			return fmt.Errorf("insert edge: %w", err)
		}
	}

	for i := range fir.StateFlows {
		sf := &fir.StateFlows[i]
		sf.FileID = fileID
		if sf.FunctionSymbolID == 0 && sf.FunctionFQN != "" {
			sf.FunctionSymbolID = resolveSym(sf.FunctionFQN)
		}
		if sf.StateSymbolID == 0 {
			if sf.ContainerName != "" {
				if sid, ok := stateVarToID[sf.ContainerName+"."+sf.StateName]; ok {
					sf.StateSymbolID = sid
				}
			}
			if sf.StateSymbolID == 0 {
				if sid, ok := stateVarToID[sf.StateName]; ok {
					sf.StateSymbolID = sid
				}
			}
		}
		wb.insSF.BindInt64(1, sf.FunctionSymbolID)
		wb.insSF.BindNullableInt64(2, sf.StateSymbolID)
		wb.insSF.BindText(3, sf.StateName)
		wb.insSF.BindText(4, sf.ContainerName)
		wb.insSF.BindText(5, sf.OpKind)
		wb.insSF.BindText(6, sf.ValueSource)
		wb.insSF.BindText(7, sf.ValueSink)
		wb.insSF.BindBool(8, sf.IsGuarded)
		wb.insSF.BindText(9, sf.GuardSummary)
		wb.insSF.BindInt64(10, fileID)
		wb.insSF.BindInt(11, sf.Line)
		wb.insSF.BindText(12, sf.Snippet)
		if err := wb.insSF.ExecStep(); err != nil {
			return fmt.Errorf("insert state_flow: %w", err)
		}
	}

	for i := range fir.Guards {
		g := &fir.Guards[i]
		g.FileID = fileID
		if g.FunctionSymbolID == 0 && g.FunctionFQN != "" {
			g.FunctionSymbolID = resolveSym(g.FunctionFQN)
		}
		wb.insGuard.BindInt64(1, g.FunctionSymbolID)
		wb.insGuard.BindText(2, g.GuardKind)
		wb.insGuard.BindText(3, g.GuardName)
		wb.insGuard.BindText(4, g.ConditionExpr)
		wb.insGuard.BindText(5, g.RoleOrAuthority)
		wb.insGuard.BindText(6, g.ErrorName)
		wb.insGuard.BindInt64(7, fileID)
		wb.insGuard.BindInt(8, g.Line)
		if err := wb.insGuard.ExecStep(); err != nil {
			return fmt.Errorf("insert guard: %w", err)
		}
	}

	for i := range fir.Storage {
		st := &fir.Storage[i]
		st.FileID = fileID
		if st.ContractSymbolID == 0 && st.ContractName != "" {
			if st.Language == "solidity" || st.Language == "vyper" {
				if id, ok := evmContainerToID[st.ContractName]; ok {
					st.ContractSymbolID = id
				} else {
					st.ContractSymbolID = containerToID[st.ContractName]
				}
			} else if id, ok := structContainerToID[st.ContractName]; ok {
				st.ContractSymbolID = id
			} else {
				st.ContractSymbolID = containerToID[st.ContractName]
			}
		}
		if st.Language == "solidity" || st.Language == "vyper" {
			wb.insRawStor.BindInt64(1, st.ContractSymbolID)
			wb.insRawStor.BindText(2, st.ContractName)
			wb.insRawStor.BindText(3, st.Language)
			wb.insRawStor.BindText(4, st.VMFamily)
			wb.insRawStor.BindText(5, st.VarName)
			wb.insRawStor.BindText(6, st.VarType)
			wb.insRawStor.BindBool(7, st.IsMappingOrDynamic)
			wb.insRawStor.BindText(8, st.StorageNamespace)
			wb.insRawStor.BindText(9, st.CollisionWarning)
			wb.insRawStor.BindInt64(10, fileID)
			wb.insRawStor.BindInt(11, st.Line)
			if err := wb.insRawStor.ExecStep(); err != nil {
				return fmt.Errorf("insert raw_storage_field: %w", err)
			}
			continue
		}
		wb.insStor.BindInt64(1, st.ContractSymbolID)
		wb.insStor.BindText(2, st.ContractName)
		wb.insStor.BindText(3, st.Language)
		wb.insStor.BindText(4, st.VMFamily)
		wb.insStor.BindText(5, mustJSON(st.InheritanceC3, "[]"))
		wb.insStor.BindText(6, st.VarName)
		wb.insStor.BindText(7, st.VarType)
		wb.insStor.BindInt(8, st.SlotIndex)
		wb.insStor.BindInt(9, st.ByteOffset)
		wb.insStor.BindInt(10, st.ByteSize)
		wb.insStor.BindBool(11, st.IsPacked)
		wb.insStor.BindBool(12, st.IsMappingOrDynamic)
		wb.insStor.BindText(13, st.StorageNamespace)
		wb.insStor.BindText(14, st.CollisionWarning)
		wb.insStor.BindInt64(15, fileID)
		wb.insStor.BindInt(16, st.Line)
		if err := wb.insStor.ExecStep(); err != nil {
			return fmt.Errorf("insert storage_slot: %w", err)
		}
	}

	for i := range fir.SeamHints {
		h := &fir.SeamHints[i]
		symID := resolveSym(h.SymbolFQN)
		wb.insHint.BindInt64(1, fileID)
		wb.insHint.BindText(2, h.SeamKind)
		wb.insHint.BindText(3, h.Role)
		wb.insHint.BindNullableInt64(4, symID)
		wb.insHint.BindText(5, h.SymbolFQN)
		wb.insHint.BindText(6, h.SymbolName)
		wb.insHint.BindText(7, h.SharedKey)
		wb.insHint.BindText(8, h.Signature)
		wb.insHint.BindText(9, h.Repo)
		wb.insHint.BindText(10, h.Language)
		wb.insHint.BindText(11, h.VMFamily)
		wb.insHint.BindText(12, h.RelPath)
		wb.insHint.BindInt(13, h.Line)
		wb.insHint.BindText(14, mustJSON(h.Details, "{}"))
		if err := wb.insHint.ExecStep(); err != nil {
			return fmt.Errorf("insert seam_hint: %w", err)
		}
	}

	return nil
}
