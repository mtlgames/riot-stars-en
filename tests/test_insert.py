"""The English side of the build: letter pairs, fonts, code caves, and the box every string is assigned to."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import boxcheck  # noqa: E402
import font  # noqa: E402
import gfx  # noqa: E402
import insert  # noqa: E402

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
          (eq["CONV"], 8), (0x80026374, 8), (0x800279C0, 8)]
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


@needs_tree
def test_english_build_writes_only_allowed_ranges(tmp_path):
    """romdiff of the files the full English build touches. Movies (override given) are not covered."""
    names = {*insert.EXES.values(), "TACTICS/HEXMAP.BIN", "IMDATA/SCRIPT.BIN", "IMDATA/IM.BIN",
             *(name for copies, *_ in gfx.ROWS for name, _ in copies)}
    built, art = tmp_path / "built", tmp_path / "art"
    for tree in (built, art):
        for name in names:
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(TREE / name, tree / name)
    gfx.patch(art)  # the drawn rectangles: gfx.draw asserts that each stays inside its own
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

    for name in sorted(names):
        old, new, drawn = (TREE / name).read_bytes(), (built / name).read_bytes(), (art / name).read_bytes()
        assert len(old) == len(new), name
        ok = bytearray(a != b for a, b in zip(old, drawn))
        for a, b in allowed[name]:
            ok[a:b] = b"\1" * (b - a)
        stray = [hex(i) for i, (a, b) in enumerate(zip(old, new)) if a != b and not ok[i]]
        assert not stray, f"{name}: {len(stray)} stray bytes at {stray[:5]}"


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
    """KOUSEI 80028404 decides evade bonus and ambush by the letters 11-16 of this text (insert.TEXT_CODE)."""
    for e in insert.load_script()["exe/kousei.json"]:
        if e.get("table") == "terrain_info" and e["en"]:
            for jp, en in (("回避", "Evad"), ("待伏せ", "Ambush")):
                assert (jp in e["jp"][5:]) == e["en"][10:].startswith(en), e["id"]


def test_every_string_has_a_box():
    rows = [r.split("\t") for r in (ROOT / "docs/boxes.tsv").read_text(encoding="utf-8").splitlines() if r[:1] != "#"]
    known = {r[0] for r in rows}
    used = {box for _, box in boxcheck.boxes(insert.load_script())}
    assert used == known and all(len(r) == 5 for r in rows)


def test_drawn_expands_variables():
    assert boxcheck.drawn("Hey{player:0000}!{nl}Yes", en=True) == "Hey ########!\nYes"
