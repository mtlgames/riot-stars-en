"""Print instructions of a PS-X EXE whose operands match a regex.

python -X utf8 tools/mipsgrep.py work/tree/MAIN1.EXE REGEX
"""
import re
import struct
import sys

import capstone

data = open(sys.argv[1], "rb").read()
base = struct.unpack_from("<I", data, 0x18)[0]
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
md.skipdata = True
pattern = re.compile(sys.argv[2])
for i in md.disasm(data[0x800:], base):
    if pattern.search(f"{i.mnemonic} {i.op_str}"):
        print(f"{i.address:08x} {i.mnemonic} {i.op_str}")
