"""Text baked into the movies, in English: staff names (MUSIC/END01-10.STR) and the unit names in the opening's battle
footage (MUSIC/OPENING.STR). insert.py calls patch(tree).

Only the macroblocks with a name in them are encoded again; everything else keeps its exact bits (tools/mdec.py). A staff
name fades in and out with the original's brightness, frame by frame.
python -X utf8 tools/movies.py      writes work/str/en/*.STR from work/tree and prints how the frames were made to fit
"""
import functools
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import font
import mdec

ROOT = Path(__file__).resolve().parents[1]
NAMES = (160, 185, 160, 32)  # x, y, w, h that a credit's names are cleared from
HIGH = (176, 176, 144, 44)
SIDE = (192, 140, 128, 24)
LEFT = (0, 106, 126, 104)
FIRST = [("Sachie Akamine", 111), ("Takao Shiga", 131), ("Koji Ito", 151), ("Kenji Kosaka", 171)]
SECOND = [("Masaru Kakiyama", 111), ("Tamae Yamaguchi", 131), ("Kumiko Aoyagi", 151), ("Yusuke Ono", 171), ("Ryo Aoki", 191)]
# movie: [(first frame, last frame, rectangle, left edge, [(name, y)])]; frames count from 1 as in the sector headers
CREDITS = {
    1: [(78, 118, NAMES, 200, [("Masayuki Seki", 196)]), (154, 187, HIGH, 197, [("Fuyuhiko Tani", 184)]),
        (188, 221, HIGH, 197, [("Nobuaki Kotani", 184), ("Fuyuhiko Tani", 200)]), (264, 297, NAMES, 197, [("Hiroyo Odachi", 196)]),
        (298, 330, NAMES, 197, [("Hitoshi Arakaki", 196)])],
    2: [(93, 123, NAMES, 197, [("Tsuyoshi Kawakami", 196)]), (124, 154, NAMES, 197, [("Shinji Ooka", 196)])],
    3: [(14, 51, NAMES, 197, [("Tsuyoshi Kawakami", 196)]), (52, 88, NAMES, 197, [("Shinji Ooka", 196)])],
    4: [(55, 90, SIDE, 210, [("Hiroyo Odachi", 144)]), (91, 122, SIDE, 210, [("Hitoshi Arakaki", 144)]),
        (123, 156, SIDE, 210, [("Hiroyuki Hirama", 144)])],
    5: [(6, 43, SIDE, 210, [("Hiroyo Odachi", 144)]), (44, 77, SIDE, 210, [("Hitoshi Arakaki", 144)]),
        (78, 112, SIDE, 210, [("Hiroyuki Hirama", 144)])],
    6: [(109, 151, NAMES, 180, [("Tsukasa Tawada", 194)])],
    7: [(1, 100, NAMES, 180, [("Tsukasa Tawada", 194)])],
    8: [(80, 123, LEFT, 8, FIRST), (124, 173, LEFT, 8, SECOND)],
    9: [(1, 62, LEFT, 8, FIRST), (63, 129, LEFT, 8, SECOND)],
    10: [(67, 107, NAMES, 198, [("Masakatsu Fukuyama", 194)]), (108, 145, NAMES, 198, [("Nobuyuki Okada", 194)]),
         (146, 186, NAMES, 198, [("Isamu Imakake", 194)])],
}
# The opening's battles: first frame, last frame, x and y of the name, width in sight, name. As in the unit name table.
TOP, LOW = (29, 32), (213, 168)
OPENING = [
    (640, 651, *TOP, 56, "Ryan"), (641, 651, *LOW, 56, "Hamchuta"),
    (657, 667, *TOP, 56, "Skeleton"), (657, 667, *LOW, 56, "Hamchuta"),
    (671, 681, *TOP, 56, "Rote Ritter"), (669, 681, *LOW, 56, "Sykes"),
    (683, 694, *TOP, 56, "Orc"), (685, 693, *LOW, 56, "Fay"),
    (696, 708, *TOP, 56, "Imperials"), (696, 701, *LOW, 56, "Cain"), (702, 708, *LOW, 56, "Alan"),
    (709, 716, *TOP, 56, "Rote Ritter"), (709, 715, *LOW, 56, "Ridge"),
    (717, 726, *TOP, 56, "Imperials"), (717, 725, *LOW, 56, "Shasta"),
    (729, 742, *TOP, 56, "Imperials"), (729, 742, *LOW, 56, "Hamchuta"),
    # half covered by a wipe. Not done: the names on the turning or zooming picture itself, one frame (1/15 s) each
    (682, 682, *TOP, 20, "Orc"), (695, 695, *TOP, 18, "Orc"), (684, 684, *LOW, 17, "Fay"), (716, 716, *LOW, 24, "Shasta"),
]


@functools.cache
def drawn(rect, left, names):
    """Coverage 0-1 of a credit's names, inside the rectangle."""
    x, y, w, h = rect
    im = Image.new("L", (320, 240), 0)
    face = ImageFont.truetype(str(ROOT / "fonts/LiberationSerif-Regular.ttf"), 15)
    for text, top in names:
        at = min(left, int(x + w - face.getlength(text)) - (16 if x + w == 320 else 0))  # keep off a TV's hidden edge
        ImageDraw.Draw(im).text((at, top + 14), text, 255, face, "ls")
    a = np.array(im, int)
    assert a[y:y + h, x:x + w].sum() == a.sum(), "ink outside the rectangle"
    return a[y:y + h, x:x + w] / 255


@functools.cache
def small(text):
    """Set of (x, y) pixels of a name in the game's small proportional font."""
    glyphs, out, x = font.small_font(), set(), 0
    for c in text:
        rows = glyphs[(ord(c) - 32) * 8:(ord(c) - 32) * 8 + 8]
        out |= {(x + i, y) for y, row in enumerate(rows) for i in range(5) if row >> (7 - i) & 1}
        x += rows[0] & 7
    return out


def around(rect):
    x, y, w, h = rect
    return [(mx, my) for mx in range(x // 16, (x + w + 15) // 16) for my in range(y // 16, (y + h + 15) // 16)]


def luma(blocks, q, mbs):
    """The frame's brightness around 0, decoded only in the macroblocks asked for."""
    out = np.full((240, 320), -128.)
    for mx, my in mbs:
        for k in range(4):
            y, x = my * 16 + k // 2 * 8, mx * 16 + k % 2 * 8
            out[y:y + 8, x:x + 8] = mdec.to_pixels(blocks[(mx * 15 + my) * 6 + 2 + k], q)
    return out


def different(old, new, mbs):
    """{block index: its 8x8 pixels} where the frame changed."""
    out = {}
    for mx, my in mbs:
        for k in range(4):
            y, x = my * 16 + k // 2 * 8, mx * 16 + k % 2 * 8
            if np.abs(new[y:y + 8, x:x + 8] - old[y:y + 8, x:x + 8]).max() >= 3:
                out[(mx * 15 + my) * 6 + 2 + k] = new[y:y + 8, x:x + 8]
    return out


def credit(q, blocks, rect, cover, peak):
    """Changed blocks of a frame with staff names; None for a block without colour.
    peak: brightest sample of the names over the whole credit."""
    x, y, w, h = rect
    mbs = around(rect)
    old = luma(blocks, q, mbs)
    area = old[y:y + h, x:x + w]
    black = np.median(area)
    if area.max() - black < 6:
        return {}
    new = old.copy()
    new[y:y + h, x:x + w] = black + cover * min((area.max() - black) / (peak - black), 1) * (124 - black)
    out = different(old, new, mbs)
    for mx, my in mbs:
        at = (mx * 15 + my) * 6
        inside = x <= mx * 16 and mx * 16 + 16 <= x + w and y <= my * 16 and my * 16 + 16 <= y + h
        if inside and any(at + 2 + k in out for k in range(4)):
            out[at] = out[at + 1] = None
    return out


def panel(q, blocks, names):
    """Changed blocks of a frame with unit panels. The 11 rows above a name are plain panel: they go over it."""
    mbs = sorted({m for x, y, w, _ in names for m in around((x, y - 12, w, 24))})
    old = luma(blocks, q, mbs)
    new = old.copy()
    for x, y, w, text in names:
        new[y - 1:y + 10, x:x + w] = old[y - 12:y - 1, x:x + w]
        ink = {p for p in small(text) if p[0] < w}
        for i, j in ink:
            if (i + 1, j) not in ink:
                new[y + j, x + i + 1] = -110
        for i, j in ink:
            new[y + j, x + i] = 110
    return different(old, new, mbs)


def store(data, chunks, q, blocks, changed):
    """Encode the frame again and write it over its sectors. Returns the step that made it fit."""
    room = len(chunks) * 2016
    for step in range(5):  # some frames are full to the last byte: softer letters, then a coarser frame
        now = q + max(0, step - 1)
        frame = [mdec.coarser(b, q, now) for b in blocks] if now != q else list(blocks)
        for i, px in changed.items():
            frame[i] = [0] if px is None else mdec.from_pixels(px, now, step == 1)
        new = mdec.build(now, frame)
        if len(new) <= room:
            break
    else:
        raise AssertionError(f"a frame needs {len(new)} of {room} bytes")
    padded = new.ljust(room, b"\xff")
    for i, o in enumerate(chunks):
        data[o:o + 2016] = padded[i * 2016:i * 2016 + 2016]
        struct.pack_into("<I", data, o - 32 + 12, len(new))
        data[o - 32 + 20:o - 32 + 28] = new[:8]
    return step


def read(data, chunks):
    return mdec.parse(b"".join(data[o:o + 2016] for o in chunks))


def movie(path):
    """The movie's new bytes and how many frames needed each step to fit."""
    data, steps = bytearray(Path(path).read_bytes()), [0] * 5
    if path.stem == "OPENING":
        for n, chunks, _ in mdec.frames(data, 2336, 8):
            if names := [row[2:] for row in OPENING if row[0] <= n <= row[1]]:
                q, blocks = read(data, chunks)
                steps[store(data, chunks, q, blocks, panel(q, blocks, names))] += 1
        return bytes(data), steps
    shots = {}
    for n, chunks, _ in mdec.frames(data):
        for i, (first, last, *_) in enumerate(CREDITS[int(path.stem[3:])]):
            if first <= n <= last:
                shots.setdefault(i, []).append(chunks)
    for i, frames in shots.items():
        _, _, rect, left, names = CREDITS[int(path.stem[3:])][i]
        x, y, w, h = rect
        cover = drawn(rect, left, tuple(names))
        parsed = [(chunks, *read(data, chunks)) for chunks in frames]
        third = len(parsed) // 3
        peak = max(luma(b, q, around(rect))[y:y + h, x:x + w].max() for _, q, b in parsed[third:third + 3])
        for chunks, q, blocks in parsed:
            if changed := credit(q, blocks, rect, cover, peak):
                steps[store(data, chunks, q, blocks, changed)] += 1
    return bytes(data), steps


def patch(tree, out=None):
    paths = [tree / "MUSIC/OPENING.STR"] + [tree / f"MUSIC/END{n:02d}.STR" for n in CREDITS]
    with ProcessPoolExecutor() as pool:
        for path, (data, steps) in zip(paths, pool.map(movie, paths)):
            assert len(data) == path.stat().st_size
            (out / path.name if out else path).write_bytes(data)
            if out:
                print(path.name, "frames as is, softer, coarser by 1, 2, 3:", steps)


if __name__ == "__main__":
    target = ROOT / "work/str/en"
    target.mkdir(parents=True, exist_ok=True)
    patch(ROOT / "work/tree", target)
    sys.exit(0)
