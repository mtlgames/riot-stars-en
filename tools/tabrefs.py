"""Which functions read each text table: python -X utf8 tools/tabrefs.py EXE [TABLE ...]
EXE: slps main1 casino keiba kousei. `c`: code loads the address (function start given); `p`: a data pointer at that address."""
import bisect
import json
import re
import sys

from exeptrs import LOAD, refs

NAMES = {"kousei": "KOUSEI.EXE", "main1": "MAIN1.EXE", "slps": "SLPS_008.29", "casino": "CASINO.EXE", "keiba": "KEIBA.EXE"}


def main():
    exe, want = sys.argv[1], sys.argv[2:]
    files = json.load(open("script/manifest.json", encoding="utf-8"))["files"]
    tables = files[NAMES[exe]]["tables"]
    ptrs, code = refs(open(f"work/tree/{NAMES[exe]}", "rb").read())
    funcs = sorted(int(x, 16) for x in re.findall(r"^//==== ([0-9a-f]{8})", open(f"work/re/{exe}.c", encoding="utf-8").read(), re.M))
    for t in tables:
        name = t["table"]
        if want and name not in want:
            continue
        start, end = int(t["start"], 16) + LOAD, int(t["end"], 16) + LOAD
        out = []
        for kind, table in (("p", ptrs), ("c", code)):
            for a in sorted(x for x in table if start <= x < end):
                for o in table[a]:
                    o = (o[0] if isinstance(o, tuple) else o) + LOAD
                    out.append(f"{a:x}<{kind}{funcs[bisect.bisect_right(funcs, o) - 1] if kind == 'c' else o:x}")
        print(name, f"{start:x}-{end:x}", len(out), " ".join(out[:8]))


if __name__ == "__main__":
    main()
