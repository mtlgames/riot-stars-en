"""Show every string that no event plays (names, help texts, messages) in a box of the game and shoot it.

python -X utf8 tools/cards.py OUT_DIR [SET ...] [--cue CUE]     sets: see SETS
Needs the savestates of the same build (tools/boxshots.py --states). OUT_DIR/<set>/ holds the shots and
text/log.txt ("TEXT <hex>", numbers of build/strings.tsv) for textcover.py. Every string goes where the game keeps the one it
replaces, so the game's own code reads, measures and draws it.
"""
import argparse
import hashlib
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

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
    return [(m[1], int(m[2])) for m in (re.fullmatch(r"([lr][12]|[a-z]+|-)(\d+)", k) for k in spec.split())]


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
    item = "801c0d1c=0b,80115934=0000,801157f8=01,80115ddc=00,80116130=01,80115f30=ff,80115924="
    got = [(t, p) for t, p in window(boxes, "victory_cond") if not t.startswith("Victory{nl}")]
    stage = {t: int(e["id"][-3:]) for t, e in boxes["victory_cond"].items()}  # its bonus prizes are drawn beside the text
    yield "battle", [], closing([(f"v{stage[t]:03d}", f"{table(0x800F3998, 45)},{poke},{item}{stage[t]:02x}", [], 70, [t])
                                 for t, poke in got])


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


def heading(boxes, out):
    """the title of the army screen, whatever the menu"""
    for i, t in enumerate(boxes["organise_heading"]):
        yield "inter", [], [(f"o{i:03d}", f"{FIRST},800d8068={insert.encode(t, '>').hex()}ffff,!",
                             keys("-20 down6 -20 circle6"), 300, [t])]


def quotes(boxes, out):
    """the battle quotes kept in KOUSEI.EXE, played as event 0 (docs/re/engine.md, Forcing events)"""
    start = ("8006314c=0800e00301000234,8006575c=0800e003ffff0224,801dc784=" + struct.pack("<I", TEXT).hex() + ",80116130=01,801f74c4=0000,!")
    lead, end = struct.pack("<7H", 0xFA10, 0, 0, 0xFCB0, 0, 0, 0xFC50), struct.pack("<2H", 0xFC30, 0xFFFF)
    es = [e for e in insert.load_script()["exe/kousei.json"] if e.get("table") in ("kousei_retreat_quote", "kousei_boss_quote_4")]
    for i, e in enumerate(e for e in es if e["en"] and e["kind"] == "dialogue"):
        ev = lead + insert.encode(e["en"], "<") + end
        more = [(f"q{i}{chr(98 + n)}", "", keys("circle6"), 150, []) for n in range(e["en"].count("{page}"))]
        yield "battle", [], [(f"q{i}a", f"{TEXT:08x}={ev.hex()},{start}", [], 150, [e["en"]])] + more


def chapter_cards(boxes, out):
    """the five pictures of IM.BIN: `FFCB n` in a town event, as slot 41 does before each chapter"""
    for n in range(1, 6):
        ev = struct.pack(">17H", 0xFFCF, 0xFFCE, 0, 0xFFCB, n, 0xFC50, 0xFFFD, 0xFC51, 0xFFFD, 0xFFD2, 0, 0xFFD2, 0x14, 0xFFCA, 0x50,
                         0xFC30, 0xFFFF)
        yield "town0", [], [(f"card{n}", f"800d83ec={ev.hex()},8002e508=01000234,8009a2f0=ec830d80,8009a284=0200,!", [], 240, [])]


def graphics(boxes, out):
    """the words drawn as pictures that no other set shows: attack popups, blackjack, race (KEIBA, TRUMP, INICHR, EFFECT)"""
    yield "battle", [], [("popups", "801157d4=01,80115980=01,80115a0c=00000000,80116130=1e,80115de8=00,80116094=08", [], 40, [])]
    yield "map", [], [
        ("casino", "80043ee8=f5d9000c06000424,!", keys("-20 circle12 -1230 circle6"), 180, []),
        ("", "", keys("down6 -30 circle6 -200 circle6 -100 circle6"), 420, []),
        ("blackjack", "8002851c=0800e00301000224,80068d78=64000000,80068c84=64000000,!", [], 5, []),
        ("double", "80068d6c=0700", [], 250, [])]
    yield "keiba", [], [("race_menu", "", keys("-60"), 30, []), ("race_bet", "", keys("circle6 -60 circle6 -60 circle6"), 330, []),
                        ("race_ticker", "", keys("-60"), 40, []), ("race_run", "", keys("start6"), 250, []),
                        ("race_flag", "", [], 830, []), ("race_result", "", [], 520, [])]


def battle_menu(boxes, out):
    """the one-line battle menu, all 16 pointers (800f5cb0) on the same row"""
    for i, (t, e) in enumerate(boxes["battle_menu"].items()):
        at = struct.pack("<I", insert.LOAD + int(e["offset"], 16)).hex()
        yield "battle", [], [(f"b{i:02d}", f"800f5cb0={at * 16}", keys("cross6 -40 circle6"), 40, [t])]


STOCK = "{}=" + struct.pack("<6H", 164, 139, 161, 147, 138, 116).hex() * 33 + "a400a400"  # 200 items, the widest names


def screens(boxes, out):
    """prompts and menus on their own screens; the texts are listed by id"""
    en = insert.english(insert.load_script())
    ids = lambda pre, *ns: [en[pre + n] for n in ns]
    prompt = lambda *ns: ids("kousei_battle_prompts_", *ns)
    small, title, save = "kousei_small_", "slps_008_29_title_and_name_", "casino_save_"
    item = "801c0d1c={},80115934=0000,801157f8=01,80115ddc=00,80116130=01"
    deploy, leave = "80116130=00,80115f34=00,80115e00=00", "80116130=03,801163a0=0100"
    pair = f"800549d0={TEXT + 0x8000 >> 16 & 255:02x}{TEXT + 0x8000 >> 24:02x},800549d4={TEXT & 255:02x}{TEXT >> 8 & 255:02x}"
    kept = dict(window(boxes, "item_full"))[en["kousei_battle_prompts_012"]]
    saving = f"{SYSTEM} -150 circle6 -100 left6 -20"
    one = [
        ("victory", "battle", item.format("0b") + ",80115924=05", "", 70, prompt("000")),
        ("options", "battle", item.format("0c"), "", 180, prompt("001")),
        ("deploy", "battle", deploy, "", 140, ids(small, "unit", "map", "game", "place", "cancel", "info", "view", "start")),
        ("formation", "battle", "80116130=2a", "", 90, []),
        ("status", "battle", "80116130=28", "", 200, ids(small, "merit")),
        ("item_full", "battle", STOCK.format("8015f07e") + ",80116130=02", "", 200, prompt("006")),
        ("item_sure", "battle", STOCK.format("8015f07e") + ",80116130=02", "-120 circle6", 100, prompt("007")),
        ("item_keep", "battle", f"{STOCK.format('8015f07e')},{pair},{kept},80116130=02,!", "", 200, prompt("012")),
        ("leave_hero", "battle", leave, "", 120, prompt("008")),
        ("leave_cargo", "battle", leave + ",80166fbf=05", "", 120, prompt("011")),
        ("leave_next", "battle", "80053cac=0800e00300000000,801156ec=0100,80116130=03,!", "", 120, prompt("009")),
        ("leave", "battle", "80116130=03", "", 150, prompt("010")),
        ("item_get", "battle", "8003a0b0=0800e00305000224,80115c8c=0500,80116130=5a,!", "", 250, ids("kousei_item_get_", "000")),
        ("title_menu", "title", "", "", 60, ids(title, "menu_continue", "menu_intermission", "menu_new_game", "menu_return_title")),
        ("load", "title", "", "-60 down6 -20 circle6 -260 circle6", 80, ids(save, "prompts_001")),
        ("save", "inter", "", SYSTEM, 250, ids(save, "prompts_000", "labels_file1", "labels_file2")),
        ("system", "inter", "", "-20 down6 -20 down6 -20 circle6", 200, ids("script_40_", "0008")),
        ("chapter", "inter", "", "", 60, ids("casino_chapters_", "000")),
    ]
    for name, state, poke, press, wait, texts in one:
        yield state, [], [(name, poke, keys(press), wait, texts)]
    yield "battle", [], [("", deploy, [], 60, []), ("deploy_hero", "80115e00=0f", [], 50, prompt("004"))]
    yield "battle", [], [("", deploy, [], 60, []), ("deploy_sure", "80115e00=03", [], 50, prompt("003"))]
    yield "title", [], [("name_entry", "", keys("-60 down6 -12 down6 -20 circle6 -260"), 60,
                         ids(title, "name_prompt") + ids("slps_008_29_name_entry_grid_", "000", "001", "002", "003", "004")),
                        ("name_small", "", keys("circle6 -20 r16"), 60, []),
                        ("name_sure", "", keys("start6 -20 circle6"), 60, ids(title, "name_confirm", "name_yes", "name_no"))]
    # the save's own title, read back by the file list: prologue, chapter 5 stage 11, letters that do not exist
    for name, poke, label in (("intro", "", "prologue_clear"), ("clear", "800e97b0=01000000,800e97b6=05000b00", "clear_fmt")):
        yield "inter", [], [(f"saved_{name}", poke, keys(saving + " circle6 -900 circle6"), 280, ids(save, "labels_" + label))]
    # as if the title held letters that do not exist: MAIN1's checks (bne at 80042158, ..) -> nop
    skip = ",".join(f"{a:08x}=00000000" for a in (0x80042158, 0x800421C4, 0x800422FC)) + ",!"
    yield "inter", [], [("", "", keys(saving + " circle6"), 950, []),
                        ("saved_damaged", skip, keys("circle6"), 280, ids(save, "labels_corrupt"))]


def army(boxes, out):
    """the army screen with rows of numbers: 25 characters (0x78 bytes each at 800e9f0c) at level 10, hurt, rich or poor"""
    people = lambda *f: ",".join(f"{0x800E9F0C + i * 0x78 + o:08x}={v}" for i in range(25) for o, v in f)
    hurt, best, rich, poor = (2, "0a00"), (6, "6300" * 7), "800e97d8=3f420f00", "800e97d8=05000000"
    # the widest names: Green Gem Sword, Thunder Mail +2; Thunder Sphere, Barrier Shield, .. at level 4
    wide = people((2, "6200"), best, (0x16, "19007400"), (0x1C, "11001700230015000d0004000400040004000400"))
    stock = STOCK.format("800ec07e")
    hp, right = (0x32, "0300"), " -12 right6"
    heal, up = "-20" + right * 7 + " -30 circle6", "-20 right6 -30 circle6"
    change = up + " -18" + right * 3 + " -30 circle6 -60 circle6 -60 "
    learn = "8001a914=0800e00301000224,8001a4a4=0800e00306000224,!"
    for name, poke, press, wait in [
        ("rich", f"{people((2, '6200'), best)},{rich}", "", 100),
        ("status", f"{people((2, '6200'), best)},{rich}", "-20 circle6 -60 circle6 -60 circle6 -30 triangle6 -60 circle6", 150),
        ("heal_all", f"{people(hurt, hp)},{rich}", heal + " -40 circle6", 80),
        ("heal_poor", f"{people(hurt, hp)},{poor}", heal + " -40 circle6", 80),
        ("heal_one", f"{people(hurt, hp)},{rich}", heal + " -20 right6 -12 right6 -40 circle6 -60 circle6 -60 circle6", 80),
        ("up_all", f"{people(hurt, best)},{rich}", up + " -30 circle6 -60 circle6", 80),
        ("up_one", f"{people(hurt)},{rich}", up + " -30 right6 -60 circle6 -60 circle6 -60 circle6", 80),
        ("up_poor", f"{people(hurt)},{poor}", up + " -30 right6 -60 circle6 -60 circle6 -60 circle6", 80),
        ("up_row", f"{people(hurt)},{rich}", up + " -30 right6 -12 right6 -60 circle6 -60 circle6 -60 circle6 -60 circle6", 80),
        ("change_no", rich, change + "circle6 -60 circle6", 40),
        ("change", f"{people(hurt)},{rich}", change + "circle6", 130),
        ("change_sure", f"{people(hurt)},{rich}", change + "circle6 -60 circle6 -60 circle6", 60),
        ("change_done", f"{people(hurt)},{rich}", change + "circle6 -60 circle6 -60 circle6 -60 circle6", 300),
        ("item_none", rich, "-20" + right * 8 + " -30 circle6 -18" + right * 3 + " -40 circle6", 80),
        ("item_use", f"{stock},{rich}", "-20" + right * 8 + " -30 circle6 -40 circle6 -60 circle6", 120),
        ("item_wear", f"{stock},{rich}", "-20" + right * 8 + " -30 circle6 -20 right6 -40 circle6 -60 circle6 -60 circle6", 120),
        ("item_drop", f"{stock},{rich}", "-20" + right * 8 + " -30 circle6 -18" + right * 3 + " -40 circle6 -60 circle6 -60 circle6", 120),
        ("wide_units", f"{wide},{rich}", "-20 circle6 -60 circle6", 100),
        ("wide_status", f"{wide},{rich}", "-20 circle6 -60 circle6 -60 circle6 -30 triangle6 -60 circle6", 150),
    ]:
        yield "org", [], [(name, poke, keys(press), wait, [])]
    # "learned" stays for 30 frames only: a shot every 10
    yield "org", [], [("", f"{people(hurt, best)},{rich},{learn}", keys(up + " -30 circle6 -60 circle6 -60 circle6"), 1, [])] + [
        (f"learned{i:02d}", "", [], 10, []) for i in range(24)]


def lua(v):
    if isinstance(v, (tuple, list)):
        return "{" + ",".join(map(lua, v)) + "}"
    return f"[[{v.as_posix()}]]" if isinstance(v, Path) else f"'{v}'" if isinstance(v, str) else str(v)


MAIN1 = insert.LOAD
SYSTEM = "-20 down6 -20 down6 -20 circle6 -200 circle6"
SETS = {
    "names": names, "terrain": terrain, "victory": victory, "skill": skill, "battle_system": battle_system, "help": help_text,
    "horses": filled("keiba", "horse_name", MAIN1 + 0x4296C, 29, "circle4 -56 " * 14, 60, "k"),  # the runners are drawn by lot
    "heading": heading, "quotes": quotes, "battle_menu": battle_menu, "screens": screens, "army": army,
    "chapter_cards": chapter_cards, "graphics": graphics,
    "stages": filled("map", "stage_name", MAIN1 + 0x622A4, 44, "-20 circle12", 200, "g", poke=",80043ee8=05000324,!"),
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


def unproven(got, pixels):
    """(shots that count, names of those that don't): one picture under two different texts proves neither"""
    texts = {}
    for png, t in got:
        texts.setdefault(pixels(png), set()).add(tuple(t) or re.sub(r"\d*\.png$", "", png))  # no text: its name, less the number of a film's frame
    bad = [png for png, _ in got if len(texts[pixels(png)]) > 1]
    return [g for g in got if g[0] not in bad], bad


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
        want = sum(w for _, w, _ in res)
        got, same = unproven([g for _, _, gs in res for g in gs], lambda p: hashlib.sha1(Image.open(out / p).convert("RGB").tobytes()).digest())
        if same:
            print(f"{name}: {len(same)} shots look like another text's shot, not counted (wrong state? boxshots.py --intro):", *same[:5])
        (out / "shots.tsv").write_text("".join(f"{p}\t{' | '.join(t)}\n" for p, t in got), encoding="utf-8")
        tour.write_log(out, [number[t] for _, ts in got for t in ts])
        bad += want - len(got)
        print(f"{name}: {len(got)} of {want} shots, exits {[c for c, _, _ in res]}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
