"""Disassemble a PS-X EXE by RAM address: python -X utf8 tools/psxdis.py work/tree/MAIN1.EXE 80020900 [COUNT]"""
import struct
import sys

import capstone

data = open(sys.argv[1], "rb").read()
base = struct.unpack_from("<I", data, 0x18)[0]  # t_addr; the body follows an 0x800-byte header
addr, count = int(sys.argv[2], 16), int(sys.argv[3]) if len(sys.argv) > 3 else 60
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
md.skipdata = True
off = addr - base + 0x800
for i in md.disasm(data[off:off + count * 4], addr):
    print(f"{i.address:08x} {i.mnemonic} {i.op_str}")
