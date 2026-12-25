"""No untouched Japanese left in the built disc's text files (the skill's jp_left.py on each file).

python -X utf8 tools/jp_check.py      exit 1 on any run that is not in KNOWN
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from skill import SCRIPTS

ROOT = Path(__file__).resolve().parents[1]
DUMP = ROOT / "tools/mkpsxiso/mkpsxiso-2.30-win64/dumpsxiso.exe"
LE, BE = ["--tbl", "tbl/jp_le.tbl", "--le16"], ["--tbl", "tbl/jp_be.tbl"]
# file -> (table, offsets that only look like Japanese: data, the same bytes as the original)
KNOWN = {
    "SLPS_008.29": (LE, ["000B79"]),
    "MAIN1.EXE": (LE, []),
    "CASINO.EXE": (LE, []),
    "KEIBA.EXE": (LE, []),
    "KOUSEI.EXE": (LE, ["003449", "0E2D63", "0E2DC3", "0E316B", "0E7691", "0E76A3", "0E76C3", "0FD144"]),
    "IMDATA/SCRIPT.BIN": (BE, []),
    "TACTICS/HEXMAP.BIN": (BE, ["30294A", "58014A", "58894A", "5D514A", "5DD94A", "5FC156", "604956"]),
}


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for disc, name in (("rom/Riot Stars (Japan).bin", "orig"), ("build/riot-stars_en.bin", "built")):
            subprocess.run([str(DUMP), "-x", f"{tmp}/{name}", "-s", f"{tmp}/{name}.xml", str(ROOT / disc)], check=True,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        for i, (file, (tbl, known)) in enumerate(KNOWN.items()):
            skip = Path(tmp, f"known{i}.txt")
            skip.write_text("".join(f"{k}\n" for k in known), encoding="utf-8")
            r = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/jp_left.py", f"{tmp}/built/{file}", "--orig",
                                f"{tmp}/orig/{file}", *tbl, "--known", str(skip)], cwd=ROOT, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, encoding="utf-8")
            last = (r.stdout.strip().splitlines() or [r.stderr[-300:]])[-1]
            print(f"{file}: {last}")
            bad += r.returncode != 0 or not last.startswith("0 Japanese runs")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
