"""Show every string that no event plays (names, help texts, messages) in a box of the game and shoot it.

python -X utf8 tools/cards.py OUT_DIR [SET ...] [--cue CUE]     sets: see SETS
Needs the savestates of the same build (tools/boxshots.py; `list` and `shop`: see STATES). OUT_DIR/<set>/ holds the shots and
text.log ("TEXT <hex>", numbers of build/strings.tsv) for textcover.py. Every string goes where the game keeps the one it
replaces, so the game's own code reads, measures and draws it.
"""
import argparse
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boxcheck
import insert
import tour

ROOT = Path(__file__).resolve().parents[1]
PAGE = [("right", 4), ("-", 26)]


def by_box():
    files = insert.load_script()
    en = insert.english(files)
    out = {}
    for e, box in boxcheck.boxes(files):
        if e["id"] in en:
            out.setdefault(box, {}).setdefault(en[e["id"]], e)
    return out, en


def names(boxes, out):
    """every name in the shop's list (MAIN1): 171 at a time over the item names, five to a page"""
    texts = list(dict.fromkeys(t for b in ("unit_name", "class_name", "weapon_name", "skill_name", "item_name") for t in boxes[b]))
    for k in range(0, len(texts), 170):
        part = texts[k:k + 170]
        rec = b"".join(struct.pack("<10H", *(insert.codes_le(t) + [insert.PAD] * 9)[:9], 0xFFFE) for t in part)
        stock = b"".join(struct.pack("<2H", i + 1, 9999) for i in range(len(part)))
        (out / f"names{k}.bin").write_bytes(rec)
        (out / f"stock{k}.bin").write_bytes(stock + bytes(8))
        cards = [(f"n{k + i:04d}", f"8009a32c={len(part):02x}00" if not i else "", PAGE if i else [("-", 30)], 6, part[i:i + 5])
                 for i in range(0, len(part), 5)]
        yield "list", [(0x800730EC, out / f"names{k}.bin"), (0x8016CCE0, out / f"stock{k}.bin")], cards


def keys(spec):
    """"-20 circle6" (the PRESSES of tools/shots.py) -> [("-", 20), ("circle", 6)]"""
    return [(k.rstrip("0123456789"), int(k[len(k.rstrip("0123456789")):])) for k in spec.split()]


def record(e, text):
    return insert.pack(insert.fixed(e, text), "<")


TEXT = 0x80154F40  # KOUSEI's event text: free while a menu is open


def window(boxes, box):
    """(text, poke) of each message of a KOUSEI window, as the build stores it"""
    letters = insert.window_letters(insert.load_script())
    for text, e in boxes[box].items():
        blob = insert.encode(insert.message(e, text, letters[e["id"]]), "<")
        yield text, f"{TEXT:08x}={blob.hex()}"


def table(first, n):  # a pointer table: every entry -> TEXT
    return f"{first:08x}={(struct.pack('<I', TEXT) * n).hex()}"


def closing(cards, press="cross6", wait=40):
    """the same cards with the window closed after each"""
    return [x for c in cards for x in (c, ("", "", keys(press), wait, []))]


def terrain(boxes, out):
    first, again = "cross6 -20 cross6 -20 cross6 -20 up60 -20 left30 -20 triangle6", "triangle6 -30 triangle6"
    yield "battle", [], [(f"t{i:03d}", f"{table(0x800F2978, 256)},{poke}", keys(again if i else first), 25, [t])
                         for i, (t, poke) in enumerate(window(boxes, "terrain_info"))]


def victory(boxes, out):
    item = "801c0d1c=0b,80115934=0000,801157f8=01,80115ddc=00,80116130=01,80115924=05"
    got = [(t, p) for t, p in window(boxes, "victory_cond") if not t.startswith("Victory{nl}")]
    yield "battle", [], closing([(f"v{i:03d}", f"{table(0x800F3998, 45)},{poke},{item}", [], 70, [t])
                                 for i, (t, poke) in enumerate(got)])


def skill(boxes, out):
    yield "skill", [], [(f"s{i:03d}", f"{table(0x800FB400, 37)},{table(0x800FB67C, 11)},{poke}",
                         keys("cross6 -30 triangle6" if i else "-10 circle6 -80 triangle6"), 40, [t])
                        for i, (t, poke) in enumerate(window(boxes, "skill_help"))]


def battle_system(boxes, out):
    """the first question of the battle menu's System window, pointed at each message (lui/addiu at 800305d0)"""
    item = "801c0d1c=0d,80115934=0000,801157f8=01,80115ddc=00,80116130=01,!"
    pair = f"800305d0={TEXT + 0x8000 >> 16 & 255:02x}{TEXT + 0x8000 >> 24:02x},800305d4={TEXT & 255:02x}{TEXT >> 8 & 255:02x}"
    yield "battle", [], closing([(f"b{i:03d}", f"{pair},{poke},{item}", [], 70, [t])
                                 for i, (t, poke) in enumerate(window(boxes, "battle_system"))])


FIRST = "800133dc=00000234"  # MAIN1 800133cc(n) finds text n of slot 40: `andi v0,a0` -> `li v0,0`, always the first one


def help_text(boxes, out):
    got = [(t, insert.encode(t, ">")) for t in boxes["help"]]
    for k in range(0, len(got), 70):
        yield "org", [], closing([(f"h{k + i:03d}", f"{FIRST},800d8068={b.hex()}ffff{',!' if not i else ''}",
                                   keys("-20 triangle6"), 30, [t]) for i, (t, b) in enumerate(got[k:k + 70])], "square6", 24)


def filled(state, box, address, n, press, wait, prefix, live=None, poke=""):
    """every record of a MAIN1 table holds the wanted text. live: keys that make the screen draw it again; else a run each"""
    def cards(boxes, out):
        got = [(t, f"{address:08x}={(record(e, t) * n).hex()}{poke}") for t, e in boxes[box].items()]
        got = [(f"{prefix}{i:03d}", p, keys(live if live and i else press), wait, [t]) for i, (t, p) in enumerate(got)]
        for part in [got] if live else [[c] for c in got]:
            yield state, [], part
    return cards


def horses(boxes, out):
    """the six runners of this savestate get six other names"""
    es = [e for e in insert.load_script()["exe/keiba.json"] if e.get("table") == "horse_names"]
    old = ["Mage McQueen", "Easy Miss", "Clean Grass", "Matiere", "Tetsuzanko", "Thousand Burst"]
    at = [next(e for e in es if e["en"] == t) for t in old]
    names_ = list(boxes["horse_name"])
    for k in range(0, len(names_), 6):
        part = names_[k:k + 6]
        poke = ",".join(f"{insert.LOAD + int(e['offset'], 16):08x}={record(e, t).hex()}" for e, t in zip(at, part))
        yield "keiba", [], [(f"k{k:03d}", poke, [("circle", 4), ("-", 56)] * 14, 60, part)]


def heading(boxes, out):
    """the title of the army screen, whatever the menu"""
    for i, t in enumerate(boxes["organise_heading"]):
        yield "inter", [], [(f"o{i:03d}", f"{FIRST},800d8068={insert.encode(t, '>').hex()}ffff,!",
                             keys("-20 down6 -20 circle6"), 300, [t])]


def lua(v):
    if isinstance(v, (tuple, list)):
        return "{" + ",".join(map(lua, v)) + "}"
    return f"[[{v.as_posix()}]]" if isinstance(v, Path) else f"'{v}'" if isinstance(v, str) else str(v)


MAIN1 = insert.LOAD
SYSTEM = "-20 down6 -20 down6 -20 circle6 -200 circle6"
SETS = {
    "names": names, "terrain": terrain, "victory": victory, "skill": skill, "battle_system": battle_system, "help": help_text,
    "horses": horses, "heading": heading,
    "stages": filled("map", "stage_name", MAIN1 + 0x622A4, 44, "-20 circle6", 200, "g", poke=",80043ee8=05000324,!"),
    "map_places": filled("map", "map_place_name", MAIN1 + 0x62BC0, 87, "-20 up6", 60, "m", live="up6 -30 down6"),
    "places": filled("town", "place_name", MAIN1 + 0x6287C, 41, "-20 right6", 40, "p", live="right6"),
    "memcard": filled("inter", "memcard_msg", MAIN1 + 0x71D44, 18, SYSTEM + " -150 circle6", 250, "c"),
    "chapters": filled("inter", "chapter_title", MAIN1 + 0x6225C, 5, "-20 down6 -20 circle6 -250 cross6", 200, "a"),
}


def run(job):
    n, (state, put, cards), out, cue = job
    d = out / f"r{n}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "vars.lua").write_text(f"PUT={lua(put)}\nCARDS={lua([c[:4] for c in cards])}\n", encoding="utf-8")
    cmd = [sys.executable, "-X", "utf8", "tools/sk.py", "emu.py", cue, "--out", str(d), "--state-in", f"work/ms/{state}.sstate",
           "--script", str(d / "vars.lua"), "--script", "tools/debug/cards.lua", "--frames", "100000", "--timeout", "100"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (d / "run.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    got = []
    cards = [c for c in cards if c[0]]
    for c in cards:
        png = d / f"{c[0]}.png"
        if png.exists():
            png.replace(out / png.name)
            got.append((png.name, c[4]))
    return r.returncode, len(cards), got


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("sets", nargs="*")
    ap.add_argument("--cue", default="build/riot-stars_en.cue")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    boxes, en = by_box()
    number = tour.strings(en)
    tour.write_strings()
    bad = 0
    for name in a.sets or SETS:
        out = ROOT / a.out / name
        out.mkdir(parents=True, exist_ok=True)
        for f in out.glob("*.png"):
            f.unlink()
        jobs = [(n, j, out, a.cue) for n, j in enumerate(SETS[name](boxes, out))]
        with ThreadPoolExecutor(a.jobs) as ex:
            res = list(ex.map(run, jobs))
        got = [g for _, _, gs in res for g in gs]
        want = sum(w for _, w, _ in res)
        (out / "shots.tsv").write_text("".join(f"{p}\t{' | '.join(t)}\n" for p, t in got), encoding="utf-8")
        tour.write_log(out, [number[t] for _, ts in got for t in ts])
        bad += want - len(got)
        print(f"{name}: {len(got)} of {want} shots, exits {[c for c, _, _ in res]}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
