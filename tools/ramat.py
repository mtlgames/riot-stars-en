"""Where one byte range of a disc file sits in a RAM dump.

python -X utf8 tools/ramat.py RAM.bin FILE OFF_HEX...  (searches 32 bytes at each offset)
"""
import sys

ram = open(sys.argv[1], "rb").read()
data = open(sys.argv[2], "rb").read()
for arg in sys.argv[3:]:
    off = int(arg, 16)
    at = ram.find(data[off:off + 32])
    print(f"{off:07x} -> " + (f"{0x80000000 + at:08x}" if at >= 0 else "not found"))
