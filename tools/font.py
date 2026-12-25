"""English glyphs for the hooks: Spleen 8x16 (BSD-2) as 8x15 cells, codes 0x20-0x7E, one byte per row.

python -X utf8 tools/font.py      self-check
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROWS = 15  # the game draws 16x15 kanji


def read_bdf(path):
    glyphs, code, rows = {}, None, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "ENCODING":
            code = int(p[1])
        elif p[0] == "BITMAP":
            rows = []
        elif p[0] == "ENDCHAR":
            glyphs[code], rows = rows, None
        elif rows is not None:
            rows.append(int(p[0], 16))
    return glyphs


def dialogue_font():
    g = read_bdf(ROOT / "fonts/spleen-8x16.bdf")
    out = bytearray()
    for c in range(0x20, 0x7F):
        assert len(g[c]) == 16 and not g[c][0], f"glyph {chr(c)!r} uses the row the game doesn't draw"
        out += bytes(g[c][1:])
    assert len(out) == 95 * ROWS
    return bytes(out)


if __name__ == "__main__":
    f = dialogue_font()
    for r in range(ROWS):
        print("".join(f"{f[(ord(c) - 32) * ROWS + r]:08b}".replace("0", ".").replace("1", "#") for c in "Agj|_Q"))
