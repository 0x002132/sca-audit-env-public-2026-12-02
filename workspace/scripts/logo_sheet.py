#!/usr/bin/env python3
"""logo_sheet — render a sheet of generated marks (120, one per variant).

Ten families x twelve variants. Each mark is drawn from primitives (rings,
polygons, arcs, bars) with the variant index as the only parameter, so the sheet
is reproducible and owns no third-party artwork.

  build   write logos/sheet.html and logos/<name>.svg
  check   count marks, families and duplicates; fail under 100
  list    print name and family
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "logos"
FAMILIES = ("ring", "hex", "shield", "chevron", "grid", "orbit", "shard", "wave", "key", "stack")
PER = 12
SIZE = 64


def hue(family: str, v: int) -> str:
    base = FAMILIES.index(family) * 36
    return f"hsl({(base + v * 8) % 360} 74% 45%)"


def ring(v: int, c: str) -> str:
    r = 10 + v * 1.4
    dash = f' stroke-dasharray="{2 + v} {5 + v * 1.5}"' if v % 3 else ""
    return (f'<circle cx="32" cy="32" r="{r:.1f}" fill="none" stroke="{c}" stroke-width="3"{dash}/>'
            f'<circle cx="32" cy="32" r="{r * 0.55:.1f}" fill="none" stroke="{c}" stroke-width="1.4" opacity=".55"/>'
            + "".join(f'<circle cx="{32 + r * math.cos(a):.1f}" cy="{32 + r * math.sin(a):.1f}" r="2.4" fill="{c}"/>'
                      for a in [i * 2 * math.pi / (3 + v) for i in range(3 + v)]))


def hexa(v: int, c: str) -> str:
    n = 3 + v % 4
    pts = " ".join(f"{32 + 22 * math.cos(2 * math.pi * i / n - math.pi / 2):.1f},"
                   f"{32 + 22 * math.sin(2 * math.pi * i / n - math.pi / 2):.1f}" for i in range(n))
    return (f'<g transform="rotate({v * 9} 32 32)"><polygon points="{pts}" fill="none" stroke="{c}" stroke-width="3"/>'
            f'<circle cx="32" cy="32" r="{4 + v % 5}" fill="{c}"/></g>')


def shield(v: int, c: str) -> str:
    cut = 14 + v
    return (f'<path d="M32 8 L54 18 L54 34 Q54 52 32 58 Q10 52 10 34 L10 18 Z" fill="none" stroke="{c}" stroke-width="3"/>'
            f'<path d="M32 {cut} L32 {58 - v}" stroke="{c}" stroke-width="{2 + v % 3}"/>'
            f'<path d="M{18 + v % 6} 32 L46 32" stroke="{c}" stroke-width="2"/>')


def chevron(v: int, c: str) -> str:
    step = 8 + v
    return "".join(f'<path d="M{8 + i * 3} {48 - i * step // 3} L32 {20 + i * 2} L{56 - i * 3} {48 - i * step // 3}"'
                   f' fill="none" stroke="{c}" stroke-width="2.4" opacity="{1 - i * 0.12:.2f}"/>'
                   for i in range(1 + v % 4))


def grid(v: int, c: str) -> str:
    n = 2 + v % 4
    out = []
    for i in range(n):
        for j in range(n):
            if (i + j + v) % 3:
                out.append(f'<rect x="{10 + i * (44 / n):.1f}" y="{10 + j * (44 / n):.1f}" '
                           f'width="{44 / n - 3:.1f}" height="{44 / n - 3:.1f}" fill="{c}" rx="1.5"/>')
    return "".join(out)


def orbit(v: int, c: str) -> str:
    tilt = v * 9
    return "".join(f'<ellipse cx="32" cy="32" rx="{22 - i * 3}" ry="{9 + i * 2}" fill="none" '
                   f'stroke="{c}" stroke-width="2" transform="rotate({tilt + i * 18} 32 32)"/>'
                   for i in range(1 + v % 3)) + f'<circle cx="32" cy="32" r="{3 + v % 4}" fill="{c}"/>'


def shard(v: int, c: str) -> str:
    return "".join(f'<path d="M32 32 L{32 + (12 + v) * math.cos(a):.1f} {32 + (12 + v) * math.sin(a):.1f} '
                   f'L{32 + (22 + v % 6) * math.cos(a + 0.4):.1f} {32 + (22 + v % 6) * math.sin(a + 0.4):.1f} Z" fill="{c}"/>'
                   for a in [i * 2 * math.pi / (3 + v % 5) for i in range(3 + v % 5)])


def wave(v: int, c: str) -> str:
    amp = 4 + v % 8
    return "".join(f'<path d="M6 {20 + i * 6} Q19 {20 + i * 6 - amp} 32 {20 + i * 6} T58 {20 + i * 6}" '
                   f'fill="none" stroke="{c}" stroke-width="2.2"/>' for i in range(1 + v % 3))


def keymark(v: int, c: str) -> str:
    r = 8 + v % 6
    return (f'<circle cx="24" cy="24" r="{r}" fill="none" stroke="{c}" stroke-width="3"/>'
            f'<path d="M{24 + r * 0.7:.1f} {24 + r * 0.7:.1f} L54 54" stroke="{c}" stroke-width="3"/>'
            + "".join(f'<path d="M{44 - i * 5} {44 - i * 5} L{50 - i * 5} {50 - i * 5}" stroke="{c}" stroke-width="2.4"/>'
                      for i in range(1 + v % 3)))


def stackm(v: int, c: str) -> str:
    n = 2 + v % 4
    return "".join(f'<rect x="{14 + i * 3}" y="{44 - i * 7}" width="{36 - i * 6}" height="5" rx="2.5" '
                   f'fill="{c}" opacity="{1 - i * 0.15:.2f}"/>' for i in range(n))


DRAW = {"ring": ring, "hex": hexa, "shield": shield, "chevron": chevron, "grid": grid,
        "orbit": orbit, "shard": shard, "wave": wave, "key": keymark, "stack": stackm}


def marks() -> list[tuple[str, str, str]]:
    out = []
    for fam in FAMILIES:
        for v in range(1, PER + 1):
            out.append((f"{fam}-{v:02d}", fam, DRAW[fam](v, hue(fam, v))))
    return out


def cmd_build() -> int:
    OUT.mkdir(exist_ok=True)
    cards = []
    for name, fam, body in marks():
        (OUT / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" width="{SIZE}" height="{SIZE}">{body}</svg>\n')
        cards.append(f'<div class="card" data-name="{name}" data-family="{fam}">'
                     f'<svg viewBox="0 0 {SIZE} {SIZE}" class="mark">{body}</svg>'
                     f'<span class="nm">{name}</span><span class="fm">{fam}</span></div>')
    html = f"""<!doctype html><meta charset="utf-8"><title>mark sheet · {len(cards)} marks</title>
<style>
:root{{--paper:#f5f5f5;--ink:#2d3142;--muted:#5a6580;--rule:rgba(45,49,66,.14)}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--paper);color:var(--ink);font:14px/1.5 "Geist",-apple-system,Segoe UI,sans-serif}}
header{{padding:28px 32px 12px;border-bottom:1px solid var(--rule)}}
h1{{margin:0;font:400 30px/1.2 "Instrument Serif",Georgia,serif}}
p.sub{{margin:6px 0 0;color:var(--muted);font:12px/1.4 "Geist Mono",ui-monospace,monospace}}
input{{margin-top:14px;width:280px;padding:7px 10px;border:1px solid var(--rule);background:#fff;border-radius:3px;font:12px "Geist Mono",ui-monospace,monospace}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:14px;padding:22px 32px 48px}}
.card{{background:#fff;border:1px solid var(--rule);border-radius:4px;padding:10px 8px 8px;display:flex;flex-direction:column;align-items:center;gap:6px}}
.card:hover{{outline:1px solid var(--ink)}}
.mark{{width:56px;height:56px}}
.nm{{font:11px/1.2 "Geist Mono",ui-monospace,monospace;color:var(--ink)}}
.fm{{font:10px/1 "Geist Mono",ui-monospace,monospace;color:var(--muted)}}
.hide{{display:none}}
</style>
<header><h1>{len(cards)} generated marks</h1>
<p class="sub">{len(FAMILIES)} families × {PER} variants · SVG · reproducible from the variant index</p>
<input id="q" placeholder="filter by name or family" autocomplete="off"></header>
<main id="grid">{''.join(cards)}</main>
<script>
const q=document.getElementById('q'),cards=[...document.querySelectorAll('.card')];
q.addEventListener('input',()=>{{const v=q.value.toLowerCase();
 for(const c of cards){{const hit=(c.dataset.name+' '+c.dataset.family).includes(v);c.classList.toggle('hide',!hit);}}}});
</script>"""
    (OUT / "sheet.html").write_text(html)
    print(f"wrote logos/sheet.html marks={len(cards)} families={len(FAMILIES)}")
    return 0


def cmd_check() -> int:
    ms = marks()
    problems = []
    if len(ms) < 100:
        problems.append(f"marks={len(ms)} < 100")
    names = [m[0] for m in ms]
    if len(names) != len(set(names)):
        problems.append("duplicate names")
    if len({m[1] for m in ms}) != len(FAMILIES):
        problems.append("family count mismatch")
    for name, _f, body in ms:
        if len(body) < 40:
            problems.append(f"{name}: mark too simple")
    for p in problems:
        print(f"FAIL {p}")
    print(f"marks={len(ms)} families={len(FAMILIES)} problems={len(problems)}")
    return 1 if problems else 0


def cmd_list() -> int:
    for name, fam, _b in marks():
        print(f"{name}\t{fam}")
    return 0


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "build"
    if cmd == "build":
        return cmd_build()
    if cmd == "check":
        return cmd_check()
    if cmd == "list":
        return cmd_list()
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
