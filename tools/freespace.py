"""Text size and free space per fixed slot of SCRIPT.BIN / HEXMAP.BIN.

python -X utf8 tools/freespace.py
For each slot: where text starts and ends, and the zero run that follows it (room to grow in place).
"""
import sys

sys.path.insert(0, "tools")
from textmap import strings  # noqa: E402

for path, slot in (("work/tree/IMDATA/SCRIPT.BIN", 0xA000), ("work/tree/TACTICS/HEXMAP.BIN", 0x2A800)):
    data = open(path, "rb").read()
    rows = []
    for base in range(0, len(data), slot):
        block = data[base:base + slot]
        found = list(strings(block))
        if not found:
            continue
        start = found[0][0]
        # the script ends with an ff00 word followed by zeros
        end = found[-1][1]
        while end < len(block) and block[end:end + 4] != b"\xff\x00\x00\x00":
            end += 2
        if end >= len(block):
            print(f"  no ff00 terminator: {path} slot {base:07x}")
            continue
        end += 2
        next_data = end
        while next_data < len(block) and block[next_data] == 0:
            next_data += 1
        rows.append((base, start, end, next_data - end))
    print(path, "slots with text:", len(rows), "text bytes:", sum(e - s for _, s, e, _ in rows))
    for base, start, end, free in sorted(rows, key=lambda r: r[3])[:6]:
        print(f"  tightest: slot {base:07x} text {start:x}-{end:x} free {free} bytes")
