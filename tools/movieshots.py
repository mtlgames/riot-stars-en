"""The movie frames with English text in them, decoded from a built disc (movies can't play in the headless emulator).

python -X utf8 tools/movieshots.py build/riot-stars_en.cue OUT_DIR        one PNG per staff name and per opening shot
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import build
import movies

ROOT = Path(__file__).resolve().parents[1]


def main():
    cue, out = (Path(a).resolve() for a in sys.argv[1:3])
    out.mkdir(parents=True, exist_ok=True)
    rows = {f"END{n:02d}": sorted({(a + b) // 2 for a, b, *_ in v}) for n, v in movies.CREDITS.items()}
    rows["OPENING"] = sorted({(r[0] + r[1]) // 2 for r in movies.OPENING})
    with tempfile.TemporaryDirectory(dir=ROOT / "work") as tmp:
        tree, _ = build.unpack_disc(cue, Path(tmp))
        for name, numbers in rows.items():
            wrap = ["sk.py", "str2352.py"] if name == "OPENING" else ["str2048.py"]
            raw = Path(tmp) / f"{name}.str"
            subprocess.run([sys.executable, "-X", "utf8", *wrap, str(tree / f"MUSIC/{name}.STR"), str(raw)], cwd=ROOT / "tools", check=True)
            # frame numbers in the file start at 1, ffmpeg's n at 0
            pick = "+".join(f"eq(n\\,{n - 1})" for n in numbers)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf", f"select={pick}", "-fps_mode", "passthrough",
                            str(out / f"{name}_%02d.png")], check=True)
            assert len(list(out.glob(f"{name}_*.png"))) == len(numbers), f"{name}: a frame is missing"
    print(len(list(out.glob("*.png"))), "frames")


if __name__ == "__main__":
    main()
