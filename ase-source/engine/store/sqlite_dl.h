#ifndef ASE_SQLITE_DL_H
#define ASE_SQLITE_DL_H

#include <stdint.h>

typedef struct sqlite3 sqlite3;
typedef struct sqlite3_stmt sqlite3_stmt;

#define ASE_SQLITE_OK         0
#define ASE_SQLITE_ROW        100
#define ASE_SQLITE_DONE       101

#define ASE_SQLITE_OPEN_READONLY   0x00000001
#define ASE_SQLITE_OPEN_READWRITE  0x00000002
#define ASE_SQLITE_OPEN_CREATE     0x00000004
#define ASE_SQLITE_OPEN_FULLMUTEX  0x00010000

#define ASE_SQLITE_INTEGER    1
#define ASE_SQLITE_FLOAT      2
#define ASE_SQLITE_TEXT       3
#define ASE_SQLITE_BLOB       4
#define ASE_SQLITE_NULL       5

int ase_sqlite_init(char *errbuf, int errbuf_len);

int ase_sqlite_open_v2(const char *filename, sqlite3 **ppDb, int flags, const char *zVfs);
int ase_sqlite_close_v2(sqlite3 *db);
int ase_sqlite_busy_timeout(sqlite3 *db, int ms);
int ase_sqlite_exec(sqlite3 *db, const char *sql, char **errmsg);
void ase_sqlite_free(void *ptr);
const char *ase_sqlite_errmsg(sqlite3 *db);
int64_t ase_sqlite_last_insert_rowid(sqlite3 *db);
int ase_sqlite_changes(sqlite3 *db);

int ase_sqlite_prepare_v2(sqlite3 *db, const char *zSql, int nByte, sqlite3_stmt **ppStmt);
int ase_sqlite_step(sqlite3_stmt *stmt);
int ase_sqlite_reset(sqlite3_stmt *stmt);
int ase_sqlite_clear_bindings(sqlite3_stmt *stmt);
int ase_sqlite_finalize(sqlite3_stmt *stmt);

int ase_sqlite_bind_null(sqlite3_stmt *stmt, int idx);
int ase_sqlite_bind_int64(sqlite3_stmt *stmt, int idx, int64_t val);
int ase_sqlite_bind_double(sqlite3_stmt *stmt, int idx, double val);
int ase_sqlite_bind_text(sqlite3_stmt *stmt, int idx, const char *val, int nBytes);

int ase_sqlite_column_count(sqlite3_stmt *stmt);
int ase_sqlite_column_type(sqlite3_stmt *stmt, int iCol);
const char *ase_sqlite_column_name(sqlite3_stmt *stmt, int N);
int64_t ase_sqlite_column_int64(sqlite3_stmt *stmt, int iCol);
double ase_sqlite_column_double(sqlite3_stmt *stmt, int iCol);
const char *ase_sqlite_column_text(sqlite3_stmt *stmt, int iCol);
int ase_sqlite_column_bytes(sqlite3_stmt *stmt, int iCol);

#endif
