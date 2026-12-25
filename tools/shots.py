"""Warp a build to many scenes at once and collect one sheet of their last frames.

python -X utf8 tools/shots.py OUT_DIR SCENE[@FRAMES][%MASHTO][:PRESSES] ... [--cue CUE] [--jobs 6] [--shot-every N]
SCENE: a warp.lua name. FRAMES: default from scenes.tsv, else 6000. PRESSES: "circle6 -200 down6" pressed after the warp
(warp.lua PRESSES; MASHTO=0 when given). STATE+POKE[@FRAMES][:PRESSES] loads work/ms/STATE.sstate instead and writes POKE
("80116130=0f,80115dd8=01") with poke.lua: a state only fits the build it was saved on. Frames land in OUT_DIR/<n>_<scene>/; OUT_DIR/sheet.png holds the last frame of each.
"""
import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def frames_of(scene):
    for line in (ROOT / "tools/debug/scenes.tsv").read_text(encoding="utf-8").splitlines():
        p = line.split("\t")
        if p[0] == scene:
            return int(p[2])
    return 6000


def run(job):
    n, spec, a = job
    m = re.fullmatch(r"(\w+)(?:\+([\w=,]*))?(?:@(\d+))?(?:%(\d+))?(?::(.*))?", spec)
    scene, poke, mash, presses = m[1], m[2], m[4], m[5]
    frames = int(m[3] or (200 if poke is not None else frames_of(scene)))
    out = ROOT / a.out / f"{n:02d}_{scene}"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("f*.png"):
        f.unlink()
    cmd = [sys.executable, "-X", "utf8", "tools/sk.py", "emu.py", a.cue, "--out", str(out), "--script", "tools/debug/warp.lua",
           "--var", f"SCENE='{scene}'", "--frames", str(frames), "--shot-every", str(a.shot_every)]
    if poke is not None:
        cmd[cmd.index("tools/debug/warp.lua")] = "tools/debug/poke.lua"
        cmd[cmd.index(f"SCENE='{scene}'")] = f"POKE='{poke}'"
        cmd += ["--state-in", f"work/ms/{scene}.sstate", "--timeout", "60"]  # a bad POKE can hang the game
    if mash:
        cmd += ["--var", f"MASHTO={mash}"]
    if presses:
        keys = ",".join('{"%s",%s}' % re.fullmatch(r"([lr][12]|[a-z]+|-)(\d+)", k).groups() for k in presses.split())
        cmd += ["--var", "PRESSES={" + keys + "}"]
    if a.save:
        cmd += ["--state-out", f"work/ms/{a.save}{n if len(a.scenes) > 1 else ''}.sstate"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (out / "run.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    shots = sorted(out.glob("f*.png"))
    return spec, r.returncode, shots[-1] if shots else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("scenes", nargs="+")
    ap.add_argument("--cue", default="build/riot-stars_marker.cue")
    ap.add_argument("--save", help="keep each last frame as work/ms/SAVE<n>.sstate (no <n> for a single scene)")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--shot-every", type=int, default=500)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--zoom", type=int, default=1)
    a = ap.parse_args()
    with ThreadPoolExecutor(a.jobs) as ex:
        got = list(ex.map(run, [(i, s, a) for i, s in enumerate(a.scenes)]))
    w, h = 320 * a.zoom, 240 * a.zoom
    sheet = Image.new("RGB", (a.cols * w, -(-len(got) // a.cols) * h))
    for i, (spec, code, png) in enumerate(got):
        print(i, spec, "exit", code, png.relative_to(ROOT) if png else "NO SHOT")
        if png:
            sheet.paste(Image.open(png).convert("RGB").resize((w, h), Image.NEAREST), (i % a.cols * w, i // a.cols * h))
    sheet.save(ROOT / a.out / "sheet.png")
    return any(c for _, c, _ in got)


if __name__ == "__main__":
    sys.exit(main())
