"""Put the English text and the code hooks into an unpacked disc tree. tools/build.py calls patch_tree(tree).

English is ASCII, two letters per 16-bit code (first letter in the high byte; tools/asm/glyph.asm draws the pair in one
cell). In an `en` field:
  - script and KOUSEI message entries carry the tokens of the Japanese ({nl}, {page}, {player:0000}, ...);
  - fixed records (names, labels, menus) are the bare text: padding, centring and the terminator are added here;
  - memory-card messages use {nl} between rows of 16 cells.
Full-width characters still encode through the table (memory-card titles need them).
"""
import collections
import json
import re
import struct
import subprocess
from pathlib import Path

import font
import gfx
import movies
from exeptrs import LOAD, refs
from extract import HEXMAP_SLOT, HEXMAP_TEXT_MAX, HEXMAP_TEXT_OFF, SCRIPT_DESC_SLOT, SCRIPT_HEADER_OFF, SCRIPT_SLOT
from tbl import TOKEN, Table

ROOT = Path(__file__).resolve().parents[1]
ARMIPS = ROOT / "tools/armips/armips.exe"
EXES = {"slps_008_29": "SLPS_008.29", "main1": "MAIN1.EXE", "casino": "CASINO.EXE", "keiba": "KEIBA.EXE",
        "kousei": "KOUSEI.EXE"}
# hook sites (docs/re/text.md §Rendering); CAVE = the same unused 3,028-byte library function in every EXE
HOOKS = {"slps_008_29": dict(KROM=0x8002CD08, CALL1=0x8001E9F0, CALL2=0x8001E9F0, CAVE=0x80050680),
         "main1": dict(KROM=0x8004587C, CALL1=0x8003A578, CALL2=0x8003A578, CAVE=0x800691AC),
         "casino": dict(KROM=0x8002C468, CALL1=0x8002381C, CALL2=0x8002381C, CAVE=0x8004E19C),
         "keiba": dict(KROM=0x8002B51C, CALL1=0x80023ABC, CALL2=0x80023ABC, CAVE=0x80040EA8),
         "kousei": dict(KROM=0x800BD688, CALL1=0x80015DA0, CALL2=0x80015F40, CAVE=0x800E08CC)}
CAVE_SIZE = 3028
# small.asm: CAVE2 (920 bytes) and CAVE3 (668) are two more unused library functions. MAP1/MAP2 = the tile maps that show
# names, with their size in halfwords; LO1/LO2 = the map value of the first tile of each kana block.
_SHEET = dict(KOUSEI=0, LO1=0x61, LO2=0xA7, MAP1N=2402, MAP2N=2402, DRAW1=0, DRAW2=0)
SMALL = {
    "slps_008_29": dict(_SHEET, CAVE2=0x8002EC08, CAVE3=0x8002E958, LOADIMAGE=0x8002F664, DRAWSYNC=0x8002F43C, CONV=0x8001E658,
                        GETCHAR=0x8001E860, OUTROW=0x800A7058, MAP1=0x800EF138, MAP2=0x800F03FC),
    "main1": dict(_SHEET, CAVE2=0x8004777C, CAVE3=0x800474CC, LOADIMAGE=0x800481D8, DRAWSYNC=0x80047FB0, CONV=0x8003A1E0,
                  GETCHAR=0x8003A3E8, OUTROW=0x8009EF60, MAP1=0x800E71F8, MAP2=0x800E84BC),
    "casino": dict(_SHEET, CAVE2=0x8002D094, CAVE3=0x8002CDE4, LOADIMAGE=0x8002DAF0, DRAWSYNC=0x8002D8C8, CONV=0x80023484,
                   GETCHAR=0x8002368C, OUTROW=0x8006BAA0, MAP1=0x800AEB78, MAP2=0x800AFE3C),
    "keiba": dict(_SHEET, CAVE2=0x8002C148, CAVE3=0x8002BE98, LOADIMAGE=0x8002CBA4, DRAWSYNC=0x8002C97C, CONV=0x80023724,
                  GETCHAR=0x8002392C, OUTROW=0x80062800, MAP1=0x800A68F0, MAP2=0x800A7BB4),
    "kousei": dict(KOUSEI=1, LO1=0xA1, LO2=0x67, MAP1=0x801DB2F8, MAP1N=1160, MAP2=0x801650FC, MAP2N=1400, CAVE2=0x800C38F0,
                   CAVE3=0x800C3640, LOADIMAGE=0x800BE2E0, DRAWSYNC=0x800BE0B8, CONV=0x800316F4, DRAW1=0x80030218,
                   DRAW2=0x8004BBF0, GETCHAR=0, OUTROW=0)}
PAD = 0x8140
# code that compares or writes text itself: address -> (old, new) low half of the instruction, or whole word (None: nop)
TEXT_CODE = {
    "main1": {0x800250EC: (6, 8)},  # intermission header: show the 4th cell of "Chapter " (always blank in Japanese)
    "kousei": {  # terrain window one cell wider (12 letters a line): frame 14 -> 16 tiles, text 5 -> 6 cells
        0x80030BB4: (0xE, 0x10), 0x80030BD0: (0xE, 0x10), 0x80030BE4: (5, 6), 0x80030BF4: (5, 6),
        # 80028404 reads the first letters of its second line: 回避＄ = evade bonus, 待伏せ = ambush
        0x80028440: (0xA, 0xC), 0x80028478: (0x89F1, 0x4576), 0x80028488: (0x94F0, 0x6164), 0x8002849C: None,  # "Evad"; the 3rd cell varies
        0x800284B0: (0x91D2, 0x416D), 0x800284C0: (0x959A, 0x6275), 0x800284D4: (0x82B9, 0x7368)},  # "Ambush"
    "keiba": {  # race result, tile numbers: 1着 2着 -> 1ST 2ND, ー -> -, 払い戻し -> Paid, 枚 -> blank (tiles: gfx.py NAMES)
        0x8005F8CE: (0xDF, 0x27D), 0x8005F8D2: (0xDF, 0x27C), 0x80025ED8: (0x70, 0xDF),
        0x8005F8D4: (0x27C, 0x30), 0x8005F8D6: (0xB2, 0x41), 0x8005F8D8: (0x27D, 0x49), 0x8005F8DA: (0xBC, 0x44)},
    "slps_008_29": {  # cheat name わにさん (100,000 jewels) -> Wanisan; default name しゅじんこう -> Hero, twice
        0x8002C0E8: (0x82ED, 0x2057), 0x8002C0F0: (0x82C9, 0x616E), 0x8002C100: (0x82B3, 0x6973), 0x8002C110: (0x82F1, 0x616E),
        **{a + d: v for a in (0x8002B538, 0x8002B5A8) for d, v in {
            0: (0x82B5, 0x4865), 8: (0x82E3, 0x726F), 16: (0x82B6, PAD), 24: (0x82F1, PAD), 32: (0x82B1, PAD),
            40: (0x82A4, PAD)}.items()}},
}
# the original words at every fixed place the build overwrites without reading them: the armips hook sites (besides the
# CALLs, which must be `jal KROM`) and the one instruction TEXT_CODE nops
_PROLOGUE, _DRAW = (0x27BDFFC8, 0xAFBF0034), (0x97AE0010, 0x00073C00)
ORIGINAL = {
    "slps_008_29": {0x8001E658: _PROLOGUE, 0x80026374: (0x03E00008, 0)},
    "main1": {0x8003A1E0: _PROLOGUE},
    "casino": {0x80023484: _PROLOGUE},
    "keiba": {0x80023724: _PROLOGUE, 0x800279C0: (0x00002821, 0x3C088006)},
    "kousei": {0x800316F4: (0x00A03821, 0x00004821), 0x80030218: _DRAW, 0x8004BBF0: _DRAW, 0x8004869C: (0x0C012E0D,),
               0x8002849C: (0x14620003,)},
}
# unused code in KOUSEI (tools/deadcode.py) for messages that outgrow their table
KOUSEI_SPILL = [(0x800741A4, 0x80075064), (0x80076120, 0x80076880)]
MOVABLE = {"terrain_info", "victory_conds", "battle_prompts", "item_get", "kousei_memcard", "skill_descs", "ss_skill_prompts"}
UNUSED = {"kousei_kousei_memcard_003"}  # no reference in the EXE: left as is
CHOICE = re.compile("はい\u3000+いいえ")
STREAMS = {"kousei_retreat_quote", "kousei_boss_quote_4"}
CENTRED = {"stages": 16, "battle_menu": 10}  # table -> cells the window shows (a menu record is 13)
ROW_CELLS = {"memcard": 16}

TABLES = {">": Table.load(ROOT / "tbl/jp_be.tbl"), "<": Table.load(ROOT / "tbl/jp_le.tbl")}


def encode(text, order):
    """Text -> bytes of 16-bit codes: ASCII runs become letter pairs (an odd run gets a trailing space)."""
    out, i, tbl = bytearray(), 0, TABLES[order]
    while i < len(text):
        m = TOKEN.match(text, i)
        if m:
            out += tbl.encode(m[0])
            i = m.end()
            continue
        j = i
        while j < len(text) and " " <= text[j] <= "~" and not TOKEN.match(text, j):
            j += 1
        if j > i:
            run = text[i:j]
            b = (run + " " * (len(run) % 2)).encode("ascii")
            out += b if order == ">" else pack(struct.unpack(f">{len(b) // 2}H", b), order)
        else:
            j = i + 1
            while j < len(text) and not " " <= text[j] <= "~":
                j += 1
            out += tbl.encode(text[i:j])
        i = j
    assert len(out) % 2 == 0, text
    return bytes(out)


def pack(codes, order):
    return struct.pack(f"{order}{len(codes)}H", *codes)


def codes_le(text):
    b = encode(text, "<")
    return list(struct.unpack(f"<{len(b) // 2}H", b))


def load_script():
    out = {}
    for p in sorted((ROOT / "script").rglob("*.json")):
        if p.name != "manifest.json":
            out[p.relative_to(ROOT / "script").as_posix()] = json.loads(p.read_text(encoding="utf-8"))
    return out


def english(files, override=None):
    """id -> English. A string shared by the EXEs is translated once: the first copy with `en` serves all of them."""
    shared, en = {}, {}
    entries = [e for es in files.values() for e in es if e["status"] != "data"]
    text = override or (lambda e: e["en"])
    for e in entries:
        t = text(e)
        if t and e.get("shared"):
            assert shared.setdefault(e["shared"], t) == t, f"{e['id']}: two translations of {e['shared']}"
    for e in entries:
        t = text(e) or shared.get(e.get("shared"))
        if t:
            en[e["id"]] = t
    return en


def fixed(e, text):
    """One fixed-length record: English, padding, and the original's closing codes ({nl}/{sep}/{nul})."""
    n = e["len"] // 2
    tail = []
    old = codes_le(e["jp"])
    while old and (old[-1] >= 0xF000 or old[-1] == 0):
        tail.insert(0, old.pop())
    room = n - len(tail)
    if e["table"] in ROW_CELLS:
        w, codes = ROW_CELLS[e["table"]], []
        for row in text.split("{nl}"):
            c = codes_le(row)
            assert len(c) < w, f"{e['id']}: row {row!r} is over {w - 1} cells, the frame"
            codes += c + [PAD] * (w - len(c))
    else:
        lead = max(0, 2 * CENTRED.get(e["table"], 0) - len(text)) // 2  # in letters, 2 a cell
        codes = [PAD] * (lead // 2) + codes_le(" " * (lead % 2) + text)
    assert len(codes) <= room, f"{e['id']}: {text!r} needs {len(codes)} cells, has {room}"
    return codes + [PAD] * (room - len(codes)) + tail


def patch_streams(tree, files, en):
    for path, prefix, size in (("TACTICS/HEXMAP.BIN", "hexmap/", HEXMAP_SLOT), ("IMDATA/SCRIPT.BIN", "script/", SCRIPT_SLOT)):
        data = bytearray((tree / path).read_bytes())
        for name, es in files.items():
            if not name.startswith(prefix):
                continue
            slot, start = es[0]["slot"], int(es[0]["offset"], 16)
            old_end = int(es[-1]["offset"], 16) + es[-1]["len"]
            new = b"".join(encode(en.get(e["id"], e["jp"]), ">") for e in es)
            if prefix == "hexmap/":
                assert start == slot * size + HEXMAP_TEXT_OFF
                limit = start + HEXMAP_TEXT_MAX
            else:
                assert start == slot * size + (0 if slot == SCRIPT_DESC_SLOT else SCRIPT_HEADER_OFF)
                limit = (slot + 1) * size
            assert start + len(new) <= limit, f"{name}: {len(new)} bytes, room for {limit - start}"
            assert not any(data[old_end:max(old_end, start + len(new))]), f"{name}: grows over data"
            data[start:max(old_end, start + len(new))] = new.ljust(old_end - start, b"\0")
        (tree / path).write_bytes(data)


def message(e, text, letters):
    """A KOUSEI window message as the game needs it. A row that fills the window already moves to the next line, so its
    {nl} goes; the closing {sep}, which translations leave out, comes back (else the game reads on into the next one)."""
    if CHOICE.search(e["jp"]):  # the cursor stays on the row where the Japanese has the choice
        above = sum(len(row) * 2 // letters + 1 for row in e["jp"].split("{nl}")[:-1]) - text.count("{nl}")
        assert above >= 0, f"{e['id']}: {-above} rows too many above the choice"
        text = "{nl}".join([*text.split("{nl}")[:-1], *[""] * above, text.split("{nl}")[-1]])
    out, *rows = text.split("{nl}")
    last = out
    for row in rows:
        odd = " " * (len(last) % 2)
        out += odd + row if len(last + odd) == letters else "{nl}" + row
        last = row
    end = "{sep}" if e["jp"].endswith("{sep}") else ""
    return out if out.endswith(end) else out + end


def window_letters(files):
    """entry id -> letters a line of its box"""
    import boxcheck  # it imports this module
    rows = [line.split("\t") for line in (ROOT / "docs/boxes.tsv").read_text(encoding="utf-8").splitlines() if line[:1] != "#"]
    wide = {r[0]: r[2] for r in rows}
    return {e["id"]: int(wide[box]) for e, box in boxcheck.boxes(files) if e.get("table") in MOVABLE}


def put(log, data, off, blob):
    """Write blob at off, refusing to change what an earlier write put there."""
    for i, b in enumerate(blob, off):
        assert log.setdefault(i, b) == b, f"two writes at {LOAD + i:x}"
    data[off:off + len(blob)] = blob


def check_original(data, key):
    jal = 0x0C000000 | HOOKS[key]["KROM"] >> 2 & 0x3FFFFFF
    sites = {HOOKS[key]["CALL1"]: (jal,), HOOKS[key]["CALL2"]: (jal,), **ORIGINAL[key]}
    for addr, words in sites.items():
        assert struct.unpack_from(f"<{len(words)}I", data, addr - LOAD) == words, f"{key} {addr:x}: not the hooked code"


def move_strings(log, data, es, en, small, letters):
    """KOUSEI's variable-length messages: first fit in their own tables, then in unused code; repoint every reference."""
    ptr, pair = refs(data)
    todo = [e for e in es if e.get("table") in MOVABLE and e["status"] != "data" and e["id"] not in UNUSED]
    todo += [e for e in small if e["en"]]
    pools = []
    for e in sorted(todo, key=lambda e: int(e["offset"], 16)):
        a, b = int(e["offset"], 16), int(e["offset"], 16) + e["len"]
        if pools and pools[-1][1] == a:
            pools[-1][1] = b
        else:
            pools.append([a, b])
    pools += [[lo - LOAD, hi - LOAD] for lo, hi in KOUSEI_SPILL]
    lui = collections.defaultdict(set)  # lui offset -> new high halves (must agree)
    for e in sorted(todo, key=lambda e: -e["len"]):
        if e["table"] == "small":  # one byte per 8x8 tile, NUL-ended; shift = the call subtracts 0x40 (it wrote hiragana)
            assert re.fullmatch(r"[A-Z ]+", e["en"]), f"{e['id']}: the byte font has capitals only"
            blob = bytes(ord(c) + 0x40 * (e["shift"] and c != " ") for c in e["en"]) + b"\0"
        else:
            blob = encode(message(e, en[e["id"]], letters[e["id"]]) if e["id"] in en else e["jp"], "<")
            assert e["table"] != "item_get" or len(blob) <= 24, f"{e['id']}: the game copies 24 bytes, codes included"
        old = LOAD + int(e["offset"], 16)
        assert ptr[old] or pair[old], f"{e['id']}: nothing points at it"
        need = (len(blob) + 3) & ~3
        pool = next((p for p in pools if ((p[1]) - ((p[0] + 3) & ~3)) >= need), None)
        assert pool, f"{e['id']}: no room for {need} bytes"
        off = (pool[0] + 3) & ~3
        put(log, data, off, blob)
        pool[0] = off + need
        new = LOAD + off
        for o in ptr[old]:
            put(log, data, o, struct.pack("<I", new))
        for hi_off, lo_off in pair[old]:
            w = struct.unpack_from("<I", data, lo_off)[0]
            hi = new >> 16 if w >> 26 == 13 else (new + 0x8000) >> 16
            lui[hi_off].add(hi)
            put(log, data, lo_off, struct.pack("<H", new & 0xFFFF))
            put(log, data, hi_off, struct.pack("<H", hi))
    clash = {hex(LOAD + k): v for k, v in lui.items() if len(v) > 1}
    assert not clash, f"one lui serves two moved strings: {clash}"


def patch_exes(tree, files, en):
    work = tree.parent / "asm"
    work.mkdir(exist_ok=True)
    (work / "font.bin").write_bytes(font.dialogue_font())
    (work / "small.bin").write_bytes(font.small_font())
    for key, exe in EXES.items():
        path = tree / exe
        data, log = bytearray(path.read_bytes()), {}
        check_original(data, key)
        es = files[f"exe/{key}.json"]
        for table in STREAMS:  # quotes played like a script: only their start is referenced
            run = [e for e in es if e.get("table") == table]
            if run:
                a, size = int(run[0]["offset"], 16), sum(e["len"] for e in run)
                new = b"".join(encode(en.get(e["id"], e["jp"]), "<") for e in run)
                assert len(new) <= size, f"{table}: {len(new)} bytes, room for {size}"
                put(log, data, a, new.ljust(size, b"\0"))
        for e in es:
            if e["id"] in en and e.get("table") not in MOVABLE | STREAMS:
                blob = pack(fixed(e, en[e["id"]]), "<")
                assert len(blob) == e["len"], f"{e['id']}: {len(blob)} bytes, record of {e['len']}"
                put(log, data, int(e["offset"], 16), blob)
        for e in files.get("small/main1.json", []) if key == "main1" else []:  # 8x8 tile indexes, one halfword each
            off, n = int(e["offset"], 16), e["len"] // 2
            assert len(e["en"]) <= n, f"{e['id']}: over {n} tiles"
            put(log, data, off, struct.pack(f"<{n}H", *(ord(c) - 0x20 for c in e["en"].ljust(n))))
        if key == "kousei":
            move_strings(log, data,es, en, files["small/kousei.json"], window_letters(files))
        for addr, change in TEXT_CODE.get(key, {}).items():
            if change:
                assert struct.unpack_from("<H", data, addr - LOAD)[0] == change[0], f"{exe} {addr:x}: not the text code"
            put(log, data, addr - LOAD, struct.pack("<H", change[1]) if change else bytes(4))
        path.write_bytes(data)
        cmd = [str(ARMIPS), "glyph.asm", "-erroronwarning", "-strequ", "EXE", str(path), "-strequ", "FONTBIN",
               str(work / "font.bin"), "-strequ", "SFONTBIN", str(work / "small.bin"), "-equ", "CAVESIZE", str(CAVE_SIZE)]
        # name entry (SLPS only): NAMEEND = its final `jr ra`, HERO = the 7-cell name in the shared block
        name = dict(NAMEEND=0x80026374, HERO=0x800F16CE) if key == "slps_008_29" else dict(NAMEEND=0, HERO=0)
        name |= dict(HORSE=0x800279C0, HORSES=0x8005216C) if key == "keiba" else dict(HORSE=0, HORSES=0)
        for k, v in {**HOOKS[key], **SMALL[key], **name}.items():
            cmd += ["-equ", k, hex(v)]
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, cwd=ROOT / "tools/asm")
        assert r.returncode == 0, r.stdout + r.stderr
        built = path.read_bytes()
        lost = [hex(LOAD + i) for i, b in log.items() if built[i] != b]
        assert not lost, f"{exe}: armips wrote over text at {lost[:5]}"


def patch_tree(tree, override=None):
    files = load_script()
    en = english(files, override)
    patch_streams(tree, files, en)
    patch_exes(tree, files, en)
    gfx.patch(tree)
    if override is None:  # test builds do without the movies
        movies.patch(tree)
    return len(en)
