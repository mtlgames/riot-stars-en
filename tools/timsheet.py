"""Find TIM images in disc files and draw contact sheets for the graphics-text survey.

python -X utf8 tools/timsheet.py OUT_DIR FILE...
Writes OUT_DIR/<file>_NN.png (cells labelled with the TIM's file offset) and OUT_DIR/index.tsv
(file, offset, bpp, width, height). Identical images are drawn once.
"""
import hashlib
import os
import struct
import sys

from PIL import Image, ImageDraw


def rgb(v):
    return ((v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3)


def tim_at(d, at):
    """Decode a TIM at `at`; None when the header is not a plausible TIM."""
    if at + 20 > len(d):
        return None
    flags = struct.unpack_from("<I", d, at + 4)[0]
    if flags not in (0, 1, 2, 8, 9):
        return None
    bpp, pos, clut = (4, 8, 16, 24)[flags & 3], at + 8, None
    if flags & 8:
        size, x, y, cw, ch = struct.unpack_from("<IHHHH", d, pos)
        if not (0 < cw <= 256 and 0 < ch <= 512 and size == 12 + cw * ch * 2 and x < 1024 and y < 512):
            return None
        clut = [rgb(v) for v in struct.unpack_from(f"<{min(cw, (len(d) - pos - 12) // 2)}H", d, pos + 12)]
        pos += size
    if pos + 12 > len(d):
        return None
    size, x, y, w, h = struct.unpack_from("<IHHHH", d, pos)
    if not (0 < w <= 1024 and 0 < h <= 512 and size == 12 + w * h * 2 and x < 1024 and y < 512):
        return None
    raw = d[pos + 12:pos + size]
    if len(raw) < w * h * 2:
        return None
    width = w * 16 // bpp
    if bpp == 16:
        px = [rgb(v) for v in struct.unpack(f"<{w * h}H", raw)]
    elif bpp == 24:
        return None
    else:
        idx = raw if bpp == 8 else bytes(n for b in raw for n in (b & 15, b >> 4))
        pal = clut or [(i, i, i) for i in range(0, 256, 17 if bpp == 4 else 1)]
        # a clut that is all one colour hides the art: fall back to grey
        if len(set(pal[:1 << bpp])) < 3:
            pal = [(i * (17 if bpp == 4 else 1),) * 3 for i in range(1 << bpp)]
        px = [pal[i] if i < len(pal) else (255, 0, 255) for i in idx]
    img = Image.new("RGB", (width, h))
    img.putdata(px)
    return img, bpp


def scan(d):
    at = d.find(b"\x10\0\0\0")
    while at >= 0:
        if at % 4 == 0:
            hit = tim_at(d, at)
            if hit:
                yield at, hit[0], hit[1]
        at = d.find(b"\x10\0\0\0", at + 1)


def main(out, files):
    os.makedirs(out, exist_ok=True)
    rows = []
    for path in files:
        name = os.path.basename(path)
        seen, cells = set(), []
        for at, img, bpp in scan(open(path, "rb").read()):
            rows.append(f"{name}\t{at:07x}\t{bpp}\t{img.width}\t{img.height}")
            key = hashlib.sha1(img.tobytes()).digest()
            if key not in seen:
                seen.add(key)
                cells.append((at, img))
        sheet, x, y, row, n = None, 0, 0, 0, 0
        for at, img in cells:
            w, h = max(img.width, 56), img.height + 12
            if x + w > 1024:
                x, y, row = 0, y + row + 4, 0
            if sheet is None or y + h > 1024:
                if sheet:
                    sheet.save(f"{out}/{name}_{n:02d}.png")
                    n += 1
                sheet, x, y, row = Image.new("RGB", (1024, 1024), (90, 0, 90)), 0, 0, 0
            ImageDraw.Draw(sheet).text((x, y), f"{at:x}", fill=(255, 255, 0))
            sheet.paste(img, (x, y + 12))
            x, row = x + w + 4, max(row, h)
        if sheet:
            sheet.crop((0, 0, 1024, min(1024, y + row + 4))).save(f"{out}/{name}_{n:02d}.png")
        print(f"{name}: {len(seen)} distinct TIMs, {n + bool(sheet)} sheets")
    open(f"{out}/index.tsv", "w", encoding="utf-8").write("\n".join(rows) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
