"""Wrap a 2048-byte-sector (video only) STR into 2352-byte sectors so ffmpeg reads it.

python -X utf8 tools/str2048.py IN.STR OUT.str
"""
import sys

data = open(sys.argv[1], "rb").read()
sync = b"\0" + b"\xff" * 10 + b"\0"
subheader = bytes([1, 0, 0x48, 0]) * 2
out = bytearray()
for n in range(len(data) // 2048):
    out += sync + bytes([0, 2, 0, 2]) + subheader + data[n * 2048:(n + 1) * 2048] + bytes(280)
open(sys.argv[2], "wb").write(out)
