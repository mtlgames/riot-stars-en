"""Phase-1 check: the recon notes exist and their main facts still match the unpacked disc (work/tree)."""
import pathlib
import sys

sys.path.insert(0, "tools")
from textmap import strings  # noqa: E402

notes = pathlib.Path("docs/re/text.md").read_text(encoding="utf-8")
for heading in ("## Encoding", "## Containers and text ranges", "## Pointer format", "## Free space"):
    assert heading in notes, heading
assert "| Where | Japanese | Action |" in pathlib.Path("docs/re/graphics.md").read_text(encoding="utf-8")

for name, slot in (("IMDATA/SCRIPT.BIN", 0xA000), ("TACTICS/HEXMAP.BIN", 0x2A800)):
    data = pathlib.Path("work/tree", name).read_bytes()
    slots = [data[a:a + slot] for a in range(0, len(data), slot)]
    with_text = sum(1 for s in slots if next(strings(s), None))
    assert with_text == 44, (name, with_text)

hexmap = pathlib.Path("work/tree/TACTICS/HEXMAP.BIN").read_bytes()
assert hexmap[0x2507E:0x2507E + 6] == "何事だ".encode("cp932")
assert b"\xff\x00\x00\x00" in hexmap[0x264F0:0x26500]
exe = pathlib.Path("work/tree/SLPS_008.29").read_bytes()
menu = "最初から".encode("cp932")
assert bytes(menu[i ^ 1] for i in range(len(menu))) in exe
print("recon ok")
