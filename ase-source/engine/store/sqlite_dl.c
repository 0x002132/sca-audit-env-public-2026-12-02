#include "sqlite_dl.h"
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>

typedef void (*ase_destructor_t)(void *);
#define ASE_SQLITE_TRANSIENT ((ase_destructor_t)-1)

static pthread_once_t g_init_once = PTHREAD_ONCE_INIT;
static int g_init_rc = -1;
static char g_init_err[512] = {0};
static void *g_lib = NULL;

static int (*fn_open_v2)(const char *, sqlite3 **, int, const char *) = NULL;
static int (*fn_close_v2)(sqlite3 *) = NULL;
static int (*fn_busy_timeout)(sqlite3 *, int) = NULL;
static int (*fn_exec)(sqlite3 *, const char *, int (*)(void *, int, char **, char **), void *, char **) = NULL;
static void (*fn_free)(void *) = NULL;
static const char *(*fn_errmsg)(sqlite3 *) = NULL;
static int64_t (*fn_last_insert_rowid)(sqlite3 *) = NULL;
static int (*fn_changes)(sqlite3 *) = NULL;

static int (*fn_prepare_v2)(sqlite3 *, const char *, int, sqlite3_stmt **, const char **) = NULL;
static int (*fn_step)(sqlite3_stmt *) = NULL;
static int (*fn_reset)(sqlite3_stmt *) = NULL;
static int (*fn_clear_bindings)(sqlite3_stmt *) = NULL;
static int (*fn_finalize)(sqlite3_stmt *) = NULL;

static int (*fn_bind_null)(sqlite3_stmt *, int) = NULL;
static int (*fn_bind_int64)(sqlite3_stmt *, int, int64_t) = NULL;
static int (*fn_bind_double)(sqlite3_stmt *, int, double) = NULL;
static int (*fn_bind_text)(sqlite3_stmt *, int, const char *, int, void (*)(void *)) = NULL;

static int (*fn_column_count)(sqlite3_stmt *) = NULL;
static int (*fn_column_type)(sqlite3_stmt *, int) = NULL;
static const char *(*fn_column_name)(sqlite3_stmt *, int) = NULL;
static int64_t (*fn_column_int64)(sqlite3_stmt *, int) = NULL;
static double (*fn_column_double)(sqlite3_stmt *, int) = NULL;
static const unsigned char *(*fn_column_text)(sqlite3_stmt *, int) = NULL;
static int (*fn_column_bytes)(sqlite3_stmt *, int) = NULL;

#define RESOLVE_SYM(target, name)                                                     \
    do {                                                                              \
        void *sym = dlsym(g_lib, name);                                               \
        if (!sym) {                                                                   \
            snprintf(g_init_err, sizeof(g_init_err), "dlsym failed for %s: %s",       \
                     name, dlerror() ? dlerror() : "unknown");                        \
            g_init_rc = -2;                                                           \
            return;                                                                   \
        }                                                                             \
        *(void **)(&(target)) = sym;                                                  \
    } while (0)

static void do_init(void) {
    const char *candidates[] = {
        "libsqlite3.so.0",
        "/usr/lib/x86_64-linux-gnu/libsqlite3.so.0",
        "/lib/x86_64-linux-gnu/libsqlite3.so.0",
        NULL
    };
    for (int i = 0; candidates[i] != NULL; i++) {
        g_lib = dlopen(candidates[i], RTLD_NOW | RTLD_LOCAL);
        if (g_lib != NULL) {
            break;
        }
    }
    if (!g_lib) {
        snprintf(g_init_err, sizeof(g_init_err), "dlopen libsqlite3.so.0 failed: %s",
                 dlerror() ? dlerror() : "unknown");
        g_init_rc = -1;
        return;
    }

    RESOLVE_SYM(fn_open_v2, "sqlite3_open_v2");
    RESOLVE_SYM(fn_close_v2, "sqlite3_close_v2");
    RESOLVE_SYM(fn_busy_timeout, "sqlite3_busy_timeout");
    RESOLVE_SYM(fn_exec, "sqlite3_exec");
    RESOLVE_SYM(fn_free, "sqlite3_free");
    RESOLVE_SYM(fn_errmsg, "sqlite3_errmsg");
    RESOLVE_SYM(fn_last_insert_rowid, "sqlite3_last_insert_rowid");
    RESOLVE_SYM(fn_changes, "sqlite3_changes");

    RESOLVE_SYM(fn_prepare_v2, "sqlite3_prepare_v2");
    RESOLVE_SYM(fn_step, "sqlite3_step");
    RESOLVE_SYM(fn_reset, "sqlite3_reset");
    RESOLVE_SYM(fn_clear_bindings, "sqlite3_clear_bindings");
    RESOLVE_SYM(fn_finalize, "sqlite3_finalize");

    RESOLVE_SYM(fn_bind_null, "sqlite3_bind_null");
    RESOLVE_SYM(fn_bind_int64, "sqlite3_bind_int64");
    RESOLVE_SYM(fn_bind_double, "sqlite3_bind_double");
    RESOLVE_SYM(fn_bind_text, "sqlite3_bind_text");

    RESOLVE_SYM(fn_column_count, "sqlite3_column_count");
    RESOLVE_SYM(fn_column_type, "sqlite3_column_type");
    RESOLVE_SYM(fn_column_name, "sqlite3_column_name");
    RESOLVE_SYM(fn_column_int64, "sqlite3_column_int64");
    RESOLVE_SYM(fn_column_double, "sqlite3_column_double");
    RESOLVE_SYM(fn_column_text, "sqlite3_column_text");
    RESOLVE_SYM(fn_column_bytes, "sqlite3_column_bytes");

    g_init_rc = 0;
}

int ase_sqlite_init(char *errbuf, int errbuf_len) {
    pthread_once(&g_init_once, do_init);
    if (g_init_rc != 0 && errbuf && errbuf_len > 0) {
        snprintf(errbuf, (size_t)errbuf_len, "%s", g_init_err);
    }
    return g_init_rc;
}

int ase_sqlite_open_v2(const char *filename, sqlite3 **ppDb, int flags, const char *zVfs) {
    return fn_open_v2(filename, ppDb, flags, zVfs);
}

int ase_sqlite_close_v2(sqlite3 *db) {
    return fn_close_v2(db);
}

int ase_sqlite_busy_timeout(sqlite3 *db, int ms) {
    return fn_busy_timeout(db, ms);
}

int ase_sqlite_exec(sqlite3 *db, const char *sql, char **errmsg) {
    return fn_exec(db, sql, NULL, NULL, errmsg);
}

void ase_sqlite_free(void *ptr) {
    if (ptr && fn_free) {
        fn_free(ptr);
    }
}

const char *ase_sqlite_errmsg(sqlite3 *db) {
    return fn_errmsg(db);
}

int64_t ase_sqlite_last_insert_rowid(sqlite3 *db) {
    return fn_last_insert_rowid(db);
}

int ase_sqlite_changes(sqlite3 *db) {
    return fn_changes(db);
}

int ase_sqlite_prepare_v2(sqlite3 *db, const char *zSql, int nByte, sqlite3_stmt **ppStmt) {
    return fn_prepare_v2(db, zSql, nByte, ppStmt, NULL);
}

int ase_sqlite_step(sqlite3_stmt *stmt) {
    return fn_step(stmt);
}

int ase_sqlite_reset(sqlite3_stmt *stmt) {
    return fn_reset(stmt);
}

int ase_sqlite_clear_bindings(sqlite3_stmt *stmt) {
    return fn_clear_bindings(stmt);
}

int ase_sqlite_finalize(sqlite3_stmt *stmt) {
    return fn_finalize(stmt);
}

int ase_sqlite_bind_null(sqlite3_stmt *stmt, int idx) {
    return fn_bind_null(stmt, idx);
}

int ase_sqlite_bind_int64(sqlite3_stmt *stmt, int idx, int64_t val) {
    return fn_bind_int64(stmt, idx, val);
}

int ase_sqlite_bind_double(sqlite3_stmt *stmt, int idx, double val) {
    return fn_bind_double(stmt, idx, val);
}

int ase_sqlite_bind_text(sqlite3_stmt *stmt, int idx, const char *val, int nBytes) {
    return fn_bind_text(stmt, idx, val, nBytes, ASE_SQLITE_TRANSIENT);
}

int ase_sqlite_column_count(sqlite3_stmt *stmt) {
    return fn_column_count(stmt);
}

int ase_sqlite_column_type(sqlite3_stmt *stmt, int iCol) {
    return fn_column_type(stmt, iCol);
}

const char *ase_sqlite_column_name(sqlite3_stmt *stmt, int N) {
    return fn_column_name(stmt, N);
}

int64_t ase_sqlite_column_int64(sqlite3_stmt *stmt, int iCol) {
    return fn_column_int64(stmt, iCol);
}

double ase_sqlite_column_double(sqlite3_stmt *stmt, int iCol) {
    return fn_column_double(stmt, iCol);
}

const char *ase_sqlite_column_text(sqlite3_stmt *stmt, int iCol) {
    return (const char *)fn_column_text(stmt, iCol);
}

int ase_sqlite_column_bytes(sqlite3_stmt *stmt, int iCol) {
    return fn_column_bytes(stmt, iCol);
}
