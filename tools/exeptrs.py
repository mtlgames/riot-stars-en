"""Where each variable-length KOUSEI string is pointed to: data words and lui pairs, per table.

python -X utf8 tools/exeptrs.py [--all]
"""
import collections
import json
import struct
import sys

LOAD = 0x8000F800  # RAM address of file offset 0


def refs(data):
    """RAM address -> [file offsets of data words], [file offsets of (lui, low) pairs]."""
    words = struct.unpack(f"<{len(data) // 4}I", data)
    ptr, pair, regs = collections.defaultdict(list), collections.defaultdict(list), {}
    for i, w in enumerate(words):
        if 0x80010000 <= w < LOAD + len(data):
            ptr[w].append(i * 4)
        op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        if op == 0x0F:
            regs[rt] = (i * 4, imm << 16)
        elif rs in regs and op in (0x09, 0x0D):
            hi = regs[rs][1]
            pair[(hi | imm) if op == 13 else (hi + (imm ^ 0x8000) - 0x8000) & 0xFFFFFFFF].append((regs[rs][0], i * 4))
    return ptr, pair


def main():
    data = open("work/tree/KOUSEI.EXE", "rb").read()
    ptr, pair = refs(data)
    tables = collections.defaultdict(list)
    for e in json.load(open("script/exe/kousei.json", encoding="utf-8")):
        tables[e.get("table")].append(e)
    for name, es in tables.items():
        text = [e for e in es if e["status"] != "data"]
        n_ptr = sum(bool(ptr[LOAD + int(e["offset"], 16)]) for e in text)
        n_pair = sum(bool(pair[LOAD + int(e["offset"], 16)]) for e in text)
        locs = sorted(o for e in text for o in ptr[LOAD + int(e["offset"], 16)])
        print(f"{name}: {len(text)} strings, {n_ptr} with data pointers, {n_pair} with lui pairs, "
              f"pointers at {hex(locs[0]) if locs else '-'}..{hex(locs[-1]) if locs else '-'} ({len(locs)})")
        if "--all" in sys.argv or (n_ptr and n_ptr < len(text)):
            for e in text:
                a = LOAD + int(e["offset"], 16)
                if not ptr[a]:
                    print("   none:", e["id"], hex(a), [hex(LOAD + y) for _, y in pair[a]], e["jp"][:30])


if __name__ == "__main__":
    main()
