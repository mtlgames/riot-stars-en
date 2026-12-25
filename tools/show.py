"""Print script entries: id, bytes, text (ideographic space as _).

python -X utf8 tools/show.py REGEX [MAXLEN]      (regex on id, table or group; text entries only)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rx, cut = re.compile(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 120
for p in sorted((ROOT / "script").rglob("*.json")):
    if p.name == "manifest.json":
        continue
    for e in json.loads(p.read_text(encoding="utf-8")):
        if e["status"] != "data" and (rx.search(e["id"]) or rx.fullmatch(e.get("table") or "-") or rx.fullmatch(e["group"])):
            print(e["id"], e["len"], (e["en"] or e["jp"]).replace("\u3000", "_")[:cut], sep="|")
