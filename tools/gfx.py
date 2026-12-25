"""Redraw the Japanese drawn as graphics (docs/re/graphics.md). insert.patch_tree calls patch(tree).

python -X utf8 tools/gfx.py              before/after sheets of every row in work/gfx/after/ (reads work/tree, writes no game file)
python -X utf8 tools/gfx.py index        palette indices in each row's rectangle, to pick ink and shadow
Pixels are written as palette indices, so every palette the game uses with a sheet still works.
"""
import collections
import functools
import struct
import sys
from pathlib import Path

from PIL import Image

import font
import gfx_cards
from timsheet import tim_at

ROOT = Path(__file__).resolve().parents[1]
ALL = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
RIGHT = [(1, 0)]
HEDGE = range(16, 30)  # KEIBA palette: a board's text stays behind these
SMALL3 = {" ": "." * 15, "!": ".#..#..#.....#.", "G": "####..#.##.####", "I": "###.#..#..#.###", "P": "####.#####..#..",
          "R": "##.#.###.#.##.#", "S": "####..###..####", "T": "###.#..#..#..#.", "A": ".#.#.#####.##.#", "K": "#.##.###.#.##.#", "O": "####.##.##.####", "D": "##.#.##.##.###.",
          "E": "####..##.#..###", "N": "##.#.##.##.##.#",  # 3x5 letters for the stall signs
          "W": "#..#..#.##.##.#", "w": "#..#..#..#..#..",  # one W, 5 wide: its right leg stands in the next cell
          "g": "####..#.####", "o": "####.##.####", "|": ".#..#.....#.",  # GO! 4 high, clear of the line below
          "e": "##.#..##.#..##."}  # E 2 wide
STALLS = {"TAKO": (0, 3, 7, 11), "ODeN": (0, 4, 8, 11)}  # letter positions: the signs are 14 px wide

# file offsets of every copy of a sheet
MENU = [("IMDATA/INTER.BIN", 0x2F800), ("TACTICS/INICHR.BIN", 0x8800)]
STATUS = [("IMDATA/INTER.BIN", 0x27000), ("TACTICS/INICHR.BIN", 0x11000)]
NAMES = [("IMDATA/INTER.BIN", 0x16000), ("TACTICS/INICHR.BIN", 0)]
BATTLE = [("TACTICS/INICHR.BIN", 0x66000), ("TACTICS/EFFECT.BIN", 0x11000)]
RACE = [("IMDATA/KEIBA.BIN", 0x29800)]
TICKER = [("IMDATA/KEIBA.BIN", 0x148A8)]  # 8 rows of the horses' sheet: raw 8bpp, 256 wide, no TIM header
CARDS = [("IMDATA/TRUMP.BIN", 0x15800)]
# copies, cleared rect (x, y, w, h), fill index (a pair: checkerboard; a dict: old index -> new), text, font, text x y, ink, shadow index,
# shadow offsets. The game puts 総 + ユニット/キャラクター + 数 together from three pieces: now blank + Unit/Member + s.
ROWS = [
    (MENU, (0, 0, 47, 22), 0, "Move", "8x16", (0, 3), 15, 2, RIGHT),
    (MENU, (0, 24, 47, 24), 0, "Army", "8x16", (0, 27), 15, 2, RIGHT),
    (MENU, (0, 48, 48, 22), 0, "System", "8x16", (0, 51), 15, 2, RIGHT),
    (MENU, (72, 0, 32, 17), 0, "s", "8x16", (88, 1), 15, 2, RIGHT),
    (MENU, (72, 17, 40, 16), 0, "Unit", "8x16", (72, 17), 15, 2, RIGHT),
    (MENU, (72, 33, 48, 15), 0, "Member", "8x16", (72, 33), 15, 2, RIGHT),
    (STATUS, (192, 32, 64, 16), 0, "Skills", "8x16", (192, 32), 15, 6, RIGHT),
    # 倍 着 / 枚 払 戻, one 8x8 tile each, used by the race result only; insert.TEXT_CODE says which tile stands where
    (NAMES, (240, 48, 8, 8), 0, "x", "5x8", (241, 48), 15, 1, RIGHT),
    (NAMES, (248, 48, 8, 8), 0, "-", "5x8", (249, 48), 15, 1, RIGHT),
    (NAMES, (232, 240, 8, 8), 0, "", "5x8", (0, 0), 15, 1, RIGHT),
    (NAMES, (240, 240, 8, 8), 0, "ND", "3x5", (240, 241), 15, 1, RIGHT),
    (NAMES, (248, 240, 8, 8), 0, "ST", "3x5", (248, 241), 15, 1, RIGHT),
    (BATTLE, (0, 240, 64, 16), 0, "Surround", "8x16", (0, 240), 15, 1, RIGHT),
    (BATTLE, (64, 240, 112, 16), 0, "Back Attack", "8x16", (76, 240), 15, 1, RIGHT),
    (RACE, (184, 46, 8, 10), (15, 121), "", "5x8", (0, 0), 9, None, ()),
    (RACE, (145, 56, 47, 8), (15, 121), "to race", "5x8", (149, 57), 9, None, ()),
    (TICKER, (45, 0, 66, 8), 0, "to race", "5x8", (49, 0), 9, 15, [(1, 0)]),
    (RACE, (96, 104, 34, 10), {37: 88, 38: 88}, "McQUEEN", "5x8", (96, 104), 37, None, ()),  # fans' boards behind a hedge
    (RACE, (67, 151, 53, 14), {88: 82, 116: 82}, "go|", "3x5", (68, 151), 116, None, ()),
    (RACE, (67, 151, 53, 14), {}, "SNOWwPARADISE", "3x5", (68, 156), 88, None, ()),
    (RACE, (193, 187, 14, 5), 32, "TAKO", "3x5", (193, 187), 98, None, ()),
    (RACE, (209, 187, 14, 5), 32, "ODeN", "3x5", (209, 187), 35, None, ()),
    (CARDS, (94, 199, 156, 16), 13, "Double or nothing?", "8x16", (100, 199), 4, 1, RIGHT),
]


@functools.cache
def glyphs(name):
    return font.read_bdf(ROOT / f"fonts/spleen-{name}.bdf")


def mask(text, name):
    """Set of (x, y) ink pixels of a text at 0, 0."""
    if name == "3x5":
        at = STALLS.get(text, range(0, 4 * len(text), 4))
        return {(x + n % 3, n // 3) for x, c in zip(at, text) for n, b in enumerate(SMALL3[c]) if b == "#"}
    w, h = map(int, name.split("x"))
    return {(i * w + x, y) for i, c in enumerate(text) for y, row in enumerate(glyphs(name)[ord(c)]) for x in range(w)
            if row >> (7 - x) & 1}


class Tim:
    """Pixel access to one indexed TIM inside a bytearray."""

    def __init__(self, data, at):
        if data[at:at + 4] != b"\x10\0\0\0":  # raw pixels (TICKER)
            self.data, self.bpp, self.w, self.h, self.start, self.stride = data, 8, 256, 8, at, 256
            return
        self.data, self.bpp = data, (4, 8)[struct.unpack_from("<I", data, at + 4)[0] & 3]
        pos = at + 8
        pos += struct.unpack_from("<I", data, pos)[0]
        self.w, self.h = struct.unpack_from("<HH", data, pos + 8)
        self.start, self.stride = pos + 12, self.w * 2
        self.w = self.w * 16 // self.bpp

    def get(self, x, y):
        b = self.data[self.start + y * self.stride + x * self.bpp // 8]
        return b if self.bpp == 8 else b >> (x & 1) * 4 & 15

    def put(self, x, y, v):
        o = self.start + y * self.stride + x * self.bpp // 8
        self.data[o] = v if self.bpp == 8 else self.data[o] & (0xF0 >> (x & 1) * 4) | v << (x & 1) * 4


def draw(tim, rect, fill, text, name, at, ink, shade, offsets):
    x0, y0, w, h = rect
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            old = tim.get(x, y)
            tim.put(x, y, fill.get(old, old) if isinstance(fill, dict) else fill[(x + y) & 1] if isinstance(fill, tuple) else fill)
    on = {(x + at[0], y + at[1]) for x, y in mask(text, name)}
    if isinstance(fill, dict):
        on = {p for p in on if tim.get(*p) not in HEDGE}
    under = {(x + dx, y + dy) for x, y in on for dx, dy in offsets} - on
    out = [p for p in on | under if not (x0 <= p[0] < x0 + w and y0 <= p[1] < y0 + h)]
    assert not out, f"{text!r} leaves its rectangle at {out[:3]}"
    for x, y in under:
        tim.put(x, y, shade)
    for x, y in on:
        tim.put(x, y, ink)


def patch(tree):
    files = {}
    for copies, *row in ROWS:
        for name, at in copies:
            if name not in files:
                files[name] = bytearray((tree / name).read_bytes())
            draw(Tim(files[name], at), *row)
    files["IMDATA/IM.BIN"] = bytearray((tree / "IMDATA/IM.BIN").read_bytes())
    gfx_cards.cards(files["IMDATA/IM.BIN"])
    for name, data in files.items():
        (tree / name).write_bytes(data)


def main():
    tree = ROOT / "work/tree"
    seen = {}
    for copies, rect, *_ in ROWS:
        for name, at in copies:
            seen.setdefault((name, at), []).append(rect)
    if sys.argv[1:] == ["index"]:
        for (name, at), rects in seen.items():
            tim = Tim(bytearray((tree / name).read_bytes()), at)
            for x, y, w, h in rects:
                n = collections.Counter(tim.get(i, j) for j in range(y, y + h) for i in range(x, x + w))
                print(name, f"{at:x}", (x, y, w, h), n.most_common(6))
        return
    out = ROOT / "work/gfx/after"
    out.mkdir(parents=True, exist_ok=True)
    fresh = {name: (tree / name).read_bytes() for name, _ in seen}
    work = {}
    for copies, *row in ROWS:
        for name, at in copies:
            draw(Tim(work.setdefault(name, bytearray(fresh[name])), at), *row)
    for name, at in seen:
        if (name, at) in TICKER:
            continue  # no palette of its own
        a, b = (tim_at(bytes(d[name]), at)[0] for d in (fresh, work))
        both = Image.new("RGB", (a.width * 2 + 4, a.height), (90, 0, 90))
        both.paste(a, (0, 0))
        both.paste(b, (a.width + 4, 0))
        both.resize((both.width * 2, both.height * 2), Image.NEAREST).save(out / f"{Path(name).stem}_{at:x}.png")
    print(len(seen), "sheets in", out)


if __name__ == "__main__":
    main()
