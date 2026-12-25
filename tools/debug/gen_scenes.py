"""Write tools/debug/scenes.tsv: run every warp once on the original disc, then pick each scene's proof byte.

python -X utf8 tools/debug/gen_scenes.py          (RAM dumps go to work/qa/gen, ~2 MB each)

battle/script: a byte of the slot's NON-TEXT data (map, records), so it still holds after translation, found in the
RAM dump and different from every other scene's dump at that address. casino/keiba: a code byte no other EXE has.
Menus: a byte just past the EXE image (state variables) that no other menu or base dump has and that is stable.
"""
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))
from skill import SKILL  # noqa: E402

ROM = "rom/Riot Stars (Japan).cue"
OUT = pathlib.Path("work/qa/gen")
FRAMES = {"title": 2600, "name": 3000, "unitmove": 9900, "status": 10200, "map": 13600, "intermission": 14500,
          "system": 15800, "casino": 6000, "keiba": 6000}
MENUS = [k for k in FRAMES if k not in ("casino", "keiba")]
# name: file, slot size, start and end of the text inside a slot (skipped: translation changes it)
SLOTS = {"battle": ("TACTICS/HEXMAP.BIN", 0x2A800, 0x25000, 0x27000), "script": None}
EXES = ("SLPS_008.29", "MAIN1.EXE", "KOUSEI.EXE", "CASINO.EXE", "KEIBA.EXE")
SCENES = [f"battle{i:02d}" for i in range(44)] + [f"script{i:02d}" for i in range(44)] + ["town00", *FRAMES]


def frames(scene):
    return 5100 if scene == "script29" else FRAMES.get(scene, 5500)


def run(job):
    scene, at = job
    out = OUT / f"{scene}_{at}"
    if not (out / "ram.bin").exists():  # delete work/qa/gen after changing warp.lua
        rc = subprocess.run([sys.executable, "-X", "utf8", f"{SKILL}/scripts/emu.py", ROM, "--out", str(out),
                             "--script", "tools/debug/warp.lua", "--var", f"SCENE='{scene}'", "--var", f"DUMP={at}",
                             "--frames", str(at), "--smoke"], capture_output=True).returncode
        if rc not in (0, 3):
            sys.exit(f"{scene}: emu.py exit {rc} ({out})")
        print("ran", scene, at, "BLANK final frame" if rc == 3 else "", flush=True)
    return (scene, at), (out / "ram.bin").read_bytes()


def swapped(b):
    out = bytearray(b)
    out[0::2], out[1::2] = b[1::2], b[0::2]
    return bytes(out)


def slot_flag(kind, scene, dumps):
    if kind == "script":  # slots share data, so the proof is the loader's own "slot now loaded" variable
        n = int(scene[len(kind):])
        if dumps[scene, frames(scene)][0x9A380] != n:
            sys.exit(f"{scene}: slot {n} not loaded")
        return 0x8009A380, n
    path, size, text_at, text_end = SLOTS[kind]
    data = pathlib.Path("work/tree", path).read_bytes()
    slot = int(scene[len(kind):])
    slots = [data[i * size:(i + 1) * size] for i in range(len(data) // size)]
    ram = dumps[scene, 5500]
    others = [d for (s, at), d in dumps.items() if s.startswith(kind) and s != scene and at == frames(s)]
    best = None
    for off in range(0, size - 32, 32):
        chunk = slots[slot][off:off + 32]
        if (text_at - 32 < off < text_end) or len(set(chunk)) < 6 or sum(chunk in s for s in slots) > 1:
            continue
        for c in (chunk, swapped(chunk)):  # KOUSEI byte-swaps HEXMAP words on load
            at = ram.find(c)
            if at < 0:
                continue
            for i, v in enumerate(c):
                shared = sum(o[at + i] == v for o in others)
                if v and (best is None or shared < best[0]):
                    best = (shared, at + i, v)
        if best and not best[0]:
            break
    if best is None:
        sys.exit(f"{scene}: none of the slot's own data is in RAM")
    if best[0]:
        print(f"{scene}: proof byte also in {best[0]} other dumps")
    return 0x80000000 + best[1], best[2]


def exe_flag(name):
    bodies = {n: pathlib.Path("work/tree", n).read_bytes()[0x800:] for n in EXES}
    mine = bodies.pop(name)
    for off in range(0x1000, len(mine)):
        if mine[off] and all(off >= len(b) or b[off] != mine[off] for b in bodies.values()):
            return 0x80010000 + off, mine[off]


def menu_flag(scene, dumps):
    a, b = dumps[scene, frames(scene)], dumps[scene, frames(scene) - 60]
    others = [dumps[s, frames(s)] for s in [*MENUS, "town00", "battle00"] if s != scene]
    # shortcut: heuristic state byte (0x80090000 up: MAIN1 bss first); the proof shot is the real check
    for lo, hi in ((0x9A800, 0x120000), (0x120000, 0x200000), (0x10000, 0x9A800)):
        for off in range(lo, hi):
            v = a[off]
            if 0 < v < 16 and b[off] == v and all(o[off] != v for o in others):
                return 0x80000000 + off, v
    sys.exit(f"{scene}: no byte tells it apart")


def main():
    jobs = [(s, frames(s)) for s in SCENES] + [(s, frames(s) - 60) for s in MENUS] + [("battle00", 5500)]
    with ThreadPoolExecutor(8) as ex:
        dumps = dict(ex.map(run, dict.fromkeys(jobs)))
    rows = ["# scene\taddr=val\tframes   (written by tools/debug/gen_scenes.py)"]
    for s in SCENES:
        ram = dumps[s, frames(s)]
        if s.startswith(("battle", "script")):
            addr, val = slot_flag(s[:6], s, dumps)
        elif s in ("casino", "keiba"):
            addr, val = exe_flag(f"{s.upper()}.EXE")
        elif s == "town00":
            addr, val = exe_flag("MAIN1.EXE")
        else:
            addr, val = menu_flag(s, dumps)
        rows.append(f"{s}\t{addr:08x}={val:02x}\t{frames(s)}")
    pathlib.Path("tools/debug/scenes.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(len(rows) - 1, "scenes")


if __name__ == "__main__":
    main()
