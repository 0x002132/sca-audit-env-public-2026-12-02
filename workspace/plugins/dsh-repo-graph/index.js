/**
 * dsh-repo-graph — group a multi-repository target before any file is read for a finding.
 *
 * The failure this replaces: a run starts at one repository, reads files in path order, and never
 * asks which other repositories in the same workspace consume what it produces. When a target is
 * eight repositories that call each other, the finding is usually on the seam — a value crossing a
 * package boundary whose units, decimals or identity one side assumes and the other side defines.
 *
 * Three tools, one direction each:
 *   repo_graph    discover repositories, extract the cross-repository edges (manifest dependency,
 *                 path dependency, import, package-name reference) with file:line evidence, cluster
 *                 them, then split every cluster into file groups (repo + package directory)
 *   group_status  groups, order, covered/uncovered against a ledger
 *   group_next    the next uncovered group in import order, with the files an arm owns
 *
 * Output (all under <out>):
 *   REPO-GRAPH.json  repositories, edges, clusters
 *   REPO-GRAPH.tsv   one row per edge: src, dst, kind, hits, evidence
 *   GROUPS.tsv       group_id, kind, cluster, repo, surface, files, languages, order, instruments
 *   REPO-GROUPS.md   the human page: clusters, groups, and the loop the arms follow
 *
 * Deterministic: no model, no network, no corpus. A group is a file set plus an order, never a
 * hypothesis.
 */
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync, statSync } from "node:fs";
import { atomicWrite } from "../dsh-thinking/io.js";
import { join, relative, dirname, extname, basename } from "node:path";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "repo-graph";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
});

const MAX_TEXT = 24000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? v.slice(0, MAX_TEXT) + "\n...[truncated]" : v;
};
const readText = (p) => {
    try {
        return existsSync(p) ? readFileSync(p, "utf8") : null;
    } catch {
        return null;
    }
};
const rows = (p) => {
    const s = readText(p);
    return s ? s.split("\n").filter(Boolean).map((l) => l.split("\t")) : [];
};
const norm = (v) => String(v ?? "").replace(/^\.\//, "").replace(/^targets\/[^/]+\//, "").replace(/[:#]L?\d+(-\d+)?$/, "");
const STOPWORDS = new Set(["sdk", "core", "common", "utils", "util", "contracts", "contract", "protocol", "protocols", "lib", "libs", "src", "test", "tests", "token", "tokens", "plugin", "plugins", "kit", "docs", "doc", "demo", "monorepo", "hub", "v1", "v2", "v3", "the", "and", "for", "app", "apps", "packages", "package", "example", "examples"]);
const words = (s) => String(s ?? "").toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length >= 3 && !STOPWORDS.has(w));

// Every language this workspace has seen or may see. A file whose extension is missing here is
// reported as `other:<ext>` in the graph, never silently dropped, so the count tells the truth.
const LANG = {
    ".sol": "solidity", ".vy": "vyper", ".yul": "yul", ".huff": "huff", ".cairo": "cairo",
    ".move": "move", ".sway": "sway", ".func": "func", ".tact": "tact", ".fc": "func",
    ".rs": "rust", ".go": "go", ".ts": "typescript", ".tsx": "tsx", ".mts": "typescript",
    ".cts": "typescript", ".js": "javascript", ".jsx": "jsx", ".mjs": "javascript", ".cjs": "javascript",
    ".py": "python", ".pyi": "python", ".rb": "ruby", ".php": "php", ".java": "java",
    ".kt": "kotlin", ".kts": "kotlin", ".scala": "scala", ".groovy": "groovy", ".clj": "clojure",
    ".cljs": "clojurescript", ".edn": "edn", ".ex": "elixir", ".exs": "elixir", ".erl": "erlang",
    ".hrl": "erlang", ".hs": "haskell", ".lhs": "haskell", ".ml": "ocaml", ".mli": "ocaml",
    ".fs": "fsharp", ".fsx": "fsharp", ".cs": "csharp", ".c": "c", ".h": "c", ".cc": "cpp",
    ".cpp": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp", ".m": "objective-c", ".mm": "objective-c",
    ".swift": "swift", ".dart": "dart", ".zig": "zig", ".nim": "nim", ".jl": "julia", ".r": "r",
    ".lua": "lua", ".pl": "perl", ".pm": "perl", ".sh": "bash", ".bash": "bash", ".zsh": "zsh",
    ".ps1": "powershell", ".bat": "batch", ".cmd": "batch", ".sql": "sql", ".graphql": "graphql",
    ".proto": "protobuf", ".thrift": "thrift", ".wat": "wasm", ".wast": "wasm", ".asm": "assembly",
    ".s": "assembly", ".teal": "teal", ".tl": "teal", ".ligo": "ligo", ".religo": "ligo",
    ".mligo": "ligo", ".caml": "ocaml", ".scilla": "scilla", ".tz": "michelson", ".daml": "daml",
    ".clar": "clarity", ".circom": "circom", ".cdc": "cadence", ".mvir": "move", ".aleo": "leo",
    ".leo": "leo", ".noir": "noir", ".nr": "noir", ".zkasm": "zkasm", ".wasm": "wasm-binary",
    ".tf": "terraform", ".hcl": "hcl", ".nix": "nix", ".cmake": "cmake", ".mk": "make",
    ".gradle": "gradle", ".sbt": "sbt", ".plist": "plist", ".asm68k": "assembly",
};
const MANIFEST = [
    "package.json", "Cargo.toml", "go.mod", "pyproject.toml", "setup.py", "requirements.txt",
    "Pipfile", "poetry.lock", "foundry.toml", "Move.toml", "Move.lock", "Anchor.toml",
    "hardhat.config.ts", "hardhat.config.js", "truffle-config.js", "brownie-config.yaml",
    "composer.json", "Gemfile", "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle",
    "Package.swift", "pubspec.yaml", "mix.exs", "rebar.config", "shard.yml", "project.clj",
    "deps.edn", "stack.yaml", "cabal.project", "meson.build", "CMakeLists.txt", "BUILD.bazel",
    "WORKSPACE", "MODULE.bazel", "SConstruct", "Makefile", "Scarb.toml", "snfoundry.toml",
    "Clarinet.toml", "daml.yaml", "foundry.lock", "ape-config.yaml", "bun.lockb", "pnpm-workspace.yaml",
].map((x) => x.toLowerCase());
const isManifest = (b) => MANIFEST.includes(String(b).toLowerCase());
const SKIP = new Set([
    "node_modules", ".git", ".dsh", ".state", "audits", "targets", "work", "datasets", "rooms",
    "harnesses", "tools", "docs", "env", "config", "prompts", "plugins", "scripts", "maps",
    "dist", "build", "out", "cache", "target", "vendor", "lib", "__pycache__", ".venv", "venv",
    ".next", "coverage", "artifacts", "typechain-types", ".turbo", ".pnpm-store", ".tmp",
]);
function walk(dir, out, depth, maxDepth) {
    if (depth > maxDepth || out.length > 20000) return;
    let entries;
    try {
        entries = readdirSync(dir, { withFileTypes: true });
    } catch {
        return;
    }
    for (const e of entries) {
        const p = join(dir, e.name);
        if (e.isDirectory()) {
            if (SKIP.has(e.name) || e.name.startsWith(".")) continue;
            walk(p, out, depth + 1, maxDepth);
        } else if (e.isFile()) {
            out.push(p);
        }
    }
}

function discoverRepos(base, root) {
    const repos = [];
    const seen = new Set();
    const starts = [];
    for (const e of readdirSync(base, { withFileTypes: true })) {
        if (!e.isDirectory() || SKIP.has(e.name) || e.name.startsWith(".")) continue;
        starts.push(join(base, e.name));
    }
    for (const start of starts) {
        const files = [];
        walk(start, files, 0, 3);
        const markers = [];
        for (const f of files) {
            const b = basename(f);
            if (b === ".git" || isManifest(b)) markers.push(f);
        }
        const gitDir = existsSync(join(start, ".git"));
        const manifests = markers.filter((f) => isManifest(basename(f)));
        if (!gitDir && manifests.length === 0) continue;
        const manifest = manifests.find((f) => basename(f) === "package.json") ?? manifests[0] ?? null;
        const name = manifest ? readManifestName(manifest) : basename(start);
        const key = name || basename(start);
        if (seen.has(key)) continue;
        seen.add(key);
        const src = [];
        walk(start, src, 0, 8);
        const lang = {};
        const files2 = [];
        const others = new Set();
        for (const f of src) {
            const ext = extname(f);
            const l = LANG[ext];
            if (!l) {
                if (ext) others.add(ext);
                continue;
            }
            lang[l] = (lang[l] ?? 0) + 1;
            files2.push(relative(base, f));
        }
        // Every package the repository itself ships. This is what makes `repo A imports
        // @scope/pkg` resolve to the repository that OWNS that package, which is the coupling
        // the operator asked for when the target is eight repositories and one calls another.
        // A vendored third-party copy (an @openzeppelin/contracts directory inside another
        // project) is not ownership: the name must relate to the repository, or the manifest
        // must mark itself private (a workspace member).
        const ownManifests = [];
        walk(start, ownManifests, 0, 8);
        const repoWords = words(`${key} ${basename(start)}`);
        const packages = [];
        for (const f of ownManifests) {
            if (!isManifest(basename(f))) continue;
            const n = readManifestName(f);
            if (!n) continue;
            const text = readText(f) ?? "";
            const isPrivate = /"private"\s*:\s*true/.test(text);
            const shares = words(n).some((w) => repoWords.includes(w));
            if (f !== manifest && !isPrivate && !shares) continue;
            packages.push({ name: n, path: relative(base, dirname(f)) });
        }
        repos.push({
            name: key,
            path: relative(base, start),
            abs: start,
            langs: lang,
            other_exts: [...others].sort(),
            files: files2.length,
            sources: files2,
            packages,
            deps: readDeps(start, manifests),
            manifest: manifest ? relative(base, manifest) : null,
        });
    }
    return repos;
}

function readManifestName(f) {
    const s = readText(f) ?? "";
    const b = basename(f);
    if (b === "package.json") {
        try {
            return JSON.parse(s).name ?? null;
        } catch {
            return null;
        }
    }
    if (b === "Cargo.toml") {
        const m = s.match(/^\s*\[package\][\s\S]*?^\s*name\s*=\s*"([^"]+)"/m);
        return m ? m[1] : null;
    }
    if (b === "go.mod") {
        const m = s.match(/^module\s+(\S+)/m);
        return m ? m[1].split("/").pop() : null;
    }
    if (b === "Move.toml") {
        const m = s.match(/^\s*name\s*=\s*"([^"]+)"/m);
        return m ? m[1] : null;
    }
    if (b === "pyproject.toml" || b === "Scarb.toml" || b === "Clarinet.toml") {
        const m = s.match(/^\s*name\s*=\s*"([^"]+)"/m);
        return m ? m[1] : null;
    }
    if (b === "composer.json") {
        try {
            return JSON.parse(s).name ?? null;
        } catch {
            return null;
        }
    }
    if (b === "pom.xml") {
        const m = s.match(/<artifactId>([^<]+)<\/artifactId>/);
        return m ? m[1] : null;
    }
    if (b === "build.gradle" || b === "build.gradle.kts" || b === "settings.gradle") {
        const m = s.match(/rootProject\.name\s*=\s*["']([^"']+)["']/) ?? s.match(/^\s*name\s*=\s*["']([^"']+)["']/m);
        return m ? m[1] : null;
    }
    if (b === "Package.swift") {
        const m = s.match(/name:\s*"([^"]+)"/);
        return m ? m[1] : null;
    }
    if (b === "pubspec.yaml") {
        const m = s.match(/^name:\s*([A-Za-z0-9_-]+)/m);
        return m ? m[1] : null;
    }
    if (b === "mix.exs") {
        const m = s.match(/app:\s*:([A-Za-z0-9_]+)/);
        return m ? m[1] : null;
    }
    if (b.endsWith(".cabal")) {
        const m = s.match(/^name:\s*([A-Za-z0-9-]+)/m);
        return m ? m[1] : null;
    }
    if (b === "daml.yaml" || b === "foundry.toml" || b === "Anchor.toml") {
        const m = s.match(/^\s*(?:name|package)\s*=\s*"([^"]+)"/m);
        return m ? m[1] : null;
    }
    return null;
}

function readDeps(start, manifests) {
    const deps = new Map();
    for (const f of manifests) {
        const s = readText(f) ?? "";
        const b = basename(f);
        if (b === "package.json") {
            try {
                const j = JSON.parse(s);
                for (const k of ["dependencies", "devDependencies", "peerDependencies", "optionalDependencies"]) {
                    for (const [n, v] of Object.entries(j[k] ?? {})) deps.set(n, { kind: String(v).startsWith("file:") || String(v).startsWith("link:") || String(v).startsWith("workspace:") ? "path-dep" : "dependency", at: relative(process.cwd(), f) });
                }
            } catch {}
        } else if (b === "Cargo.toml") {
            for (const m of s.matchAll(/^\s*([A-Za-z0-9_-]+)\s*=\s*\{([^}]*)\}/gm)) {
                if (/^\s*(name|version|edition|authors|license|description)/.test(m[1])) continue;
                const path = /path\s*=/.test(m[2]);
                deps.set(m[1], { kind: path ? "path-dep" : "dependency", at: relative(process.cwd(), f) });
            }
            for (const m of s.matchAll(/^\s*([A-Za-z0-9_-]+)\s*=\s*"([^"]+)"\s*$/gm)) {
                if (/^(name|version|edition|license|description|repository)$/.test(m[1])) continue;
                if (!deps.has(m[1])) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
            }
        } else if (b === "go.mod") {
            for (const m of s.matchAll(/^\s*(?:require\s+)?([\w./-]+)\s+v[\w.\-+]+/gm)) {
                deps.set(m[1].split("/").pop(), { kind: "dependency", at: relative(process.cwd(), f) });
            }
        } else if (b === "Move.toml") {
            const block = s.split(/^\[dependencies\]/m)[1] ?? "";
            for (const m of block.matchAll(/^\s*([A-Za-z0-9_-]+)\s*=/gm)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
        } else if (b === "composer.json") {
            try {
                const j = JSON.parse(s);
                for (const [n, v] of Object.entries(j.require ?? {})) deps.set(n, { kind: "dependency", at: relative(process.cwd(), f) });
                for (const [n, v] of Object.entries(j["require-dev"] ?? {})) deps.set(n, { kind: "dependency", at: relative(process.cwd(), f) });
            } catch {}
        } else if (b === "Gemfile") {
            for (const m of s.matchAll(/^\s*gem\s+["']([^"']+)["']/gm)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
        } else if (b === "pom.xml") {
            for (const m of s.matchAll(/<dependency>[\s\S]*?<artifactId>([^<]+)<\/artifactId>[\s\S]*?<\/dependency>/g)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
        } else if (b.startsWith("build.gradle") || b === "settings.gradle") {
            for (const m of s.matchAll(/["']([A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+)(?::[^"']*)?["']/g)) deps.set(m[1].split(":")[1], { kind: "dependency", at: relative(process.cwd(), f) });
            for (const m of s.matchAll(/include\s*\(?["']:([A-Za-z0-9_-]+)["']/g)) deps.set(m[1], { kind: "path-dep", at: relative(process.cwd(), f) });
        } else if (b === "Package.swift") {
            for (const m of s.matchAll(/\.package\([^)]*name:\s*"([^"]+)"/g)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
            for (const m of s.matchAll(/path:\s*"([^"]+)"/g)) deps.set(basename(m[1]), { kind: "path-dep", at: relative(process.cwd(), f) });
        } else if (b === "pubspec.yaml") {
            const block = s.split(/^dependencies:/m)[1]?.split(/^\S/m)[0] ?? "";
            for (const m of block.matchAll(/^\s{2}([A-Za-z0-9_]+):/gm)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
        } else if (b === "mix.exs") {
            for (const m of s.matchAll(/\{:([A-Za-z0-9_]+),\s*(path:|git:)/g)) deps.set(m[1], { kind: "path-dep", at: relative(process.cwd(), f) });
            for (const m of s.matchAll(/\{:([A-Za-z0-9_]+),\s*"[^"]*"/g)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
        } else if (b === "requirements.txt" || b === "Pipfile") {
            for (const m of s.matchAll(/^\s*([A-Za-z0-9_.-]+)\s*(?:[=<>~!]=|$)/gm)) if (m[1] && !/^#/.test(m[1])) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
        } else if (b === "project.clj" || b === "deps.edn" || b === "rebar.config" || b === "shard.yml") {
            for (const m of s.matchAll(/[:"']([A-Za-z0-9_.\/-]+)["']?\s*\{?\s*:?(?:mvn|git|path|version)?/g)) {
                const n = m[1].split("/").pop();
                if (n && !/^(deps|node|version|name|description)$/.test(n)) deps.set(n, { kind: "dependency", at: relative(process.cwd(), f) });
            }
        } else if (b.endsWith(".cabal") || b === "stack.yaml" || b === "cabal.project") {
            for (const m of s.matchAll(/^\s*(?:build-depends:|dependencies:)\s*([A-Za-z0-9_.-]+)/gm)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
            for (const m of s.matchAll(/^\s*-\s*([A-Za-z0-9_.-]+)\s*$/gm)) deps.set(m[1], { kind: "dependency", at: relative(process.cwd(), f) });
        } else if (b === "Anchor.toml") {
            for (const m of s.matchAll(/^\s*([A-Za-z0-9_-]+)\s*=\s*\{[^}]*path\s*=/gm)) deps.set(m[1], { kind: "path-dep", at: relative(process.cwd(), f) });
        }
    }
    return [...deps.entries()].map(([n, v]) => ({ name: n, kind: v.kind, at: v.at }));
}

function edgesOf(base, repos) {
    const byName = new Map(repos.map((r) => [r.name, r]));
    const alias = new Map();
    const pathAlias = new Map();
    const canon = (s) => String(s ?? "").toLowerCase().replace(/[^a-z0-9]/g, "");
    for (const r of repos) {
        // A dependency resolves by PACKAGE NAME (exact, with or without its scope). A local
        // directory name resolves only a path dependency, so a generic directory such as
        // `contracts` or `core` cannot tie two unrelated repositories together.
        const add = (k) => {
            if (!k) return;
            alias.set(k, r.name);
        };
        add(r.name);
        add(r.name.replace(/^@[^/]+\//, ""));
        for (const p of r.packages ?? []) {
            add(p.name);
            add(p.name.replace(/^@[^/]+\//, ""));
        }
        const addPath = (k) => {
            if (!k) return;
            pathAlias.set(k, r.name);
        };
        addPath(basename(r.path));
        for (const p of r.packages ?? []) addPath(basename(p.path));
    }
    const edges = [];
    const push = (src, dstName, kind, evidence) => {
        const map = kind === "path-dep" ? pathAlias : alias;
        const dst = map.get(dstName) ?? (kind === "path-dep" ? alias.get(dstName) : undefined) ?? byName.get(dstName)?.name;
        if (!dst) return;
        if (dst === src) return;
        edges.push({ src, dst, kind, evidence });
    };
    for (const r of repos) {
        for (const d of r.deps) push(r.name, d.name, d.kind, d.at);
    }
    // Import shapes by ecosystem. Each pattern keeps the language it came from so a row can say
    // which side of the boundary the reference was written in.
    const PATTERNS = [
        [/(?:from\s+|require\(\s*)["']([^"']+)["']/, "js"],
        [/^\s*import\s+["']([^"']+)["']/, "esm-bare"],
        [/^\s*#include\s*[<"]([^>"]+)[>"]/, "c"],
        [/^\s*use\s+([A-Za-z0-9_]+)::/, "rust-move"],
        [/^\s*use\s+([A-Za-z0-9_\\]+)\\/, "php"],
        [/^\s*using\s+([A-Za-z0-9_.]+)\s*;/, "csharp"],
        [/^\s*import\s+([A-Za-z0-9_.]+)\s*;/, "java-kotlin"],
        [/^\s*from\s+([A-Za-z0-9_.]+)\s+import/, "python"],
        [/^\s*import\s+([A-Za-z0-9_]+)\s*$/, "python"],
        [/@import\(\s*"([^"]+)"\s*\)/, "zig"],
        [/^\s*import\s+([A-Za-z0-9_]+)\s*$/, "swift"],
        [/require\(\s*["']([^"']+)["']\s*\)/, "lua"],
        [/^\s*(?:alias|import|use)\s+([A-Z][A-Za-z0-9_.]+)/, "elixir"],
        [/^\s*gem\s+["']([^"']+)["']/, "ruby"],
        [/import[^"']*["'][^"']*packages\/([A-Za-z0-9_-]+)\//, "path"],
    ];
    for (const r of repos) {
        for (const rel of r.sources) {
            const abs = join(base, rel);
            let s;
            try {
                s = readFileSync(abs, "utf8");
            } catch {
                continue;
            }
            if (s.length > 400000) continue;
            const lines = s.split("\n").slice(0, 4000);
            for (let i = 0; i < lines.length; i++) {
                const line = lines[i];
                for (const [re, lang0] of PATTERNS) {
                    const m = line.match(re);
                    if (!m) continue;
                    const spec = m[1];
                    const root = spec.startsWith("@") ? spec.split("/").slice(0, 2).join("/") : spec.split(/[/.\\]/)[0];
                    push(r.name, root, "import", `${rel}:${i + 1} (${lang0})`);
                }
            }
        }
    }
    const merged = new Map();
    for (const e of edges) {
        const k = `${e.src}->${e.dst}:${e.kind}`;
        const cur = merged.get(k);
        if (cur) cur.hits += 1;
        else merged.set(k, { ...e, hits: 1 });
    }
    return [...merged.values()].sort((a, b) => a.src.localeCompare(b.src) || a.dst.localeCompare(b.dst) || a.kind.localeCompare(b.kind));
}

function clustersOf(repos, edges) {
    const parent = new Map(repos.map((r) => [r.name, r.name]));
    const find = (x) => {
        while (parent.get(x) !== x) {
            parent.set(x, parent.get(parent.get(x)));
            x = parent.get(x);
        }
        return x;
    };
    const union = (a, b) => {
        const ra = find(a);
        const rb = find(b);
        if (ra !== rb) parent.set(ra, rb);
    };
    for (const e of edges) union(e.src, e.dst);
    const groups = new Map();
    for (const r of repos) {
        const root = find(r.name);
        if (!groups.has(root)) groups.set(root, []);
        groups.get(root).push(r.name);
    }
    const out = [...groups.values()].map((m) => m.sort()).sort((a, b) => b.length - a.length || a[0].localeCompare(b[0]));
    return out.map((members, i) => ({ id: `C${i + 1}`, members }));
}

function groupsOf(base, repos, clusters) {
    const groups = [];
    let gid = 0;
    for (const c of clusters) {
        for (const rname of c.members) {
            const r = repos.find((x) => x.name === rname);
            if (!r) continue;
            const buckets = new Map();
            const repoBase = basename(r.path);
            for (const rel of r.sources) {
                const parts = rel.split("/");
                const at = parts.indexOf(repoBase);
                const local = at >= 0 ? parts.slice(at + 1) : parts;
                // The surface is repository-relative so a ledger row that cites either
                // `targets/<repo>/<dir>` or the repository's own `<dir>` resolves to it.
                const surface = [repoBase, ...local.slice(0, local.length > 1 ? 2 : 1)].join("/");
                if (!buckets.has(surface)) buckets.set(surface, []);
                buckets.get(surface).push(rel);
            }
            for (const [surface, files] of [...buckets.entries()].sort((a, b) => b[1].length - a[1].length)) {
                const langs = {};
                for (const f of files) {
                    const l = LANG[extname(f)];
                    if (l) langs[l] = (langs[l] ?? 0) + 1;
                }
                const inst = [];
                if (langs.solidity) inst.push("execution", "window", "invariant");
                if (langs.rust || langs.go) inst.push("execution", "differential");
                if (langs.typescript || langs.javascript || langs.tsx) inst.push("differential", "quote", "window");
                if (langs.move || langs.cairo || langs.vyper || langs.sway) inst.push("execution", "invariant");
                gid += 1;
                // A test, mock, fixture, script or docs directory is context for a proof, never the
                // audit surface: it is grouped so it stays visible, but it is not handed to an arm first.
                const CONTEXT = new Set(["test", "tests", "spec", "specs", "mock", "mocks", "fixture", "fixtures", "example", "examples", "script", "scripts", "docs", "doc", "deploy", "deployments", "bench", "benches", "samples"]);
                const context = surface.split("/").some((seg) => CONTEXT.has(seg.toLowerCase()));
                groups.push({
                    id: `G${gid}`,
                    kind: context ? "context" : "file-group",
                    cluster: c.id,
                    repo: r.name,
                    surface,
                    files,
                    languages: langs,
                    instruments: [...new Set(inst)],
                });
            }
        }
    }
    return groups;
}

function orderOf(repos, edges, clusters) {
    const depth = new Map(repos.map((r) => [r.name, 0]));
    for (let i = 0; i < repos.length; i++) {
        let changed = false;
        for (const e of edges) {
            if (depth.get(e.dst) < depth.get(e.src) + 1) {
                depth.set(e.dst, depth.get(e.src) + 1);
                changed = true;
            }
        }
        if (!changed) break;
    }
    const clusterOrder = new Map(clusters.map((c, i) => [c.id, i]));
    return depth;
}

function writeAll(base, outDir, repos, edges, clusters, groups) {
    mkdirSync(outDir, { recursive: true });
    atomicWrite(
        join(outDir, "REPO-GRAPH.json"),
        JSON.stringify({ root: base, repositories: repos.map(({ sources, ...r }) => r), edges, clusters }, null, 2)
    );
    const tsv = ["src\tdst\tkind\thits\tevidence", ...edges.map((e) => `${e.src}\t${e.dst}\t${e.kind}\t${e.hits}\t${e.evidence}`)].join("\n");
    atomicWrite(join(outDir, "REPO-GRAPH.tsv"), tsv + "\n");
    const gtsv = [
        ["group_id", "kind", "cluster", "repo", "surface", "files", "languages", "order", "instruments"].join("\t"),
        ...groups.map((g) => [g.id, g.kind, g.cluster, g.repo, g.surface, g.files.length, Object.keys(g.languages).sort().join(","), g.order ?? 0, g.instruments.join(",")].join("\t")),
    ].join("\n");
    atomicWrite(join(outDir, "GROUPS.tsv"), gtsv + "\n");
    const md = [
        "# Repository graph",
        "",
        `Repositories: ${repos.length}. Cross-repository edges: ${edges.length}. Clusters: ${clusters.length}. File groups: ${groups.length}.`,
        "",
        "## Clusters (who consumes whom)",
        "",
        "| cluster | members | order |",
        "|---|---|---|",
        ...clusters.map((c) => `| ${c.id} | ${c.members.join(", ")} | ${c.members.map((m) => m).join(" → ")} |`),
        "",
        "## Cross-repository edges",
        "",
        "| src | dst | kind | hits | evidence |",
        "|---|---|---|---|---|",
        ...edges.slice(0, 120).map((e) => `| ${e.src} | ${e.dst} | ${e.kind} | ${e.hits} | ${e.evidence} |`),
        "",
        "## File groups (one arm owns one group)",
        "",
        "| group | cluster | repo | surface | files | languages | instruments |",
        "|---|---|---|---|---|---|---|",
        ...groups.map((g) => `| ${g.id} | ${g.cluster} | ${g.repo} | ${g.surface} | ${g.files.length} | ${Object.keys(g.languages).sort().join(",")} | ${g.instruments.join(",")} |`),
        "",
        "## The loop",
        "",
        "1. `group_status` shows covered and uncovered groups; a group is covered when a ledger row's",
        "   surface falls inside it.",
        "2. `group_next` returns the first uncovered group in cluster order with its files.",
        "3. One arm owns one group (`team_register files=<group> mode=<instrument from the row>`),",
        "   reads through the eyes (`codebook_find`, `slice_packet`, `axiom_report`), and writes rows",
        "   whose `surface` stays inside the group.",
        "4. The Lead merges the per-arm files with `merge_coverage.py` and asks `group_next` again.",
        "5. A seam between two groups is a unit of its own: the edge row in `REPO-GRAPH.tsv` names the",
        "   two sides, so a window or a unit/scale mismatch across the boundary is a row with both",
        "   surfaces, not a guess.",
    ].join("\n");
    atomicWrite(join(outDir, "REPO-GROUPS.md"), md + "\n");
    return { tsv, gtsv, md };
}

export async function apply(ctxEnv, config) {
    const base = config?.root ?? "/root/SMART_CONTRACT_AUDIT";
    const out = { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] };
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));

    add({
        name: "repo_graph",
        description:
            "Group a multi-repository target before any file is read for a finding: discover every repository under " +
            "the target root, extract the cross-repository edges (manifest dependency, path dependency, import, " +
            "package-name reference) with file:line evidence, cluster repositories by those edges, then split every " +
            "cluster into file groups (repo + package directory) and write REPO-GRAPH.{json,tsv}, GROUPS.tsv and " +
            "REPO-GROUPS.md. Deterministic: no model, no network, no corpus.",
        parameters: {
            source: { type: "string", description: "Target root that holds the repositories, e.g. targets. Default targets.", },
            out: { type: "string", description: "Run directory that receives the graph, e.g. audits/<run>. Default audits/<last segment of source>.", },
            max_depth: { type: "string", description: "Repository search depth under the root (default 1: each direct child is a candidate)." },
            repos: { type: "string", description: "Comma-separated repository paths to keep (default: every repository under source), so one run graphs only its own roots." },
        },
        output: out,
        async execute(args) {
            const srcRel = String(args?.source ?? "targets").replace(/^\/+/, "").replace(/\/+$/, "");
            const srcAbs = join(base, srcRel);
            if (!existsSync(srcAbs)) return `repo_graph: REFUSED — source does not exist: ${srcRel}`;
            const outRel = String(args?.out ?? `audits/${basename(srcRel)}`);
            const outAbs = join(base, outRel);
            const reposAll = discoverRepos(srcAbs, base);
            if (reposAll.length === 0) return `repo_graph: REFUSED — no repository marker under ${srcRel} (looked for .git, package.json, Cargo.toml, go.mod, Move.toml, foundry.toml, hardhat.config.*).`;
            // A round audits a RUN, not the whole workspace: `repos=` keeps only the repositories
            // whose path matches a listed prefix, so group coverage is measured against the surface
            // the round's ledger can actually carry.
            const only = String(args?.repos ?? "").split(",").map((x) => x.trim()).filter(Boolean);
            const repos = only.length === 0 ? reposAll : reposAll.filter((r) => only.some((p) => r.path === p || r.path.startsWith(`${p}/`) || r.path.endsWith(`/${p}`)));
            if (repos.length === 0) return `repo_graph: REFUSED — repos=${only.join(",")} matches none of ${reposAll.map((r) => r.path).join(", ")}`;
            const edges = edgesOf(base, repos);
            const clusters = clustersOf(repos, edges);
            const groups = groupsOf(base, repos, clusters);
            writeAll(base, outAbs, repos, edges, clusters, groups);
            const crossRepo = edges.filter((e) => e.src !== e.dst).length;
            return cap(
                `repo_graph: ${srcRel} → ${outRel}
repositories=${repos.length} edges=${edges.length} cross_repo_edges=${crossRepo} clusters=${clusters.length} groups=${groups.length}
${repos.map((r) => `  repo ${r.name} path=${r.path} files=${r.files} langs=${Object.entries(r.langs).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k}:${v}`).join(",")} deps=${r.deps.length}`).join("\n")}
${clusters.map((c) => `  cluster ${c.id}: ${c.members.join(" + ")}`).join("\n")}
wrote ${outRel}/REPO-GRAPH.json ${outRel}/REPO-GRAPH.tsv ${outRel}/GROUPS.tsv ${outRel}/REPO-GROUPS.md
next: group_status --run ${outRel}`
            );
        },
    });

    const groupFiles = (outAbs) => rows(join(outAbs, "GROUPS.tsv")).slice(1).map((c) => ({
        id: c[0], kind: c[1] ?? "file-group", cluster: c[2], repo: c[3], surface: c[4], files: Number(c[5]), instruments: String(c[8] ?? "").split(",").filter(Boolean),
    }));
    // A ledger surface may be written from the workspace (`targets/<repo>/<dir>/…`), from the
    // repository root (`<dir>/…`), or as a bare file. The group surface is repository-relative,
    // so each side is reduced to its stable tail before the comparison.
    const tails = (p) => {
        const parts = norm(p).split("/").filter(Boolean);
        const out2 = [];
        for (let i = 0; i < Math.min(3, parts.length); i++) out2.push(parts.slice(i).join("/"));
        return out2;
    };
    const coveredBy = (rowSurface, groupSurface) => {
        const a = tails(rowSurface);
        const b = tails(groupSurface);
        return a.some((x) => b.some((y) => x === y || x.startsWith(`${y}/`) || y.startsWith(`${x}/`)));
    };

    add({
        name: "group_status",
        description:
            "Report the repository groups of a run and which ones carry a ledger row. A group counts covered when a row's " +
            "surface falls inside the group's surface. Reads GROUPS.tsv plus COVERAGE.tsv (or --ledger).",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            ledger: { type: "string", description: "Row file to count coverage against. Default <run>/COVERAGE.tsv." },
        },
        output: out,
        async execute(args) {
            const outAbs = join(base, String(args?.run ?? ""));
            const gs = groupFiles(outAbs);
            if (gs.length === 0) return `group_status: REFUSED — no GROUPS.tsv under ${args?.run} (run repo_graph first).`;
            const lp = args?.ledger ? join(base, String(args.ledger)) : join(outAbs, "COVERAGE.tsv");
            const ledgerRows = rows(lp);
            const header = ledgerRows[0] ?? [];
            const si = header.indexOf("surface");
            const covered = new Set();
            if (si >= 0) {
                for (const r of ledgerRows.slice(1)) {
                    const s = norm(r[si] ?? "");
                    for (const g of gs) {
                        if (coveredBy(r[si] ?? "", g.surface)) covered.add(g.id);
                    }
                }
            }
            const open = gs.filter((g) => !covered.has(g.id));
            return cap(
                `group_status: ${args?.run} groups=${gs.length} covered=${covered.size} uncovered=${open.length} ledger=${args?.ledger ?? `${args?.run}/COVERAGE.tsv`} rows=${Math.max(0, ledgerRows.length - 1)}
` +
                    gs.map((g) => `  ${g.id} cluster=${g.cluster} repo=${g.repo} surface=${g.surface} files=${g.files} ${covered.has(g.id) ? "covered" : "OPEN"} instruments=${g.instruments.join(",")}`).join("\n") +
                    (open.length ? `\nnext: group_next --run ${args?.run}` : `\nnote: every group carries a row; the next unit is a SEAM between two clusters (REPO-GRAPH.tsv), not a file.`)
            );
        },
    });

    add({
        name: "group_next",
        description:
            "Return the first uncovered repository group in cluster order, with the files an arm owns and the instruments " +
            "that fit its languages. The loop driver of a multi-repository round: call it after every merge.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            ledger: { type: "string", description: "Row file to count coverage against. Default <run>/COVERAGE.tsv." },
            limit: { type: "string", description: "Maximum files to list (default 40)." },
        },
        output: out,
        async execute(args) {
            const outAbs = join(base, String(args?.run ?? ""));
            const gs = groupFiles(outAbs);
            if (gs.length === 0) return `group_next: REFUSED — no GROUPS.tsv under ${args?.run} (run repo_graph first).`;
            const lp = args?.ledger ? join(base, String(args.ledger)) : join(outAbs, "COVERAGE.tsv");
            const ledgerRows = rows(lp);
            const header = ledgerRows[0] ?? [];
            const si = header.indexOf("surface");
            const covered = new Set();
            if (si >= 0) {
                for (const r of ledgerRows.slice(1)) {
                    const s = norm(r[si] ?? "");
                    for (const g of gs) {
                        if (coveredBy(r[si] ?? "", g.surface)) covered.add(g.id);
                    }
                }
            }
            const next = gs.find((g) => !covered.has(g.id) && g.kind !== "context") ?? gs.find((g) => !covered.has(g.id));
            if (!next) {
                const crosses = rows(join(outAbs, "REPO-GRAPH.tsv")).slice(1).filter((r) => r[2] !== "import" || Number(r[3]) > 1).slice(0, 20);
                return cap(`group_next: every file group carries a row. Next direction is a seam, not a file:\n` + crosses.map((c) => `  seam ${c[0]} -> ${c[1]} (${c[2]}, hits=${c[3]}) at ${c[4]}`).join("\n"));
            }
            const lim = Math.max(1, Number(args?.limit ?? 40) || 40);
            return cap(
                `group_next: ${args?.run} -> ${next.id}
cluster=${next.cluster} repo=${next.repo} surface=${next.surface} files=${next.files} instruments=${next.instruments.join(",")}
register: team_register run=<run> agent=<arm> lane=${next.surface.replace(/\//g, "-")} mode=${next.instruments[0] ?? "execution"} files=${next.surface}
read: codebook_find / slice_packet / axiom_report on this surface before any hypothesis
open groups: ${(() => {
                    const open = gs.filter((g) => !covered.has(g.id));
                    const shown = open.slice(0, lim).map((g) => g.id).join(" ");
                    return open.length > lim ? `${shown} … +${open.length - lim} more (raise limit= to list them)` : shown;
                })()}`
            );
        },
    });
}
