"""The phase-8 check: the evidence of the emulator QA in work/qa/ still holds for the build that is there now.

python -X utf8 tools/qa_check.py      exit 1 on any failure: smoke, text coverage, visual-QA verdicts, centred boxes
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SK = [sys.executable, "-X", "utf8", "tools/sk.py"]
# card set -> inside of its centred box. Choice menus and the chapter line are left-aligned, as in the original
CENTRED = {"stages": "28,110,262,21", "battle_menu": "45,181,228,35"}


def main():
    jobs = [
        [*SK, "emu.py", "build/riot-stars_en.cue", "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--script",
         "tools/lua/skipmovie.lua", "--smoke"],
        [*SK, "textcover.py", "work/qa/tour", "build/strings.tsv", "--waive", "docs/text_unshown.tsv"],
        [*SK, "qa_gate.py", "check", "work/qa/manifest.tsv", "work/qa/verdicts"],
    ]
    for name, rect in CENTRED.items():
        shots = sorted((ROOT / "work/qa/tour/cards" / name).glob("*.png"))
        assert shots, f"no shots of {name}: run tools/cards.py"
        # half a cell (8 px) is the finest step the game's text cells allow, so up to 8 px of difference is centred
        jobs += [[*SK, "inkbox.py", str(s), rect, "--ink", "238,238,230", "--diff", "40", "--tol", "8"] for s in shots]

    def run(cmd):
        # stdin: a harness may hand us an invalid stdin handle (WinError 6)
        return cmd, subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace")

    with ThreadPoolExecutor(8) as ex:
        bad = [(c, r) for c, r in ex.map(run, jobs) if r.returncode]
    for cmd, r in bad:
        print("FAIL", " ".join(cmd[4:7]), "\n ", (r.stdout + r.stderr).strip()[-400:])
    print(f"{len(jobs) - len(bad)} of {len(jobs)} checks passed")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
