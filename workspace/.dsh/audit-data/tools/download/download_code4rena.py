#!/usr/bin/env python3
"""Download every Code4rena contest that still has a GitHub findings repo.

351 of the 412 indexed contests point at github.com/code-423n4/<name>-findings;
the remaining 59 live only on code4rena.com and need a separate HTML path.

Each contest is pulled as one codeload tarball (no API token, no 60 req/hr
GitHub-API ceiling). Inside, the consolidated report.md is the primary target
because it carries every finding with its severity; per-warden submission
files are kept only when no consolidated report exists.

Resumable: a contest already present on disk with content is skipped, so an
interrupted run can simply be re-launched.
"""
import gzip
import io
import json
import re
import shutil
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

RAW = Path("_raw/c4")
INDEX = Path("_raw/c4_reports.jsonl")
UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
MAX_TARBALL = 120 * 1024 * 1024

# Paths that hold exploit code, test harnesses or bot output rather than the
# written finding. They bloat the corpus and confuse full-text search.
SKIP = re.compile(r"(^|/)(tests?|poc|bot-tests?|node_modules|scripts?|\.github|"
                  r"lib|contracts?|src|audit-data|deployments?|forks?)(/|$)", re.I)
SEV = re.compile(r"\b(critical|high|medium|low|gas|qa|informational)\b", re.I)
SEV_KEY = {"critical": "critical", "high": "high", "medium": "medium",
           "low": "low", "gas": "gas", "qa": "qa", "informational": "informational"}


def fetch(url, timeout=180):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def tarball(repo, branch):
    return fetch(f"https://codeload.github.com/code-423n4/{repo}/tar.gz/refs/heads/{branch}")


def extract(blob, slug):
    """Return {relative_path: text} for markdown worth keeping."""
    out = {}
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(blob)), mode="r:") as tf:
        for m in tf.getmembers():
            if not m.isfile() or not m.name.endswith(".md") or not m.isreg():
                continue
            rel = m.name.split("/", 1)[-1]
            if SKIP.search(rel):
                continue
            if m.size > 2_000_000:
                continue
            fh = tf.extractfile(m)
            if fh is None:
                continue
            out[rel] = fh.read().decode("utf-8", "replace")
    return out


def main():
    only = set(sys.argv[1:])
    rows = [json.loads(l) for l in INDEX.read_text(encoding="utf-8").splitlines() if l.strip()]
    targets = []
    repaired = []
    for r in rows:
        f = r.get("findings") or ""
        # Some entries append /issues or /tree/<branch> to the repo URL, so the
        # last path segment is NOT the repo name. One entry even carries the
        # URL twice (".../code-423n4/https://github.com/code-423n4/<repo>"), so
        # take the LAST org-anchored segment rather than the first.
        hits = re.findall(r"github\.com/code-423n4/([^/?#\s]+)", f)
        if not hits:
            continue
        repo = hits[-1].strip(". ")
        if len(hits) > 1:
            repaired.append((r["slug"], f,
                             f"https://github.com/code-423n4/{repo}"))
            r = dict(r, findings=f"https://github.com/code-423n4/{repo}")
        # Try the name as given, then with the conventional -findings suffix.
        cands = [repo] if repo.lower().endswith("-findings") else [repo, repo + "-findings"]
        targets.append((r["slug"], cands, r))
    if repaired:
        print(f"URL indeks diperbaiki: {len(repaired)}")
        for slug, bad, good in repaired:
            print(f"  {slug}\n    rusak : {bad}\n    benar : {good}")
    if only:
        targets = [t for t in targets if t[0] in only]

    # Integrity guard: the repo name must belong to the contest. Without this,
    # a mismatch is silent -- proven by the first run, where an unpack bug left
    # `cands` leaking from the build loop so all 349 contests downloaded the
    # same putty tarball and reported "0 failures".
    mismatched = [s for s, cd, _ in targets
                  if cd and all(s.lower() not in x.lower() for x in cd)]
    if mismatched:
        print(f"ABORT: {len(mismatched)} kontes punya kandidat repo yang tidak "
              f"mengandung slugnya; contoh: {mismatched[:5]}")
        return 2

    RAW.mkdir(parents=True, exist_ok=True)
    ok = fail = skipped = 0
    total_md = total_chars = 0
    sev_totals = {}
    failures = []
    seen_repo = {}

    for i, (slug, cands, meta) in enumerate(targets, 1):
        dest = RAW / slug
        marker = dest / "_done.json"
        if marker.exists() and not only:
            skipped += 1
            continue

        blob = None
        branch_used = None
        repo_used = None
        for repo_name in cands:
            for branch in ("main", "master"):
                try:
                    blob = tarball(repo_name, branch)
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        continue
                    failures.append((slug, f"HTTP {e.code}"))
                    break
                except Exception as e:
                    failures.append((slug, str(e)[:60]))
                    break
                if blob is not None:
                    repo_used, branch_used = repo_name, branch
                    break
            if blob is not None:
                break
        if blob is None:
            failures.append((slug, "404 semua kandidat: " + ",".join(cands)))
            fail += 1
            continue
        if len(blob) > MAX_TARBALL:
            failures.append((slug, f"tarball too large {len(blob)}"))
            fail += 1
            continue

        # A repo may only ever back one contest. Two slugs resolving to the
        # same repo means the mapping is wrong, and continuing would silently
        # replicate one report across the corpus.
        prev = seen_repo.get(repo_used)
        if prev is not None and prev != slug:
            failures.append((slug, f"repo {repo_used} sudah dipakai {prev}"))
            fail += 1
            continue
        seen_repo[repo_used] = slug

        try:
            files = extract(blob, slug)
        except Exception as e:
            failures.append((slug, f"extract {str(e)[:50]}"))
            fail += 1
            continue
        if not files:
            failures.append((slug, "no markdown"))
            fail += 1
            continue

        # An early-era report.md is only YAML frontmatter pointing at a PDF
        # (432 bytes for 2021-02-slingshot); the real findings live in each
        # warden's submission file. So never let a stub report.md shadow them:
        # keep every markdown file, and drop report.md only when it is a stub
        # and richer files exist alongside it.
        report_only = {p: t for p, t in files.items()
                       if re.match(r"(^|/)report[^/]*\.md$", p, re.I)}
        others = {p: t for p, t in files.items() if p not in report_only}
        if others and all(len(t) < 1200 for t in report_only.values()):
            chosen = others
        else:
            chosen = files

        dest.mkdir(parents=True, exist_ok=True)
        chars = 0
        sev = {}
        for p, text in chosen.items():
            safe = re.sub(r"[^A-Za-z0-9._-]+", "_", p)
            (dest / safe).write_text(text, encoding="utf-8")
            chars += len(text)
            for m in SEV.findall(text.lower()):
                k = SEV_KEY.get(m, m)
                sev[k] = sev.get(k, 0) + 1

        marker.write_text(json.dumps({
            "slug": slug, "title": meta.get("title"), "date": meta.get("date"),
            "sponsor": meta.get("sponsor"), "repo": f"code-423n4/{repo_used}",
            "branch": branch_used,
            "tarball": f"https://codeload.github.com/code-423n4/{repo_used}"
                       f"/tar.gz/refs/heads/{branch_used}",
            "source_url": meta.get("findings"),
            "files": len(chosen), "chars": chars, "severity": sev,
        }, ensure_ascii=False), encoding="utf-8")

        ok += 1
        total_md += len(chosen)
        total_chars += chars
        for k, v in sev.items():
            sev_totals[k] = sev_totals.get(k, 0) + v
        if ok % 25 == 0:
            print(f"  [{i}/{len(targets)}] {ok} kontes, {total_chars:,} char, "
                  f"{fail} gagal", flush=True)

    Path("_raw/c4_failures.json").write_text(
        json.dumps(failures, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nkontes sukses : {ok}")
    print(f"dilewati (sudah ada): {skipped}")
    print(f"gagal         : {fail}  -> _raw/c4_failures.json")
    print(f"file .md      : {total_md:,}")
    print(f"total char    : {total_chars:,}")
    print("severitas (kemunculan kata):",
          {k: v for k, v in sorted(sev_totals.items(), key=lambda x: -x[1])})
    return 0


if __name__ == "__main__":
    sys.exit(main())
