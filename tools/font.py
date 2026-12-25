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


SPACE = 2  # advance of a blank in the small font (3 px of air between words)


def small_font():
    """Spleen 5x8, each letter moved to the left edge: 8 rows with the pixels in bits 7-3, the advance in row 0's low bits."""
    g = read_bdf(ROOT / "fonts/spleen-5x8.bdf")
    out = bytearray()
    for c in range(0x20, 0x7F):
        rows = [r & 0xF8 for r in g[c]]
        assert len(rows) == 8, chr(c)
        ink = 0
        for r in rows:
            ink |= r
        if not ink:
            out += bytes([SPACE] + [0] * 7)
            continue
        left = 8 - ink.bit_length()
        rows = [(r << left) & 0xFF for r in rows]
        width = 8 - ((ink & -ink).bit_length() - 1) - left
        rows[0] |= width + 1  # one blank column, which also takes the shadow
        out += bytes(rows)
    return bytes(out)


def small_width(text):
    """Pixels the small font needs for text (tools/asm/small.asm draws at most 72); the last letter's shadow may be cut."""
    f = small_font()
    return max(0, sum(f[(ord(c) - 32) * 8] & 7 for c in text.rstrip()) - 1)


if __name__ == "__main__":
    s = small_font()
    for r in range(8):
        print("".join(f"{s[(ord(c) - 32) * 8 + r] & 0xF8:08b}"[:s[(ord(c) - 32) * 8] & 7] for c in "Leather Armor Wgj").replace("0", ".").replace("1", "#"))
    assert small_width("Leather Armor") <= 72
    f = dialogue_font()
    for r in range(ROWS):
        print("".join(f"{f[(ord(c) - 32) * ROWS + r]:08b}".replace("0", ".").replace("1", "#") for c in "Agj|_Q"))
