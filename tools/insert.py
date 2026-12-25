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
import struct
import subprocess
from pathlib import Path

import font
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
# unused code in KOUSEI (tools/deadcode.py) for messages that outgrow their table
KOUSEI_SPILL = [(0x800741A4, 0x80075064), (0x80076120, 0x80076880)]
MOVABLE = {"terrain_info", "victory_conds", "battle_prompts", "item_get", "kousei_memcard", "skill_descs", "ss_skill_prompts"}
UNUSED = {"kousei_kousei_memcard_003"}  # no reference in the EXE: left as is
STREAMS = {"kousei_retreat_quote", "kousei_boss_quote_4"}
CENTRED = {"stages", "battle_menu"}
ROW_CELLS = {"memcard": 16}
PAD = 0x8140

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
            assert len(c) <= w, f"{e['id']}: row {row!r} is over {w} cells"
            codes += c + [PAD] * (w - len(c))
    else:
        codes = codes_le(text)
        if e["table"] in CENTRED:
            codes = [PAD] * ((room - len(codes)) // 2) + codes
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


def move_strings(data, es, en):
    """KOUSEI's variable-length messages: first fit in their own tables, then in unused code; repoint every reference."""
    ptr, pair = refs(data)
    todo = [e for e in es if e.get("table") in MOVABLE and e["status"] != "data" and e["id"] not in UNUSED]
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
        blob = encode(en.get(e["id"], e["jp"]), "<")
        old = LOAD + int(e["offset"], 16)
        assert ptr[old] or pair[old], f"{e['id']}: nothing points at it"
        need = (len(blob) + 3) & ~3
        pool = next((p for p in pools if ((p[1]) - ((p[0] + 3) & ~3)) >= need), None)
        assert pool, f"{e['id']}: no room for {need} bytes"
        off = (pool[0] + 3) & ~3
        data[off:off + len(blob)] = blob
        pool[0] = off + need
        new = LOAD + off
        for o in ptr[old]:
            struct.pack_into("<I", data, o, new)
        for hi_off, lo_off in pair[old]:
            w = struct.unpack_from("<I", data, lo_off)[0]
            hi = new >> 16 if w >> 26 == 13 else (new + 0x8000) >> 16
            lui[hi_off].add(hi)
            struct.pack_into("<H", data, lo_off, new & 0xFFFF)
            struct.pack_into("<H", data, hi_off, hi)
    clash = {hex(LOAD + k): v for k, v in lui.items() if len(v) > 1}
    assert not clash, f"one lui serves two moved strings: {clash}"


def patch_exes(tree, files, en):
    work = tree.parent / "asm"
    work.mkdir(exist_ok=True)
    (work / "font.bin").write_bytes(font.dialogue_font())
    for key, exe in EXES.items():
        path = tree / exe
        data = bytearray(path.read_bytes())
        es = files[f"exe/{key}.json"]
        for table in STREAMS:  # quotes played like a script: only their start is referenced
            run = [e for e in es if e.get("table") == table]
            if run:
                a, size = int(run[0]["offset"], 16), sum(e["len"] for e in run)
                new = b"".join(encode(en.get(e["id"], e["jp"]), "<") for e in run)
                assert len(new) <= size, f"{table}: {len(new)} bytes, room for {size}"
                data[a:a + size] = new.ljust(size, b"\0")
        for e in es:
            if e["id"] in en and e.get("table") not in MOVABLE | STREAMS:
                off = int(e["offset"], 16)
                data[off:off + e["len"]] = pack(fixed(e, en[e["id"]]), "<")
        if key == "kousei":
            move_strings(data, es, en)
        path.write_bytes(data)
        h = HOOKS[key]
        cmd = [str(ARMIPS), str(ROOT / "tools/asm/glyph.asm"), "-erroronwarning", "-strequ", "EXE", str(path), "-strequ", "FONTBIN",
               str(work / "font.bin"), "-equ", "CAVESIZE", str(CAVE_SIZE)]
        for k, v in h.items():
            cmd += ["-equ", k, hex(v)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr


def patch_tree(tree, override=None):
    files = load_script()
    en = english(files, override)
    patch_streams(tree, files, en)
    patch_exes(tree, files, en)
    return len(en)
