"""Dump 16-bit Shift-JIS words as text, controls as <xxxx>.

python -X utf8 tools/sjdump.py FILE START END [--le]   (START/END hex; a new line every FFFF)
"""
import struct
import sys


def char(w):
    if 0x8140 <= w < 0xF000:
        try:
            return w.to_bytes(2, "big").decode("cp932")
        except UnicodeDecodeError:
            pass
    return None


def dump(data, start, end, order=">"):
    line, at = [], start
    for off in range(start, end - 1, 2):
        w = struct.unpack_from(order + "H", data, off)[0]
        line.append(char(w) or f"<{w:04x}>")
        if w == 0xFFFF or off >= end - 2 or len(line) > 60:
            yield at, "".join(line)
            line, at = [], off + 2


if __name__ == "__main__":
    blob = open(sys.argv[1], "rb").read()
    for at, text in dump(blob, int(sys.argv[2], 16), int(sys.argv[3], 16), "<" if "--le" in sys.argv else ">"):
        print(f"{at:06x} {text}")
