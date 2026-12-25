"""List every Krom2RawAdd (B0:51) stub in the EXEs and its callers, with the function each call sits in.

python -X utf8 tools/krom.py [EXE...]      (default: all five in work/tree)
"""
import struct
import sys

EXES = ["SLPS_008.29", "MAIN1.EXE", "CASINO.EXE", "KEIBA.EXE", "KOUSEI.EXE"]


def load(path):
    data = open(path, "rb").read()
    base = struct.unpack_from("<I", data, 0x18)[0]
    return base, struct.unpack_from(f"<{(len(data) - 0x800) // 4}I", data, 0x800)


def func_start(words, i):
    """Walk back to the instruction after the previous `jr $ra` + delay slot."""
    while i > 1 and words[i - 2] != 0x03E00008:
        i -= 1
    return i


def callers(base, words, target):
    jal = 0x0C000000 | ((target >> 2) & 0x3FFFFFF)
    return [i for i, w in enumerate(words) if w == jal]


def main():
    for name in sys.argv[1:] or EXES:
        base, words = load(name if "/" in name else f"work/tree/{name}")
        for i, w in enumerate(words):
            # addiu $t2,$zero,0xB0 / jr $t2 / addiu $t1,$zero,0x51
            if w == 0x240A00B0 and words[i + 1] == 0x01400008 and words[i + 2] == 0x24090051:
                print(f"{name} Krom2RawAdd {base + i * 4:08x}")
                for c in callers(base, words, base + i * 4):
                    f = base + func_start(words, c) * 4
                    up = [f"{base + k * 4:08x}(in {base + func_start(words, k) * 4:08x})" for k in callers(base, words, f)]
                    print(f"  call {base + c * 4:08x} in {f:08x}; called from: {' '.join(up) or '-'}")


if __name__ == "__main__":
    main()
