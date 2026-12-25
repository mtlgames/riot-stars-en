"""Decompile the EXEs to work/re/<exe>.c, then print functions from there.

python -X utf8 tools/ghidra/decomp.py run [NAME...]            (names: slps main1 casino keiba kousei; all in parallel)
python -X utf8 tools/ghidra/decomp.py main1 ADDR...            print functions (address = entry or anywhere inside)
python -X utf8 tools/ghidra/decomp.py main1 --callers ADDR     functions that mention it
python -X utf8 tools/ghidra/decomp.py main1 --grep REGEX
Needs Ghidra 12.2 in work/dl/ghidra and a JDK 21 in work/dl/jdk (GitHub releases), or GHIDRA / JAVA_HOME.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "work/re"
EXES = {"slps": ("SLPS_008.29", 0x8007C998), "main1": ("MAIN1.EXE", 0x8009A0E0), "casino": ("CASINO.EXE", 0x80068A20),
        "keiba": ("KEIBA.EXE", 0x8005F828), "kousei": ("KOUSEI.EXE", 0x801153E0)}


def run(names):
    ghidra = Path(os.environ.get("GHIDRA") or next((ROOT / "work/dl/ghidra").glob("ghidra_*")))
    java = os.environ.get("GHIDRA_JAVA") or str(next((ROOT / "work/dl/jdk").glob("jdk-21*")))
    OUT.mkdir(parents=True, exist_ok=True)
    procs = []
    for n in names:
        exe, gp = EXES[n]
        body = (ROOT / "work/tree" / exe).read_bytes()[0x800:]
        (OUT / f"{n}.body").write_bytes(body)
        # code ends after the last `jr $ra`
        end = 0x80010000 + max(i for i in range(0, len(body) - 3, 4) if struct.unpack_from("<I", body, i)[0] == 0x03E00008) + 8
        proj = OUT / f"proj_{n}"
        shutil.rmtree(proj, ignore_errors=True)
        proj.mkdir()
        cmd = [str(ghidra / "support/analyzeHeadless.bat"), str(proj), n, "-import", str(OUT / f"{n}.body"), "-loader",
               "BinaryLoader", "-loader-baseAddr", "0x80010000", "-processor", "MIPS:LE:32:default", "-noanalysis",
               "-scriptPath", str(ROOT / "tools/ghidra"), "-postScript", "DecompAll.java", str(OUT / f"{n}.c"),
               "0x80010000", hex(end), hex(gp), "-deleteProject"]
        log = open(OUT / f"{n}.log", "w", encoding="utf-8")
        procs.append((n, subprocess.Popen(cmd, stdout=log, stderr=log, env={**os.environ, "JAVA_HOME": java})))
    bad = [n for n, p in procs if p.wait() or not (OUT / f"{n}.c").is_file()]
    print("failed: " + " ".join(bad) if bad else "ok")
    return bool(bad)


def show(name, args):
    funcs = {}
    for part in (OUT / f"{name}.c").read_text(encoding="utf-8").split("//==== ")[1:]:
        funcs[part[:8]] = part
    if args[0] == "--callers":
        for a in args[1:]:
            print(a, "<-", *[k for k, v in funcs.items() if k != a and a in v])
    elif args[0] == "--grep":
        for k, v in funcs.items():
            for line in v.splitlines():
                if re.search(args[1], line):
                    print(k, line.strip()[:150])
    else:
        for a in args:
            key = max((k for k in funcs if k <= a.lower()), default=None)
            print("//==== " + re.sub(r"\n\s*\n", "\n", funcs[key]))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        sys.exit(run(sys.argv[2:] or list(EXES)))
    show(sys.argv[1], sys.argv[2:])
