"""Find a Japanese string (16-bit Shift-JIS words, both byte orders) in binary files.

python -X utf8 tools/ramtext.py TEXT FILE...
"""
import sys

text = sys.argv[1]
raw = text.encode("cp932")
swapped = b"".join(bytes([b, a]) for a, b in zip(raw[::2], raw[1::2]))
for path in sys.argv[2:]:
    data = open(path, "rb").read()
    for order, needle in (("BE", raw), ("LE", swapped)):
        at = data.find(needle)
        while at >= 0:
            print(f"{path} {order} {at:07x}")
            at = data.find(needle, at + 1)
