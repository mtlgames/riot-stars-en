"""Who says each line. [FC][B0] <index> <side> puts a portrait in the top (0) or bottom (1) box, {top}/{bot} picks the box.
The index is into the scene's portrait list: town scenes load it with [FB][00] <portrait> <index>, battles use the
stage's list in KOUSEI.EXE (docs/stage_faces.tsv). Portrait = image number in IMDATA/FACE.PXL.

python -X utf8 tools/speakers.py            every portrait: name (docs/faces.tsv), distinct lines, samples
python -X utf8 tools/speakers.py FACE       every line of one portrait (hex)
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACES = ROOT / "docs/faces.tsv"
CODE = re.compile(r"\[FC\]\[B0\]\[(..)\]\[(..)\]\[00\]\[(..)\]|\{(top|bot)\}|\[FB\]\[00\]\[(..)\]\[(..)\]\[(..)\]\[(..)\]|(\{sep\})")


def rows(path):
    return [r.split("\t") for r in path.read_text(encoding="utf-8").splitlines() if r and not r.startswith("#")]


def names():
    """portrait -> name, from docs/faces.tsv (hex portrait, name, sex, notes)."""
    return {int(r[0], 16): r[1] for r in rows(FACES)} if FACES.exists() else {}


def stage_faces():
    return {int(r[0]): [int(x, 16) for x in r[1].split()] for r in rows(ROOT / "docs/stage_faces.tsv")}


def faces(entries, battle):
    """entry id -> portrait for one script file; None when the box has none."""
    stage = dict(enumerate(stage_faces().get(entries[0]["slot"], []))) if battle else {}
    side, shown, out, loaded = "bot", {}, {}, dict(stage)
    for e in entries:
        if e["status"] != "data":
            out[e["id"]] = shown.get(side)
        for hi, lo, at, box, a, b, c, d, sep in CODE.findall(e["jp"]):
            if box:
                side = box
            elif sep:  # a new event starts with no portraits
                side, shown, loaded = "bot", {}, dict(stage)
            elif a:
                loaded[int(c + d, 16)] = int(a + b, 16)
            else:
                shown["bot" if int(at, 16) else "top"] = loaded.get(int(hi + lo, 16))
    return out


def files():
    for d in ("script", "hexmap"):
        for p in sorted((ROOT / "script" / d).glob("*.json")):
            yield d == "hexmap", p, json.loads(p.read_text(encoding="utf-8"))


def main():
    want = int(sys.argv[1], 16) if len(sys.argv) > 1 else None
    lines, known = collections.defaultdict(dict), names()
    for battle, _, es in files():
        who = faces(es, battle)
        for e in es:
            if e["group"] in ("town_dialogue", "battle_dialogue"):
                lines[who[e["id"]]].setdefault(e["jp"], e["id"])
    if want is not None:
        for jp, i in lines[want].items():
            print(i, jp)
        return
    for f, d in sorted(lines.items(), key=lambda x: -1 if x[0] is None else x[0]):
        some = " / ".join(re.sub(r"\{[^}]*\}|\u3000", "", x)[:26] for x in list(d)[:3])
        print("none" if f is None else f"{f:x}", known.get(f, "?"), len(d), some, sep="\t")


if __name__ == "__main__":
    main()
