/**
 * role_map classification — the single implementation the tool and the builder share.
 *
 * The failure this closes (measured 2026-11-22): the loaded plugin in a long-lived
 * host is not the file on disk. `role_map` on a target that had never been mapped
 * in this process returned 565 of 572 functions as `unknown` with the visibility
 * column reading `function` — the pre-2026-11-21 parser — because the host kept the
 * module it loaded at startup. The map a run reads must be the map today's source
 * produces, so the classifier lives here (stdlib only, no plugin deps) and both the
 * tool and scripts/role_map_build.mjs import it: one implementation, no drift.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

const CAP = /\b[A-Za-z_]*(?:Cap|Admin|Owner|Authority|Treasury|Controller|Guardian)\b/;
// A Solidity capability is a modifier, not a parameter: the signature carries no
// `AdminCap`, so before this list every public function read `unprivileged` whatever
// its modifier said. Measured 2026-11-22 on a perps target: 29 of 60 "unprivileged"
// rows carried a trusted-role modifier (18 onlyOwner, 9 onlyEndpoint, 2
// onlyImplDeployer), i.e. the actor census overstated permissionless surface by half.
// Self-gates are deliberately absent: onlyInitializing, onlyProxy, onlyDelegateCall,
// nonReentrant and onlyNotRegistered restrict the call path, not the caller's identity.
const ROLE_MOD =
    /\b(?:onlyOwner|onlyAdmin|onlyRole|onlyGovernance|onlyGov|onlySequencer|onlyResolver|onlyOperator|onlyKeeper|onlyGuardian|onlyEndpoint|onlyEngine|onlyImplDeployer|onlyImpl|onlyDeployer|onlyProxyManager|onlyManager|onlyClearinghouse|onlyMinter|onlyTimelock|onlyMultisig|onlyTrusted|onlyWhitelisted|requiresAuth|hasRole)\b/g;
const DECL = /(public\s+(?:entry\s+)?fun|public\(friend\)\s+fun|fun|function|fn|func|constructor|receive|fallback)\s+(\w+)\s*\(([^)]*)\)/g;
// A role check is often a HELPER CALL, not a modifier and not a parameter. Measured
// 2026-11-23 on the cetus DLMM target: `config.add_bin_config`/`update_bin_config`/
// `delete_bin_config` and `partner.create_partner` printed `unprivileged` while each
// aborts through its own `check_*_role` helper (`config.move:576/650/687`,
// `partner.move:239`), so the actor census handed the hunt writers that no untrusted
// address can reach. The Move assert form carries the same statement.
const GUARD_CALL = /\b(?:check|assert|verify|require|ensure|only)_[A-Za-z0-9_]*(?:role|manager|admin|owner|cap|auth)[A-Za-z0-9_]*\s*\(/gi;
const GUARD_ASSERT = /\bassert!\s*\([^;]{0,200}?(?:has_role|is_admin|is_manager|_cap\b|role::)/i;

// A declaration inside a string literal is not a declaration. Measured 2026-11-23 on
// the relay oracle target: 23 of 26 "production functions" were Solidity ABI strings
// inside a TypeScript `parseAbi([...])` call (`"function family() view returns (string)"`),
// so close_guard named them abandoned and the census overstated the surface by 8x.
// Mask string, template and comment bodies before matching, keeping byte offsets.
export function maskLiterals(body) {
    const out = body.split("");
    let mode = null;
    for (let i = 0; i < body.length; i += 1) {
        const ch = body[i];
        const next = body[i + 1];
        if (mode === null) {
            if (ch === '"' || ch === "'" || ch === "`") { mode = ch; out[i] = " "; continue; }
            if (ch === "/" && next === "/") { mode = "line"; out[i] = " "; out[i + 1] = " "; i += 1; continue; }
            if (ch === "/" && next === "*") { mode = "block"; out[i] = " "; out[i + 1] = " "; i += 1; continue; }
            continue;
        }
        if (mode === "line") {
            if (ch === "\n") { mode = null; continue; }
            out[i] = " "; continue;
        }
        if (ch === "\n" || ch === "\r") continue;
        if (mode === "block") {
            out[i] = " ";
            if (ch === "*" && next === "/") { out[i + 1] = " "; i += 1; mode = null; }
            continue;
        }
        out[i] = " ";
        if (ch === "\\") { i += 1; out[i] = " "; continue; }
        if (ch === mode) mode = null;
    }
    return out.join("");
}

// A TypeScript class method is an audit surface and `DECL` never matched it: measured
// 2026-11-23 on the relay oracle target, `src/services/attestation/index.ts` holds 48
// methods and the map reported 0 rows for the file, so the census under-counted the
// surface while the ABI-string bug over-counted another (26 -> 11 rows after masking,
// with the 48 real methods still absent). Match methods on the masked body only.
const METHOD = /(?:^|\n)[ \t]*(?:(?:public|private|protected|static|async|override|readonly)[ \t]+)*([A-Za-z_$][\w$]*)[ \t]*\(([^)]*)\)[ \t]*(?::[ \t]*[A-Za-z_$<>\[\]|., \t:]{0,80})?[ \t]*\{/g;
const NOT_A_METHOD = new Set(["if", "for", "while", "switch", "catch", "function", "return", "do", "else", "try", "with"]);
const TS_EXT = /\.(?:ts|tsx|js|jsx|mjs|cjs)$/;

function tsMethods(code, body, seenLines) {
    const out = [];
    for (const m of code.matchAll(METHOD)) {
        const name = m[1];
        if (NOT_A_METHOD.has(name)) continue;
        const line = code.slice(0, m.index).split("\n").length + (m[0].startsWith("\n") ? 1 : 0);
        if (seenLines.has(line)) continue;
        const before = code.slice(Math.max(0, m.index - 24), m.index);
        if (/[.=:]\s*$/.test(before) || /\bnew\s*$/.test(before)) continue;
        const start = m[0].startsWith("\n") ? m.index + 1 : m.index;
        out.push({ name, line: code.slice(0, start).split("\n").length, sig: m[2], vis: /^\s*(?:private|protected)/.test(m[0].replace(/^\n/, "")) ? "private" : "public" });
    }
    return out;
}

export function areaOf(rel) {
    return rel.includes("/") ? rel.split("/").slice(0, 2).join("/") : ".";
}

export function classifyFile(rel, body) {
    const area = areaOf(rel);
    const module = rel.split("/").pop();
    const rows = [];
    const code = maskLiterals(body);
    for (const m of code.matchAll(DECL)) {
        const name = m[2];
        const decl = m[1].replace(/\s+/g, " ");
        // The modifier region after the parameter list, not a fixed char window:
        // `function foo(...)\n  external\n  onlyOwner\n{` must read `external`.
        const tail = code.slice(m.index + m[0].length, m.index + m[0].length + 400);
        const tailCut = tail.split("{")[0].split(";")[0];
        let vis = decl;
        if (decl === "function" || decl === "constructor" || decl === "receive" || decl === "fallback") {
            const v = tailCut.match(/\b(public|external|internal|private)\b/);
            vis = v ? v[1] : decl === "constructor" ? "public" : "internal";
        } else if (decl === "fn") {
            const before = body.slice(Math.max(0, m.index - 12), m.index);
            vis = /\bpub(\s*\([^)]*\))?\s*$/.test(before) ? "public" : "private";
        }
        const sig = m[3];
        const caps = [...new Set((sig.match(new RegExp(CAP.source, "g")) ?? []).map(String))];
        // The modifier region is where a Solidity function states the role it demands.
        const roles = [...new Set((tailCut.match(ROLE_MOD) ?? []).map((x) => `role:${x}`))];
        caps.push(...roles.filter((r) => !caps.includes(r)));
        // The function's own body: brace-balanced from its opening brace, so a body
        // that mints AdminCap is not confused with the next function's body.
        const open = body.indexOf("{", m.index);
        let depth = 0;
        let end = open;
        for (let i = open; i < body.length; i += 1) {
            if (body[i] === "{") depth += 1;
            else if (body[i] === "}") {
                depth -= 1;
                if (depth === 0) {
                    end = i + 1;
                    break;
                }
            }
        }
        const window = body.slice(open, end);
        // Helper-call guards: a body that calls a `check_*_role`-shaped function or
        // asserts on a role/capability demands a capability even with no cap parameter.
        const guards = [...new Set((window.match(GUARD_CALL) ?? []).map((s) => `guard:${s.replace(/\s*\($/, "").trim()}`))];
        if (GUARD_ASSERT.test(window)) guards.push("guard:assert-role");
        caps.push(...guards.filter((g) => !caps.includes(g)));
        const line = body.slice(0, m.index).split("\n").length;
        const creates = [...new Set((window.match(new RegExp("\\b\\w*(?:Cap|Admin|Treasury)\\b(?=\\s*\\{)", "g")) ?? []).map(String))];
        const isPublic = /^public/.test(vis) && !/friend/.test(vis);
        // A test function is not an audit surface. Without this branch every consumer
        // inherited it: 622 test functions counted as production sites.
        const testOnly = /\/tests?\//i.test(rel) || /^(test_|new_)/.test(name) || /_for_test$/.test(name);
        const classification = testOnly
            ? "test-only"
            : caps.length > 0
                ? "privileged"
                : creates.length > 0 && isPublic
                    ? "unprivileged-creates"
                    : creates.length > 0
                        ? "privileged-creates"
                        : isPublic
                            ? "unprivileged"
                            : "unknown";
        rows.push({ area, module, fn: name, src: rel, line, vis, caps: caps.join(","), creates: creates.join(","), classification });
    }
    if (TS_EXT.test(rel)) {
        const seen = new Set(rows.map((r) => r.line));
        for (const meth of tsMethods(code, body, seen)) {
            const caps = [...new Set((meth.sig.match(new RegExp(CAP.source, "g")) ?? []).map(String))];
            const open = body.indexOf("{", code.indexOf(meth.name + "(", 0));
            const testOnly = /\/tests?\//i.test(rel) || /^(test_|new_)/.test(meth.name) || /_for_test$/.test(meth.name);
            const creates = [];
            const isPublic = meth.vis === "public";
            const classification = testOnly
                ? "test-only"
                : caps.length > 0
                    ? "privileged"
                    : isPublic
                        ? "unprivileged"
                        : "unknown";
            rows.push({ area, module, fn: meth.name, src: rel, line: meth.line, vis: meth.vis, caps: caps.join(","), creates: creates.join(","), classification });
        }
    }
    return rows;
}

export function classifyRoleMap({ srcDir, relFiles }) {
    const rows = [];
    for (const rel of relFiles) {
        let body = "";
        try {
            body = readFileSync(join(srcDir, rel), "utf8");
        } catch {
            continue;
        }
        rows.push(...classifyFile(rel, body));
    }
    return rows;
}

export const ROLE_MAP_HEADER =
    "area\tmodule\tfunction\tsource_path\tline\tvisibility\tcaps_required\tcreates_cap\tclassification";

export function roleMapText(rows) {
    return (
        ROLE_MAP_HEADER +
        "\n" +
        rows.map((r) => [r.area, r.module, r.fn, r.src, r.line, r.vis, r.caps, r.creates, r.classification].join("\t")).join("\n") +
        "\n"
    );
}
