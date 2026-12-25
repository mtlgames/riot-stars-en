"""The English side of the build: letter pairs, fonts, code caves, and the box every string is assigned to."""
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import boxcheck  # noqa: E402
import font  # noqa: E402
import gfx  # noqa: E402
import gfx_cards  # noqa: E402
import insert  # noqa: E402
import movies  # noqa: E402

TREE = ROOT / "work/tree"
needs_tree = pytest.mark.skipif(not (TREE / "KOUSEI.EXE").is_file() or not insert.ARMIPS.is_file(),
                                reason="needs work/tree and armips")


def test_encode_makes_letter_pairs():
    assert insert.encode("AB", ">") == b"AB"
    assert insert.encode("AB", "<") == b"BA"
    assert insert.encode("ABC", ">") == b"ABC "  # an odd run takes a space
    assert insert.encode("A{nl}B", ">") == b"A \xff\xfeB "


def test_fonts_cover_printable_ascii():
    big, small = font.dialogue_font(), font.small_font()
    assert len(big) == 95 * 15 and len(small) == 95 * 8
    assert not any(big[:15]) and all(any(big[i * 15:i * 15 + 15]) for i in range(1, 95))
    assert font.small_width("Leather Armor") <= 72


def hook_ranges(key):
    """File ranges of one EXE's hooks, caves and patched instructions."""
    eq = {**insert.HOOKS[key], **insert.SMALL[key]}
    ok = [(eq["CAVE"], insert.CAVE_SIZE), (eq["CAVE2"], 920), (eq["CAVE3"], 668), (eq["CALL1"], 4), (eq["CALL2"], 4),
          (eq["CONV"], 8)]
    ok += [(0x80026374, 8)] if key == "slps_008_29" else []  # name entry
    ok += [(0x800279C0, 8)] if key == "keiba" else []  # horse names
    ok += [(eq.get("DRAW1"), 8), (eq.get("DRAW2"), 8)]  # the tile-map drawers, only KOUSEI has them
    ok += [(a, 4) for a in insert.TEXT_CODE.get(key, {})]
    ok += [(0x8004869C, 4)] if key == "kousei" else []  # small.asm: "LV" on the status screen
    return [(a - insert.LOAD, a - insert.LOAD + n) for a, n in ok if a]


@needs_tree
def test_patch_touches_only_known_places(tmp_path):
    """With no English at all, the EXEs differ only in the hooks, the caves and the strings KOUSEI moves."""
    for exe in insert.EXES.values():
        shutil.copy(TREE / exe, tmp_path / exe)
    files = insert.load_script()
    insert.patch_exes(tmp_path, {**files, "small/main1.json": []}, {})
    for key, exe in insert.EXES.items():
        if key == "kousei":
            continue
        old, new = (TREE / exe).read_bytes(), (tmp_path / exe).read_bytes()
        assert len(old) == len(new)
        ok = hook_ranges(key)
        stray = [i for i in range(len(old)) if old[i] != new[i] and not any(a <= i < b for a, b in ok)]
        assert not stray, f"{exe}: writes at {[hex(i + insert.LOAD) for i in stray[:5]]}"


def allow_graphics(masks):
    """Add the bits the redraws may change, read from the TIM headers and the declared rectangles, not from gfx.py's
    drawing: a pixel outside a row's rectangle, or a header byte, stays protected."""
    def word(d, o):
        return struct.unpack_from("<I", d, o)[0]

    for copies, (x, y, w, h), *_ in gfx.ROWS:
        for name, at in copies:
            d = (TREE / name).read_bytes()
            if (name, at) in gfx.TICKER:  # raw 8bpp pixels, no header
                start, stride, bpp, height = at, 256, 8, 8
            else:
                flags = word(d, at + 4)
                assert word(d, at) == 0x10 and flags in (0, 1, 8, 9), f"{name} {at:x}: not an indexed TIM"
                pos = at + 8 + (word(d, at + 8) if flags & 8 else 0)
                stride, height = struct.unpack_from("<HH", d, pos + 8)
                start, stride, bpp = pos + 12, stride * 2, 8 if flags & 1 else 4
            assert x + w <= stride * 8 // bpp and y + h <= height, f"{name} {at:x}: rectangle outside the sheet"
            for j in range(y, y + h):
                for i in range(x, x + w):
                    masks[name][start + j * stride + i * bpp // 8] |= 0xFF if bpp == 8 else 0x0F << (i & 1) * 4
    d = (TREE / "IMDATA/IM.BIN").read_bytes()
    for at in gfx_cards.AT:  # the whole picture and 255 colours of its palette
        assert (word(d, at), word(d, at + 4), word(d, at + 8)) == (0x10, 9, 524), f"card {at:x}: header"
        assert struct.unpack_from("<HH", d, at + 540) == (160, 240), f"card {at:x}: not 320x240"
        for a, n in ((at + 20, 510), (at + 544, 320 * 240)):
            masks["IMDATA/IM.BIN"][a:a + n] = b"\xff" * n


@needs_tree
def test_english_build_writes_only_allowed_ranges(tmp_path):
    """romdiff of the files the full English build touches, but the movies (next test)."""
    names = {*insert.EXES.values(), "TACTICS/HEXMAP.BIN", "IMDATA/SCRIPT.BIN", "IMDATA/IM.BIN",
             *(name for copies, *_ in gfx.ROWS for name, _ in copies)}
    built = tmp_path / "built"
    for name in names:
        (built / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TREE / name, built / name)
    insert.patch_tree(built, lambda e: e["en"])
    assert {p.relative_to(built).as_posix() for p in built.rglob("*") if p.is_file()} == names

    files = insert.load_script()
    allowed = {name: [] for name in names}
    for script, es in files.items():
        kind, _, stem = script.partition("/")
        if kind == "hexmap":
            a = int(es[0]["offset"], 16)
            allowed["TACTICS/HEXMAP.BIN"].append((a, a + insert.HEXMAP_TEXT_MAX))
        elif kind == "script":
            allowed["IMDATA/SCRIPT.BIN"].append((int(es[0]["offset"], 16), (es[0]["slot"] + 1) * insert.SCRIPT_SLOT))
        else:
            exe = insert.EXES[stem.removesuffix(".json")]
            allowed[exe] += [(int(e["offset"], 16), int(e["offset"], 16) + e["len"]) for e in es]
    ptr, pair = insert.refs((TREE / "KOUSEI.EXE").read_bytes())
    for e in files["exe/kousei.json"] + files["small/kousei.json"]:  # moved strings are repointed
        old = insert.LOAD + int(e["offset"], 16)
        allowed["KOUSEI.EXE"] += [(o, o + 4) for o in ptr.get(old, [])]
        allowed["KOUSEI.EXE"] += [(o, o + 2) for both in pair.get(old, []) for o in both]
    allowed["KOUSEI.EXE"] += [(a - insert.LOAD, b - insert.LOAD) for a, b in insert.KOUSEI_SPILL]
    for key, exe in insert.EXES.items():
        allowed[exe] += hook_ranges(key)

    masks = {name: bytearray((TREE / name).stat().st_size) for name in names}  # the bits allowed to change
    for name, spans in allowed.items():
        for a, b in spans:
            masks[name][a:b] = b"\xff" * (b - a)
    allow_graphics(masks)

    for name in sorted(names):
        old, new = (TREE / name).read_bytes(), (built / name).read_bytes()
        assert len(old) == len(new), name
        a, b, ok = (np.frombuffer(x, np.uint8) for x in (old, new, masks[name]))
        stray = [hex(i) for i in np.flatnonzero((a ^ b) & ~ok)]
        assert not stray, f"{name}: {len(stray)} stray bytes at {stray[:5]}"


@needs_tree
def test_movies_change_only_the_named_frames(tmp_path):
    """In the video sectors of the frames movies.py names, only the payload, the length and the copy of the frame header;
    audio sectors and every other frame stay as they were."""
    films = {"OPENING": (2336, 8, movies.OPENING),
             **{f"END{n:02d}": (2048, 0, rows) for n, rows in movies.CREDITS.items()}}
    (tmp_path / "MUSIC").mkdir()
    for stem in films:
        shutil.copy(TREE / f"MUSIC/{stem}.STR", tmp_path / "MUSIC")
    movies.patch(tmp_path)
    for stem, (sector, header, rows) in films.items():
        old, new = ((root / f"MUSIC/{stem}.STR").read_bytes() for root in (TREE, tmp_path))
        assert len(old) == len(new), stem
        ok = np.zeros(len(old), bool)
        for o in range(header, len(old) - 2047, sector):
            magic, kind, _, _, number = struct.unpack_from("<4HI", old, o)
            if (magic, kind) == (0x160, 0x8001) and any(row[0] <= number <= row[1] for row in rows):
                for a, b in ((12, 16), (20, 28), (32, 2048)):
                    ok[o + a:o + b] = True
        changed = np.frombuffer(old, np.uint8) != np.frombuffer(new, np.uint8)
        assert changed.any(), f"{stem}: untouched"
        assert not (changed & ~ok).any(), f"{stem}: stray bytes at {np.flatnonzero(changed & ~ok)[:5]}"


@needs_tree
def test_changed_hook_site_is_refused():
    data = bytearray((TREE / "KOUSEI.EXE").read_bytes())
    insert.check_original(data, "kousei")
    data[0x8002849C - insert.LOAD] ^= 1
    with pytest.raises(AssertionError):
        insert.check_original(data, "kousei")


def test_second_write_to_a_place_is_refused():
    log, data = {}, bytearray(8)
    insert.put(log, data, 0, b"ab")
    insert.put(log, data, 1, b"bc")  # the same byte twice is harmless
    with pytest.raises(AssertionError):
        insert.put(log, data, 2, b"x")


def test_overlong_fixed_text_is_refused():
    e = {"id": "x", "table": "weapons", "len": 20, "jp": "剣\u3000\u3000\u3000\u3000\u3000\u3000\u3000\u3000{nl}"}
    assert len(insert.fixed(e, "Long Sword")) == 10
    with pytest.raises(AssertionError):
        insert.fixed(e, "A sword name over 18")


def test_window_messages_are_closed_and_full_rows_need_no_break():
    e = {"jp": "剣{sep}"}
    assert insert.message(e, "Ten lettrs{nl}{nl}then{nl}more", 10) == "Ten lettrs{nl}then{nl}more{sep}"
    assert insert.message(e, "Nine lett{nl}more", 10) == "Nine lett more{sep}"
    assert insert.message(e, "Kept{sep}", 10) == "Kept{sep}"
    e = {"id": "x", "jp": "いいですか？{nl}　はい　　いいえ{sep}"}  # a full row, so the choice is on the third
    assert insert.message(e, "OK?{nl}  Yes No", 12) == "OK?{nl}{nl}  Yes No{sep}"


def test_terrain_effects_keep_their_keyword():
    """KOUSEI 80028404 decides evade bonus and ambush by the letters 13-18 of this text (insert.TEXT_CODE)."""
    for e in insert.load_script()["exe/kousei.json"]:
        if e.get("table") == "terrain_info" and e["en"]:
            for jp, en in (("回避", "Evad"), ("待伏せ", "Ambush")):
                assert (jp in e["jp"][5:]) == e["en"][12:].startswith(en), e["id"]


def test_menu_rows_are_centred_in_their_window():
    """The battle menu shows 10 of a record's 13 cells: 'Enter Building/Cave' once lost its last letter."""
    for e in insert.load_script()["exe/kousei.json"]:
        if e.get("table") == "battle_menu":
            row = "".join("  " if c == insert.PAD else chr(c >> 8) + chr(c & 255) for c in insert.fixed(e, e["en"])[:-1])
            left, right = len(row) - len(row.lstrip()), 20 - len(row.rstrip())
            assert row.strip() == e["en"] and 0 <= right - left <= 1, row


def test_prices_land_in_their_blanks():
    """MAIN1 8002172c and 8001f778 write a price into the text itself: 6 cells from a fixed cell on (`{nl}` is a cell too)."""
    es = {e["id"]: e for e in insert.load_script()["script/slot_40.json"]}
    for k, at in {"0110": 10, "0114": 16, "0118": 14, "0120": 13, "0220": 16}.items():
        blob = insert.encode(es[f"script_40_{k}"]["en"], ">")
        assert blob[at * 2 - 2:at * 2 + 12] == b"\xff\xfe" + b" " * 12 and blob[at * 2 + 12:].startswith(b" J"), k


def test_every_string_has_a_box():
    rows = [r.split("\t") for r in (ROOT / "docs/boxes.tsv").read_text(encoding="utf-8").splitlines() if r[:1] != "#"]
    known = {r[0] for r in rows}
    used = {box for _, box in boxcheck.boxes(insert.load_script())}
    assert used == known and all(len(r) == 5 for r in rows)


def test_drawn_expands_variables():
    assert boxcheck.drawn("Hey{player:0000}!{nl}Yes", en=True) == "Hey ########!\nYes"
