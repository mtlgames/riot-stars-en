"""The five chapter cards (IMDATA/IM.BIN, 320x240, 256 colours): same flag behind different words, so the flag is put back
together from all five and the English is drawn on it. tools/gfx.py patch() calls cards().

python -X utf8 tools/gfx_cards.py       work/gfx/cards.png
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from timsheet import tim_at

ROOT = Path(__file__).resolve().parents[1]
AT = [0, 0x13000, 0x26000, 0x39000, 0x4C000]
TITLES = ["The Ninth Army!", "Advance!!", "Plot's End", "Adrift", "Unforgiven"]  # the script's chap_sub has the short forms
LINES = [(70, 60, 140, 40), (70, 106, 184, 46)]  # x, y, w, h of the two Japanese lines with their shadows


def background(images):
    """Every pixel from the images whose words don't cover it; what all five cover is filled in from around it."""
    stack = np.stack(images).astype(float)
    light = stack.mean(3)
    clean = np.median(stack, 0)
    area = np.zeros(light.shape[1:], bool)
    for x, y, w, h in LINES:
        area[y:y + h, x:x + w] = True
    low, high = 14, 118  # shadow and letters lie outside this range, the darkened flag inside
    ok = (light > low) & (light < high)
    # a letter's soft edge is in range: distrust anything within 2 px of a letter
    near = np.stack([np.array(Image.fromarray(((o < high) * 255).astype("uint8")).filter(ImageFilter.MinFilter(5))) > 0 for o in light])
    ok &= near
    weight = ok.sum(0)
    # the darkest trusted sample may still be shadow: take the median of the brighter half
    masked = np.where(ok[..., None], stack, np.nan)
    with np.errstate(all="ignore"):
        order = np.where(ok, light, -1).argsort(0)[::-1]
    best = np.take_along_axis(masked, order[(np.maximum(weight, 1) - 1) // 3, np.arange(240)[:, None], np.arange(320)][None, ..., None], 0)[0]
    out = np.where(area[..., None], best, clean)
    hole = area & (weight == 0)
    out[hole] = 0
    out = np.nan_to_num(out)
    known = ~hole
    fill = out.copy()
    fill[hole] = out[known & area].mean(0)
    for _ in range(400):
        blur = (np.roll(fill, 1, 0) + np.roll(fill, -1, 0) + np.roll(fill, 1, 1) + np.roll(fill, -1, 1)) / 4
        fill[hole] = blur[hole]
    grain = np.random.default_rng(1).normal(0, 4, fill.shape[:2] + (1,))
    return np.where(hole[..., None], fill + grain, fill).clip(0, 255).astype("uint8")


def card(back, number, title):
    im = Image.fromarray(back)
    face = ImageFont.truetype(str(ROOT / "fonts/Cinzel.ttf"), 26)
    face.set_variation_by_axes([700])
    shade = Image.new("L", im.size, 0)
    ink = Image.new("L", im.size, 0)
    for text, y in ((f"Chapter {number}", 80), (title, 129)):
        ImageDraw.Draw(ink).text((160, y), text, 255, face, "mm")
        ImageDraw.Draw(shade).text((162, y + 2), text, 255, face, "mm")
    shade = shade.filter(ImageFilter.GaussianBlur(1.6)).point(lambda v: min(255, v * 2))
    im.paste((0, 0, 0), mask=shade)
    im.paste((248, 248, 248), mask=ink)
    return im


def cards(data):
    """Redraw the five cards inside a bytearray of IM.BIN."""
    back = background([np.array(tim_at(bytes(data), at)[0]) for at in AT])
    out = []
    for n, at in enumerate(AT):
        im = card(back, n + 1, TITLES[n])
        q = im.quantize(255, dither=Image.Dither.NONE)
        pal = q.getpalette()[:255 * 3]
        pal += [0] * (255 * 3 - len(pal))
        # colour 0 means transparent on the PS1: black becomes the darkest grey
        clut = [(pal[i] >> 3 | pal[i + 1] >> 3 << 5 | pal[i + 2] >> 3 << 10) or 0x0421 for i in range(0, 765, 3)]
        struct.pack_into("<255H", data, at + 20, *clut)
        size = struct.unpack_from("<I", data, at + 8)[0]
        start = at + 8 + size + 12
        data[start:start + 320 * 240] = q.tobytes()
        out.append(im)
    return out


if __name__ == "__main__":
    data = bytearray((ROOT / "work/tree/IMDATA/IM.BIN").read_bytes())
    cards(data)
    shown = [tim_at(bytes(data), at)[0] for at in AT]
    sheet = Image.new("RGB", (640, 720))
    for i, im in enumerate(shown):
        sheet.paste(im, (i % 2 * 320, i // 2 * 240))
    sheet.save(ROOT / "work/gfx/cards.png")
    sys.exit(0)
