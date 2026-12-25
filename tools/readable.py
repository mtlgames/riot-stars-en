"""The Japanese story text for reading: one file per script slot, `id | speaker | text`, each line only the first time.

python -X utf8 tools/readable.py [OUT_DIR]      default work/read
"""
import re
import sys
from pathlib import Path

import batches

out = batches.ROOT / (sys.argv[1] if len(sys.argv) > 1 else "work/read")
out.mkdir(parents=True, exist_ok=True)
for path, _, entries in batches.docs():
    if path.parent.name not in ("script", "hexmap"):
        continue
    rows = []
    for e in entries:
        if batches.box_of(e) in ("town_dialogue", "battle_dialogue", "narration") and batches.entry_key(e) == e["id"]:
            text = re.sub(r"\{page\}", " / ", re.sub(r"\{nl\}|\u3000", "", e["jp"]))
            rows.append(f"{e['id']} | {batches._WHO.get(e['id'], '')} | {text}")
    (out / f"{path.parent.name}_{path.stem[-2:]}.txt").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
print(sum(p.stat().st_size for p in out.glob("*.txt")), "bytes in", out)
