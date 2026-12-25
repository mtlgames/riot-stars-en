"""Glyph torture build: every printable ASCII letter, double spaces and an over-long line in both dialogue boxes.
python -X utf8 tools/torture.py -> build/riot-stars_torture.cue; see it with
  python -X utf8 tools/shots.py work/qa/torture town00 battle00@9000 --cue build/riot-stars_torture.cue --zoom 2"""
import subprocess
import sys

A = "".join(map(chr, range(32, 127)))
LINES = [A[i:i + 24] for i in range(0, 95, 24)]  # the last one is 23 letters: an odd run
SPACES = "a  b   c    d  .  !  ?  e{nl}Odd{nl}Even"
LONG = "One line of forty letters, past the box."
SETS = {"script_41_0037": "{nl}".join(LINES), "hexmap_00_0001": "{nl}".join(LINES),
        "script_41_0039": SPACES, "hexmap_00_0003": SPACES + "{nl}" + LONG, "script_41_0041": LONG}
assert len(A) == 95 and all(len(x) <= 24 for x in LINES)
cmd = [sys.executable, "-X", "utf8", "tools/marker.py", "--name", "riot-stars_torture", "--only", "^$"]  # the rest stays Japanese
for k, v in SETS.items():
    cmd += ["--set", f"{k}={v}"]
sys.exit(subprocess.run(cmd).returncode)
