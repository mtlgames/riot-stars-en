"""The whole QA tour of build/riot-stars_en.cue into work/qa/: states, every event, every other text, movies, sheets, manifest.

python -X utf8 tools/tour_all.py [SLOT ...]      about 12 minutes; SLOT (battle07, town12, ..): play only those events again
Then: qa_gate.py todo work/qa/manifest.tsv work/qa/verdicts --out-dir work/qa/chunks; vqa.py (docs/visual-qa-brief.md).
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOUR = ROOT / "work/qa/tour"
CUE = "build/riot-stars_en.cue"
PY = [sys.executable, "-X", "utf8"]


def run(*cmd):
    print("+", " ".join(cmd[:4]), flush=True)
    subprocess.run([*PY, *cmd], cwd=ROOT, check=True)


def main():
    slots = sys.argv[1:]
    for part in ("events", "plain"):
        for old in [TOUR / part / s for s in slots] or [TOUR / part]:
            shutil.rmtree(old, ignore_errors=True)
    run("tools/boxshots.py", "--states", "--cue", CUE, "--intro", "16170")
    run("tools/tour.py", "work/qa/tour/events", *slots, "--jobs", "8")
    run("tools/tour.py", "work/qa/tour/plain", *slots, "--plain", "work/qa/tour/events", "--jobs", "8")
    if not slots:
        run("tools/cards.py", "work/qa/tour/cards", "--jobs", "8")
        run("tools/movieshots.py", CUE, "work/qa/tour/cards/movies")
    run("tools/sheets.py", "work/qa/tour", "work/qa/sheets")
    run("tools/sk.py", "qa_gate.py", "init", "work/qa/manifest.tsv", "work/qa/sheets", "--glob", "*.png", "--build",
        "build/riot-stars_en.bin")


if __name__ == "__main__":
    main()
