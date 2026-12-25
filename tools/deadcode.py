"""List runs of functions nothing in the EXE refers to (no jal/j, data word, or lui pair): room for new code and fonts.

python -X utf8 tools/deadcode.py [MIN_BYTES] [EXE...]
A hit is a candidate, not proof: other EXEs never share code (all load at the same address), but check a debugger or
poison build before relying on one.
"""
import struct
import sys

from krom import EXES, load

low = int(sys.argv[1]) if len(sys.argv) > 1 else 256
for name in sys.argv[2:] or EXES:
    base, words = load(f"work/tree/{name}")
    last = max(i for i, w in enumerate(words) if w == 0x03E00008)
    starts = [i + 2 for i, w in enumerate(words[:last - 1]) if w == 0x03E00008]
    refs, regs = set(), {}
    for i, w in enumerate(words):
        pc, op, rs, rt, imm = base + i * 4, w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        refs.add(w)
        if i > last:
            continue
        simm = imm - 0x10000 if imm & 0x8000 else imm
        if op == 0x0F:
            regs[rt] = imm << 16
        elif op in (2, 3):
            refs.add((pc & 0xF0000000) | ((w & 0x3FFFFFF) << 2))
        elif op in (1, 4, 5, 6, 7):
            refs.add(pc + 4 + simm * 4)
        elif rs in regs and op in (0x09, 0x0D):
            refs.add((regs[rs] + simm) & 0xFFFFFFFF if op == 9 else regs[rs] | imm)
    hit = sorted((r - base) // 4 for r in refs if base <= r < base + last * 4 and r % 4 == 0)
    import bisect
    runs, cur = [], None
    for a, b in zip(starts, starts[1:]):
        k = bisect.bisect_left(hit, a)
        inner = [h for h in hit[k:bisect.bisect_left(hit, b)]]
        # refs that come from inside the function itself are only its own branches: a dead function has no other ref
        own = set()
        for i in range(a, b):
            w = words[i]
            op, imm = w >> 26, w & 0xFFFF
            if op in (1, 4, 5, 6, 7):
                own.add(i + 1 + (imm - 0x10000 if imm & 0x8000 else imm))
            elif op == 2:
                own.add((((base + i * 4) & 0xF0000000 | ((w & 0x3FFFFFF) << 2)) - base) // 4)
        dead = a not in inner and all(h in own for h in inner) and any(words[a:b])
        if dead and cur and cur[1] == a:
            cur[1] = b
        elif dead:
            cur = [a, b]
            runs.append(cur)
    out = sorted(((b - a) * 4, base + a * 4) for a, b in runs if (b - a) * 4 >= low)
    print(name, f"last code {base + last * 4:08x}")
    for n, a in reversed(out):
        print(f"  {a:08x}-{a + n:08x} {n}")
