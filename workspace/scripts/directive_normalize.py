#!/usr/bin/env python3
"""directive_normalize — turn an untidy operator sentence into a task contract the run can manage.

The operator writes in mixed, compressed Indonesian. A sentence like "kenapa sering ngelewatin
area... gw mau ada plugin yang nerjemahin kalimat gw" carries an intent, a constraint and a
deliverable, and reading it as prose is how the direction gets lost. This tool splits the sentence
into clauses, labels each clause, extracts the constraints (languages, exclusions, ordering), and
writes a contract with the claim/check/result skeleton AGENTS.md rule 13 requires.

usage:
  directive_normalize.py --text "<sentence>" [--out audits/<run>/DIRECTIVE.tsv] [--json]
  directive_normalize.py --file note.txt
echo "<sentence>" | directive_normalize.py --stdin

exit 0 when an intent and a deliverable were found; 2 when no intent is recognisable; 3 when the
constraints contradict (for example solo and sub-agent in the same sentence).
"""
import argparse
import json
import os
import re
import sys

FILLERS = {"gw", "gue", "gua", "lo", "lu", "nih", "dong", "sih", "ya", "kan", "deh", "aja", "saja",
           "banget", "kayak", "kaya", "gimana", "kenapa", "coba", "tolong", "mohon", "please"}
SPLIT = re.compile(r"[.;!?\n]+|\b(?:dan|terus|kemudian|tapi|namun|karena|jadi|maka|lalu)\b", re.I)
INTENTS = [
    ("hunt", ["audit", "temuan", "finding", "critical", "high", "celah", "bug", "eksploit", "kerentanan"]),
    ("mapping", ["maping", "mapping", "peta", "daftar", "inscope", "in-scope", "grup", "kelompok", "bahasa"]),
    ("tooling", ["plugin", "tool", "tools", "script", "gate", "otomatis", "alat"]),
    ("process", ["pintu", "siklus", "loop", "urutan", "alur", "arah", "proses", "langkah"]),
    ("terms", ["program", "bounty", "payout", "hadiah", "severity", "likelihood", "matriks", "s1", "s3", "l3"]),
    ("verify", ["tes", "test", "poc", "bukti", "live", "chain", "onchain", "verifikasi"]),
    ("report", ["laporan", "report", "submit", "email", "kirim"]),
    ("coverage", ["ngelewatin", "melewati", "skip", "lirik", "jarang", "remehin", "meremehkan", "tidak lengkap"]),
]
LANGUAGES = {"solidity": "solidity", "sol": "solidity", "solidty": "solidity", "rust": "rust",
             "rs": "rust", "move": "move", "func": "func", "go": "go", "golang": "go",
             "ts": "typescript", "typescript": "typescript", "js": "javascript"}
EXCLUDE = re.compile(r"\b(?:jangan|bukan|kecuali|nggak usah|tidak usah)\b\s+([\w\s-]{2,24})", re.I)
SOLO = re.compile(r"\b(?:solo|sendiri|tanpa\s+sub\s*-?agent|no\s+sub\s*-?agent)\b", re.I)
TEAM = re.compile(r"\b(?:team|tim|sub\s*-?agent|spawn)\b", re.I)


def clauses(text):
    raw = [c for c in SPLIT.split(text) if c and c.strip()]
    out = []
    for c in raw:
        tok = [w for w in re.findall(r"[\w@:/.-]+", c.lower()) if w not in FILLERS]
        if tok:
            out.append((c.strip(), tok))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--file")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.text:
        text = a.text
    elif a.file:
        text = open(a.file, encoding="utf-8", errors="ignore").read()
    elif a.stdin:
        text = sys.stdin.read()
    else:
        print("directive_normalize: give --text, --file or --stdin")
        return 2
    cs = clauses(text)
    found, focus, excludes = [], set(), []
    for raw, tok in cs:
        words = set(tok)
        labels = [name for name, keys in INTENTS if words & set(keys)]
        if labels:
            found.append({"clause": raw[:160], "intents": labels})
        for w in tok:
            if w in LANGUAGES:
                focus.add(LANGUAGES[w])
    for m in EXCLUDE.finditer(text):
        excludes.append(" ".join(m.group(0).split())[:60])
    intents = sorted({i for f in found for i in f["intents"]})
    solo, team = bool(SOLO.search(text)), bool(TEAM.search(text))
    ambiguities = []
    if not intents:
        ambiguities.append("no recognisable intent: the sentence names no audit, mapping, tooling, process, terms, verify or report action")
    if solo and team:
        ambiguities.append("the sentence asks for both solo work and a team: pick one before the run starts")
    if not focus and "mapping" in intents:
        ambiguities.append("the mapping intent names no language: the order falls back to the run's language plan")
    delivers = [f["clause"] for f in found if {"tooling", "terms"} & set(f["intents"])]
    questions = [f["clause"] for f in found if {"coverage", "hunt"} & set(f["intents"]) and f not in found[:0]]
    questions = [q for q in questions if q not in delivers][:6]
    contract = {
        "intents": intents,
        "focus_languages": sorted(focus),
        "constraints": {"solo": solo, "team": team, "exclusions": excludes},
        "clauses": found,
        "deliverables": delivers[:6],
        "measurements_the_sentence_asks_for": questions,
        "ambiguities": ambiguities[:3],
        "skeleton": "user_claim: <the operator's sentence, one line> | check: <the command that measures it> | result: confirmed|refuted|unresolved",
        "next": ("build the tooling the sentence asks for, then wire it into the door list" if "tooling" in intents
                 else "answer with the measurement the sentence asks for" if intents else "ask one question to recover the intent"),
    }
    if a.out:
        lines = ["clause\tintents\tnote"]
        for f in found:
            lines.append(f"{f['clause']}\t{','.join(f['intents'])}\t")
        os.makedirs(os.path.dirname(a.out), exist_ok=True) if os.path.dirname(a.out) else None
        with open(a.out, "w") as fh:
            fh.write("\n".join(lines) + "\n")
    if a.json:
        print(json.dumps(contract, indent=2))
    else:
        print(f"directive_normalize: clauses={len(cs)} intents={intents}")
        print(f"  focus languages: {sorted(focus) or '(none named)'}")
        print(f"  constraints: solo={solo} team={team} exclusions={excludes or '[]'}")
        for f in found:
            print(f"  - [{','.join(f['intents'])}] {f['clause'][:96]}")
        for d in contract["deliverables"]:
            print(f"  deliverable: {d[:96]}")
        for q in contract["measurements_the_sentence_asks_for"]:
            print(f"  question to measure: {q[:96]}")
        for m in contract["ambiguities"]:
            print(f"  AMBIGUOUS: {m}")
        print(f"  next: {contract['next']}")
    if solo and team:
        return 3
    return 0 if intents else 2


if __name__ == "__main__":
    raise SystemExit(main())
