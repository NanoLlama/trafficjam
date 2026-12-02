"""Build the game: one self-contained HTML file (no external requests).

Usage:  python3 tools/build.py      (from the project root)
Injects data/puzzles.json at __PUZZLES__ and src/gen.js at __GEN__ in src/template.html and writes:
  dist/traffic-jam.html            the game: open it in any browser, or host it anywhere (e.g. GitHub Pages)
  dist/traffic-jam.artifact.html   the same game shaped for publishing as a Claude artifact (the host adds
                                   the <html>/<head>/<body> skeleton and its own safe-area padding)
"""
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
template = (root / "src/template.html").read_text()
puzzles = (root / "data/puzzles.json").read_text().strip()
gen = (root / "src/gen.js").read_text()
gen = gen.replace("if (typeof module !== 'undefined') module.exports = genPuzzle;", "")

for marker in ("__PUZZLES__", "__GEN__"):
    assert template.count(marker) == 1, f"{marker} must appear exactly once in template.html"

out = template.replace("__PUZZLES__", puzzles).replace("__GEN__", gen)
(root / "dist").mkdir(exist_ok=True)
(root / "dist/traffic-jam.html").write_text(out)
print(f"wrote dist/traffic-jam.html ({len(out):,} bytes)")

# Artifact variant: no document skeleton, <title> first, and no double safe-area padding top/bottom.
art = out
art = re.sub(r"<!DOCTYPE html>\s*<html[^>]*>\s*<head>\s*", "", art, count=1)
head_end = art.index("</head>")
head, body = art[:head_end], art[head_end:]
head = re.sub(r'<meta (charset|name="viewport")[^>]*>\s*', "", head)
title = re.search(r"<title>.*?</title>\s*", head).group(0)
head = '<title>Traffic Jam</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n' + head.replace(title, "")
body = re.sub(r"</head>\s*<body>\s*", "", body, count=1)
body = re.sub(r"\s*</body>\s*</html>\s*$", "\n", body)
art = head + body
assert ":root{--sat:env(safe-area-inset-top,0px);--sab:env(safe-area-inset-bottom,0px)}" in art
art = art.replace(":root{--sat:env(safe-area-inset-top,0px);--sab:env(safe-area-inset-bottom,0px)}", ":root{--sat:0px;--sab:0px}")
(root / "dist/traffic-jam.artifact.html").write_text(art)
print(f"wrote dist/traffic-jam.artifact.html ({len(art):,} bytes)")
