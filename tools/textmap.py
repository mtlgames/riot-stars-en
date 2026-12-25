"""Map where Japanese text sits in a disc file (16-bit Shift-JIS words).

python -X utf8 tools/textmap.py FILE [--le] [--list]
A "string" is a run of Shift-JIS/control words with at least 4 kana, broken by non-text words.
Prints clusters (strings closer than 0x2000) with counts; --list prints every string.
"""
import re
import struct
import sys

from sjdump import char


def strings(data, order=">"):
    start, out, kana = None, [], 0
    words = struct.unpack(order + f"{len(data) // 2}H", data[: len(data) // 2 * 2])
    for i, w in enumerate(words + (0,)):
        c = char(w) if w < 0xF000 else None
        if c or (start is not None and (0xFB00 <= w <= 0xFFFE or w < 0x400)):
            if start is None:
                start = i
            out.append(c or f"<{w:04x}>")
            kana += bool(c) and "ぁ" <= c <= "ヶ"
        else:
            if kana >= 4:
                yield start * 2, i * 2, "".join(out)
            start, out, kana = None, [], 0


if __name__ == "__main__":
    blob = open(sys.argv[1], "rb").read()
    found = list(strings(blob, "<" if "--le" in sys.argv else ">"))
    if "--list" in sys.argv:
        for s, e, text in found:
            print(f"{s:07x} {re.sub(r'(<0000>){3,}', '..', text)}")
    clusters = []
    for s, e, text in found:
        if clusters and s - clusters[-1][1] < 0x2000:
            clusters[-1][1], clusters[-1][2] = e, clusters[-1][2] + 1
        else:
            clusters.append([s, e, 1])
    print(f"{len(found)} strings, {len(clusters)} clusters")
    for s, e, n in clusters:
        print(f"{s:07x}-{e:07x} {n}")
