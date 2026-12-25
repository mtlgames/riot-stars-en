"""Look for references to script event starts (the word after each FFFF) in a binary.

python -X utf8 tools/ptrfind.py FILE REGION_START REGION_END SEARCH_FILE [BASE_HEX...]
For each BASE, counts the 16/32-bit LE and BE values equal to (event start - REGION_START + BASE) or half of it.
"""
import struct
import sys

data = open(sys.argv[1], "rb").read()
start, end = int(sys.argv[2], 16), int(sys.argv[3], 16)
hay = open(sys.argv[4], "rb").read()
events = [start] + [o + 2 for o in range(start, end, 2) if data[o:o + 2] == b"\xff\xff"]
print(len(events), "events:", " ".join(f"{e - start:x}" for e in events))
for base in (int(a, 16) for a in sys.argv[5:]):
    for div in (1, 2):
        for fmt in ("<I", ">I", "<H", ">H"):
            found = []
            for e in events:
                v = (e - start) // div + base
                if v < 0x40 or v >= 1 << (8 * struct.calcsize(fmt)):
                    continue
                at = hay.find(struct.pack(fmt, v))
                if at >= 0:
                    found.append(at)
            if len(found) > len(events) // 2:
                print(f"base {base:x} /{div} {fmt}: {len(found)} e.g. {[hex(f) for f in found[:8]]}")
