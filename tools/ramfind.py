"""Find where chunks of disc files sit in a 2 MB PS1 RAM dump.

python -X utf8 tools/ramfind.py RAM.bin FILE [STEP_HEX] [LEN]
Takes LEN bytes (64) every STEP (0x800) of FILE, prints file offset -> RAM address for each non-blank hit.
"""
import sys

ram = open(sys.argv[1], "rb").read()
data = open(sys.argv[2], "rb").read()
step = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x800
size = int(sys.argv[4]) if len(sys.argv) > 4 else 64
for off in range(0, len(data) - size, step):
    chunk = data[off:off + size]
    if len(set(chunk)) < 6:
        continue
    at = ram.find(chunk)
    if at >= 0:
        print(f"{off:07x} -> {0x80000000 + at:08x}")
