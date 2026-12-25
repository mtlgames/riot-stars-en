"""Enlarge single TIMs from disc files.

python -X utf8 tools/timcrop.py OUT.png ZOOM FILE:OFFHEX...
"""
import sys

from PIL import Image

from timsheet import tim_at

images = []
for spec in sys.argv[3:]:
    path, off = spec.rsplit(":", 1)
    img = tim_at(open(path, "rb").read(), int(off, 16))[0]
    zoom = int(sys.argv[2])
    images.append(img.resize((img.width * zoom, img.height * zoom), Image.NEAREST))
out = Image.new("RGB", (max(i.width for i in images), sum(i.height + 4 for i in images)), (90, 0, 90))
y = 0
for img in images:
    out.paste(img, (0, y))
    y += img.height + 4
out.save(sys.argv[1])
print(out.size)
