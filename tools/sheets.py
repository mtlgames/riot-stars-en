"""Contact sheets for the visual QA from the shots of tools/tour.py and tools/cards.py.

python -X utf8 tools/sheets.py TOUR_DIR SHEET_DIR      (TOUR_DIR holds events/, plain/ and cards/)
Dialogue is cropped to the box that was just written and doubled; a tile is named <slot>/<shot>. Cards are cropped to their
box where the set always uses the same one, else whole frames. qa_gate.py takes the folder: one sheet, one verdict.
"""
import re
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import boxcheck
import insert
import tour

ROOT = Path(__file__).resolve().parents[1]
UPPER, LOWER, ALL = (0, 0, 320, 92), (0, 148, 320, 92), (0, 0, 320, 240)
# set -> crop, zoom, columns, rows; not named: whole frames, 3 x 3, doubled
CARDS = {"names": ((5, 5, 115, 140), 2, 5, 5), "terrain": ((160, 150, 160, 90), 2, 4, 5), "victory": (ALL, 2, 2, 3),
         "skill": ((0, 150, 320, 90), 2, 2, 8), "battle_system": (ALL, 2, 2, 3), "help": ((15, 175, 290, 60), 2, 2, 12),
         "heading": ((0, 0, 320, 50), 2, 2, 11), "stages": ((0, 95, 320, 50), 2, 2, 11), "map_places": ((0, 0, 320, 60), 2, 2, 10),
         "places": ((0, 0, 320, 60), 2, 2, 10), "battle_menu": ((30, 170, 260, 60), 2, 2, 8)}


def box_of(slot, lo, hi):
    """the box the text lo..hi went to: the last FC50 / FC51 before its end in its event"""
    e = next((e for e in slot.events if e[1] <= lo < e[2]), None)
    if not e:
        return ALL
    w = slot.words[(e[1] - slot.base) // 2:(hi - slot.base) // 2]
    while w and not 0x2000 <= w[-1] < 0xF000:  # the game may have read on to the next box
        w = w[:-1]
    if any(x in (0xFA10, 0xFA11) and set(w[i + 1:i + 3]) != {0} for i, x in enumerate(w)):  # a box somewhere else
        return ALL
    last = next((x for x in reversed(w) if x in (0xFC50, 0xFC51)), None)
    if last is None:
        return ALL if slot.start(e) == e[1] else LOWER
    return UPPER if last == 0xFC50 else LOWER


def sheet(tiles, path, zoom, cols):
    """tiles = [(name, png, crop)] of one size"""
    w, h = tiles[0][2][2] * zoom, tiles[0][2][3] * zoom + 14
    out = Image.new("RGB", (cols * (w + 6), -(-len(tiles) // cols) * h), (60, 0, 60))
    draw = ImageDraw.Draw(out)
    for i, (name, png, (x, y, cw, ch)) in enumerate(tiles):
        at = i % cols * (w + 6), i // cols * h
        im = Image.open(png).convert("RGB").crop((x, y, x + cw, y + ch)).resize((w, h - 14), Image.NEAREST)
        draw.text((at[0] + 2, at[1] + 1), name, fill=(255, 255, 0))
        out.paste(im, (at[0], at[1] + 14))
    out.save(path)


def pages(tiles, out, prefix, zoom, cols, rows):
    n = cols * rows
    for i in range(0, len(tiles), n):
        sheet(tiles[i:i + n], out / f"{prefix}_{i // n:03d}.png", zoom, cols)


def dialogue(folder, plain):
    all_slots, _ = tour.slots(plain)
    boxes, full = [], []
    full_screen = {e["id"] for e, box in boxcheck.boxes(insert.load_script()) if box == "narration"}  # up to 9 rows
    for d in sorted(folder.iterdir()):
        ids = dict(line.split("\t")[:2] for line in (d / "shots.tsv").read_text(encoding="utf-8").splitlines())
        for log in sorted(d.glob("r*/log.txt"), key=lambda p: int(p.parent.name[1:])):
            for m in re.finditer(r"^SHOT (\S+) (\w+) (\w+)", log.read_text(encoding="utf-8"), re.M):
                png = d / f"{log.parent.name[1:]}_{m[1]}"
                crop = ALL if ids.get(png.name, "").split(" ")[0] in full_screen else box_of(all_slots[d.name], int(m[2], 16), int(m[3], 16))
                (full if crop == ALL else boxes).append((f"{d.name}/{png.stem}", png, crop))
    return boxes, full


def main():
    src, out = (ROOT / a for a in sys.argv[1:3])
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for part in ("events", "plain"):
        boxes, full = dialogue(src / part, part == "plain")
        for slot in sorted({t[0].split("/")[0] for t in boxes}):  # by slot: a fix changes only its own slot's sheets
            pages([t for t in boxes if t[0].startswith(slot + "/")], out, f"{part}_{slot}", 2, 2, 10)
        pages(full, out, f"{part}_full", 2, 2, 3)
    for d in sorted((src / "cards").iterdir()):
        crop, zoom, cols, rows = CARDS.get(d.name, (ALL, 2, 2, 3))
        pages([(p.stem, p, crop) for p in sorted(d.glob("*.png"))], out, f"cards_{d.name}", zoom, cols, rows)
    print(len(list(out.glob("*.png"))), "sheets")


if __name__ == "__main__":
    main()
