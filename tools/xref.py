"""Code references to RAM addresses (lui + load/store/addiu/ori pairs, and jal targets) in a PS-X EXE.

python -X utf8 tools/xref.py work/tree/MAIN1.EXE LO [HI]      (hex; HI is exclusive, default LO+1)
"""
import struct
import sys

data = open(sys.argv[1], "rb").read()
base = struct.unpack_from("<I", data, 0x18)[0]
lo = int(sys.argv[2], 16)
hi = int(sys.argv[3], 16) if len(sys.argv) > 3 else lo + 1
words = struct.unpack_from(f"<{(len(data) - 0x800) // 4}I", data, 0x800)
regs = {}  # register -> value from the last lui; good enough for compiler output
for i, w in enumerate(words):
    pc, op, rs, rt, imm = base + i * 4, w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
    simm = imm - 0x10000 if imm & 0x8000 else imm
    if op == 0x0F:
        regs[rt] = imm << 16
        continue
    if op in (2, 3):
        target = (pc & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
        if lo <= target < hi:
            print(f"{pc:08x} {'jal' if op == 3 else 'j'} {target:08x}")
        continue
    if rs in regs and (op in (0x09, 0x0D) or 0x20 <= op <= 0x2E):
        ea = (regs[rs] | imm) if op == 0x0D else (regs[rs] + simm) & 0xFFFFFFFF
        if lo <= ea < hi:
            kind = {9: "addiu", 13: "ori"}.get(op) or ("store" if op >= 0x28 else "load")
            print(f"{pc:08x} {kind} {ea:08x}")
    if op in (0x09, 0x0D) or 0x20 <= op <= 0x26:
        regs.pop(rt, None)
