"""Summarise script/ by text group: strings, longest line in cells (full width = 1), most lines, records' byte size.

python -X utf8 tools/groups.py
"""
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
g = collections.defaultdict(lambda: [collections.Counter(), 0, 0, "", collections.Counter()])
for p in sorted((ROOT / "script").rglob("*.json")):
    if p.name == "manifest.json":
        continue
    for e in json.loads(p.read_text(encoding="utf-8")):
        if e["status"] == "data":
            continue
        s = g[(e["group"], e.get("table") or "")]
        s[0][e["container"].split("/")[-1]] += 1
        s[4][e["len"]] += 1
        for page in e["jp"].split("{page}"):
            lines = [re.sub(r"\{[^}]*\}|\[[^\]]*\]", "", x) for x in page.split("{nl}")]
            s[2] = max(s[2], len(lines))
            for ln in lines:
                if len(ln) > s[1]:
                    s[1], s[3] = len(ln), ln
for (grp, table), (files, w, h, ex, lens) in sorted(g.items()):
    size = f"{next(iter(lens))}B" if len(lens) == 1 else f"max{max(lens)}B"
    print(f"{grp}\t{table}\t{dict(files)}\tw{w}\th{h}\t{size}\t{ex[:30]}")
