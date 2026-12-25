"""Extract all Riot Stars (SLPS-00829) Japanese text containers into script/ JSON.

Usage:
    python -X utf8 tools/extract.py [--tree work/tree] [--out script] [--force]

Produces lossless, word-aligned JSON using tbl/jp_be.tbl (HEXMAP.BIN, SCRIPT.BIN) and
tbl/jp_le.tbl (all 5 PS-X EXEs). Concatenating tbl.encode(entry["jp"]) across every entry
in a slot or table reproduces the original bytes exactly.

Never clobbers existing translated `en` fields unless --force is passed.
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from tbl import Table  # noqa: E402

HEXMAP_SLOT = 0x2A800
HEXMAP_TEXT_OFF = 0x25000
HEXMAP_TEXT_MAX = 0x2000
HEXMAP_SLOTS = 44

SCRIPT_SLOT = 0xA000
SCRIPT_HEADER_OFF = 0x384
SCRIPT_SLOTS = 44
SCRIPT_DESC_SLOT = 40  # slot 40 has no 50x18B FFFC header records


def sha1_bytes(data):
    return hashlib.sha1(data).hexdigest()


def is_cp932_word(w):
    return 0x8140 <= w < 0xF000 and (
        (0x81 <= (w >> 8) <= 0x9F or 0xE0 <= (w >> 8) <= 0xEF)
        and 0x40 <= (w & 0xFF) <= 0xFC
        and (w & 0xFF) != 0x7F
    )


def decode_be_word(tbl, data, off):
    """Decode one word (or multi-word BE control: FC00, FFEC, FCA6) keeping 2-byte alignment."""
    w = struct.unpack_from(">H", data, off)[0]
    if w == 0xFCA6 and off + 6 <= len(data):
        text, used = tbl.decode(data, off, length=6)
        return w, used, text, False
    if w in (0xFC00, 0xFFEC) and off + 4 <= len(data):
        text, used = tbl.decode(data, off, length=4)
        return w, used, text, True  # player name inline in dialogue
    text, used = tbl.decode(data, off, length=2)
    is_text = is_cp932_word(w) and not text.startswith("[")
    if is_cp932_word(w):
        is_text = True
    return w, used, text, is_text


def decode_le_range(tbl, data, start, end):
    """Decode an even-length LE word range word-by-word (never desyncs to odd offsets)."""
    assert (end - start) % 2 == 0, (hex(start), hex(end))
    out = []
    for off in range(start, end, 2):
        text, used = tbl.decode(data, off, length=2)
        assert used == 2
        out.append(text)
    return "".join(out)


def find_be_stream_end(data, start, limit):
    """Find the end (exclusive) of a BE script stream ending in FF00 followed by zeros."""
    end = limit
    while end > start and struct.unpack_from(">H", data, end - 2)[0] == 0:
        end -= 2
    assert end > start and struct.unpack_from(">H", data, end - 2)[0] == 0xFF00, (
        f"stream {start:#x}..{limit:#x} does not end with FF00 (got {struct.unpack_from('>H', data, end - 2)[0]:#x})"
    )
    return end


def split_be_stream(tbl, data, start, end, id_prefix, container, slot, group, respect_fca6=True):
    """Split a BE script stream into contiguous dialogue and control entries.

    Tracks `seg` (the 0-based FFFF-separated segment index matching the engine's pointer table;
    HEXMAP skips FFFF inside FCA6's 4-byte args per KOUSEI 0x800655A4).
    Line breaks (FFFE) and page breaks (FCC0) directly inside or adjacent to dialogue stay with
    the dialogue entry so translators see full pages with exact line/page breaks.
    """
    tokens = []  # (off, byte_len, word, decoded_text, is_text, is_break, is_sep)
    off = start
    while off < end:
        w, used, text, is_text = decode_be_word(tbl, data, off)
        is_break = w in (0xFFFE, 0xFCC0)
        is_sep = (w == 0xFFFF) and (not respect_fca6 or used == 2)
        tokens.append((off, used, w, text, is_text, is_break, is_sep))
        off += used
    assert off == end

    # Mark break tokens (FFFE/FCC0) as dialogue if they bridge or trail/lead a dialogue run
    # (specifically: if inside a speaker block without hitting a control word other than FFFE/FCC0).
    is_dlg = [t[4] for t in tokens]
    i = 0
    n = len(tokens)
    while i < n:
        if tokens[i][5]:  # FFFE / FCC0
            j = i
            while j < n and tokens[j][5]:
                j += 1
            left_text = i > 0 and is_dlg[i - 1]
            right_text = j < n and is_dlg[j]
            if left_text or right_text:
                for k in range(i, j):
                    is_dlg[k] = True
            i = j
        else:
            i += 1

    entries = []
    seg = 0
    i = 0
    idx = 0
    while i < n:
        kind = "dialogue" if is_dlg[i] else "control"
        cur_seg = seg
        start_off = tokens[i][0]
        parts = []
        byte_len = 0
        # Split on kind change OR after a segment separator (so each FFFF ends its entry)
        while i < n and ("dialogue" if is_dlg[i] else "control") == kind:
            parts.append(tokens[i][3])
            byte_len += tokens[i][1]
            is_sep = tokens[i][6]
            i += 1
            if is_sep:
                seg += 1
                break
        jp = "".join(parts)
        raw = data[start_off:start_off + byte_len]
        assert tbl.encode(jp) == raw, f"roundtrip mismatch at {start_off:#x}"
        entry = {
            "id": f"{id_prefix}_{idx:04d}",
            "container": container,
            "slot": slot,
            "seg": cur_seg,
            "offset": f"0x{start_off:x}",
            "len": byte_len,
            "kind": kind,
            "group": group if kind == "dialogue" else "control",
            "ptr": None,
            "jp": jp,
            "en": "",
            "max": None,
            "status": "todo" if kind == "dialogue" else "data",
            "notes": "",
        }
        entries.append(entry)
        idx += 1
    return entries


def split_le_script_stream(tbl, data, start, end, id_prefix, container, group):
    """Split an embedded LE mini-script (e.g., KOUSEI battle quotes) into dialogue/control entries."""
    # Byte-swap temporarily to reuse the BE control-word logic cleanly, then re-decode each span with LE tbl
    swapped = bytearray(end - start)
    for i in range(0, end - start, 2):
        swapped[i] = data[start + i + 1]
        swapped[i + 1] = data[start + i]

    tokens = []
    pos = 0
    while pos < len(swapped):
        w = struct.unpack_from(">H", swapped, pos)[0]
        is_text = is_cp932_word(w)
        is_break = w in (0xFFFE, 0xFCC0)
        tokens.append((start + pos, 2, w, is_text, is_break))
        pos += 2

    is_dlg = [t[3] for t in tokens]
    i, n = 0, len(tokens)
    while i < n:
        if tokens[i][4]:
            j = i
            while j < n and tokens[j][4]:
                j += 1
            if (i > 0 and is_dlg[i - 1]) or (j < n and is_dlg[j]):
                for k in range(i, j):
                    is_dlg[k] = True
            i = j
        else:
            i += 1

    entries = []
    i = 0
    idx = 0
    while i < n:
        kind = "dialogue" if is_dlg[i] else "control"
        s_off = tokens[i][0]
        byte_len = 0
        while i < n and ("dialogue" if is_dlg[i] else "control") == kind:
            byte_len += tokens[i][1]
            i += 1
        jp = decode_le_range(tbl, data, s_off, s_off + byte_len)
        assert tbl.encode(jp) == data[s_off:s_off + byte_len]
        entries.append({
            "id": f"{id_prefix}_{idx:04d}",
            "container": container,
            "table": id_prefix,
            "offset": f"0x{s_off:x}",
            "len": byte_len,
            "kind": kind,
            "group": group if kind == "dialogue" else "control",
            "ptr": None,
            "pad": None,
            "term": None,
            "jp": jp,
            "en": "",
            "max": None,
            "status": "todo" if kind == "dialogue" else "data",
            "notes": "",
        })
        idx += 1
    return entries


def extract_fixed_fffe(tbl, data, exe, name, start, end, rec_len, group, shared=None):
    assert (end - start) % rec_len == 0, (exe, name, hex(start), hex(end), rec_len)
    count = (end - start) // rec_len
    entries = []
    for i in range(count):
        off = start + i * rec_len
        jp = decode_le_range(tbl, data, off, off + rec_len)
        assert tbl.encode(jp) == data[off:off + rec_len]
        term = struct.unpack_from("<H", data, off + rec_len - 2)[0]
        entries.append({
            "id": f"{exe}_{name}_{i:03d}",
            "container": exe,
            "table": name,
            "offset": f"0x{off:x}",
            "len": rec_len,
            "kind": "text",
            "group": group,
            "shared": f"{shared}:{i}" if shared else None,
            "ptr": None,
            "pad": "8140",
            "term": f"{term:04X}",
            "jp": jp,
            "en": "",
            "max": None,
            "status": "todo",
            "notes": "",
        })
    return entries


def extract_fixed_len(tbl, data, exe, name, start, end, rec_len, group, pad="8140", shared=None):
    assert (end - start) % rec_len == 0, (exe, name, hex(start), hex(end), rec_len)
    count = (end - start) // rec_len
    entries = []
    for i in range(count):
        off = start + i * rec_len
        jp = decode_le_range(tbl, data, off, off + rec_len)
        assert tbl.encode(jp) == data[off:off + rec_len]
        entries.append({
            "id": f"{exe}_{name}_{i:03d}",
            "container": exe,
            "table": name,
            "offset": f"0x{off:x}",
            "len": rec_len,
            "kind": "text",
            "group": group,
            "shared": f"{shared}:{i}" if shared else None,
            "ptr": None,
            "pad": pad,
            "term": None,
            "jp": jp,
            "en": "",
            "max": None,
            "status": "todo",
            "notes": "",
        })
    return entries


def extract_term_ffff(tbl, data, exe, name, start, end, group, skip_nul_pad=True):
    """Split an LE range on FFFF words (keeping any trailing 0000 pad word as a control entry)."""
    entries = []
    off = start
    idx = 0
    while off < end:
        # Skip leading 0000 pad word if present (keep as control for lossless roundtrip)
        if skip_nul_pad and struct.unpack_from("<H", data, off)[0] == 0:
            z = off
            while z < end and struct.unpack_from("<H", data, z)[0] == 0:
                z += 2
            jp = decode_le_range(tbl, data, off, z)
            assert tbl.encode(jp) == data[off:z]
            entries.append({
                "id": f"{exe}_{name}_pad_{idx:03d}",
                "container": exe,
                "table": name,
                "offset": f"0x{off:x}",
                "len": z - off,
                "kind": "control",
                "group": "control",
                "shared": None,
                "ptr": None,
                "pad": None,
                "term": None,
                "jp": jp,
                "en": "",
                "max": None,
                "status": "data",
                "notes": "",
            })
            off = z
            continue
        cur = off
        while cur < end:
            w = struct.unpack_from("<H", data, cur)[0]
            cur += 2
            if w == 0xFFFF:
                break
        jp = decode_le_range(tbl, data, off, cur)
        assert tbl.encode(jp) == data[off:cur]
        entries.append({
            "id": f"{exe}_{name}_{idx:03d}",
            "container": exe,
            "table": name,
            "offset": f"0x{off:x}",
            "len": cur - off,
            "kind": "text",
            "group": group,
            "shared": None,
            "ptr": None,
            "pad": None,
            "term": "FFFF" if struct.unpack_from("<H", data, cur - 2)[0] == 0xFFFF else None,
            "jp": jp,
            "en": "",
            "max": None,
            "status": "todo",
            "notes": "",
        })
        idx += 1
        off = cur
    return entries


def extract_single(tbl, data, exe, name, spans, group, pad=None, shared_prefix=None):
    """Extract a list of (start, end, suffix) spans."""
    entries = []
    for i, (s, e, suffix) in enumerate(spans):
        jp = decode_le_range(tbl, data, s, e)
        assert tbl.encode(jp) == data[s:e]
        entries.append({
            "id": f"{exe}_{name}_{suffix}",
            "container": exe,
            "table": name,
            "offset": f"0x{s:x}",
            "len": e - s,
            "kind": "text",
            "group": group,
            "shared": f"{shared_prefix}:{suffix}" if shared_prefix else None,
            "ptr": None,
            "pad": pad,
            "term": None,
            "jp": jp,
            "en": "",
            "max": None,
            "status": "todo",
            "notes": "",
        })
    return entries


# Declarative EXE table spec. Every offset is verified against work/tree/.
# Format: (table_name, start, end, kind, kwargs)
# Note: non-text gaps (BISLPS save IDs, dakuten tables, pointer tables, binary stats) are excluded.
EXE_SPECS = {
    "SLPS_008.29": [
        ("save_prompts", 0x0009B0, 0x0009F0, "fixed_len", {"rec_len": 32, "group": "save_prompt", "pad": None, "shared": "save_prompts"}),
        ("save_labels", 0x000A50, 0x000ABA, "single", {"group": "save_label", "shared_prefix": "save_labels", "spans": [
            (0x000A50, 0x000A5A, "file1"),
            (0x000A5A, 0x000A64, "file2"),
            (0x000A64, 0x000A70, "no_data"),
            (0x000A70, 0x000A84, "corrupt"),
            (0x000A84, 0x000AAC, "clear_fmt"),
            (0x000AAC, 0x000ABA, "prologue_clear"),
        ]}),
        ("title_and_name", 0x000B8C, 0x000C28, "single", {"group": "title_menu", "spans": [
            (0x000B8C, 0x000BA0, "name_prompt"),
            (0x000BA0, 0x000BAA, "name_no"),
            (0x000BAA, 0x000BC2, "name_confirm"),
            (0x000BC2, 0x000BC8, "name_yes"),
            (0x000BC8, 0x000BE0, "menu_continue"),
            (0x000BE0, 0x000BF8, "menu_intermission"),
            (0x000BF8, 0x000C10, "menu_new_game"),
            (0x000C10, 0x000C28, "menu_return_title"),
        ]}),
        ("chapters", 0x0457D8, 0x04580A, "fixed_fffe", {"rec_len": 10, "group": "chapter_num", "shared": "chapters"}),
        ("chap_sub", 0x04580C, 0x045852, "fixed_fffe", {"rec_len": 14, "group": "chapter_title", "shared": "chap_sub"}),
        ("stages", 0x045854, 0x045E2C, "fixed_fffe", {"rec_len": 34, "group": "stage_name", "shared": "stages"}),
        ("places", 0x045E2C, 0x046160, "fixed_fffe", {"rec_len": 20, "group": "place_name", "shared": "places"}),
        ("unit_names", 0x046170, 0x0480B0, "fixed_fffe", {"rec_len": 16, "group": "unit_name", "shared": "unit_names"}),
        ("classes", 0x0480B4, 0x048BA4, "fixed_fffe", {"rec_len": 20, "group": "class_name", "shared": "classes"}),
        ("weapons", 0x048BA8, 0x0499E0, "fixed_fffe", {"rec_len": 20, "group": "weapon_name", "shared": "weapons"}),
        ("skills_1", 0x04CCE8, 0x04CFB8, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_1"}),
        ("skills_2", 0x04CFBC, 0x04D340, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_2"}),
        ("classes_k", 0x04D344, 0x04DE34, "fixed_fffe", {"rec_len": 20, "group": "class_kana", "shared": "classes_k"}),
        ("memcard", 0x051B2C, 0x05266C, "fixed_len", {"rec_len": 160, "group": "memcard_msg", "pad": "8140", "shared": "memcard"}),
        ("name_entry_grid", 0x05266C, 0x05275C, "fixed_len", {"rec_len": 40, "group": "name_entry_grid", "pad": None}),
    ],
    "MAIN1.EXE": [
        ("save_prompts", 0x0013FC, 0x00143C, "fixed_len", {"rec_len": 32, "group": "save_prompt", "pad": None, "shared": "save_prompts"}),
        ("save_labels", 0x00149C, 0x001506, "single", {"group": "save_label", "shared_prefix": "save_labels", "spans": [
            (0x00149C, 0x0014A6, "file1"),
            (0x0014A6, 0x0014B0, "file2"),
            (0x0014B0, 0x0014BC, "no_data"),
            (0x0014BC, 0x0014D0, "corrupt"),
            (0x0014D0, 0x0014F8, "clear_fmt"),
            (0x0014F8, 0x001506, "prologue_clear"),
        ]}),
        ("now_loading", 0x001540, 0x00155E, "single", {"group": "system_label", "spans": [
            (0x001540, 0x00155E, "main"),
        ]}),
        ("unit_names", 0x05ECFC, 0x060C3C, "fixed_fffe", {"rec_len": 16, "group": "unit_name", "shared": "unit_names"}),
        ("classes_k", 0x060C40, 0x061730, "fixed_fffe", {"rec_len": 20, "group": "class_kana", "shared": "classes_k"}),
        ("classes", 0x061734, 0x062224, "fixed_fffe", {"rec_len": 20, "group": "class_name", "shared": "classes"}),
        ("chapters", 0x062228, 0x06225A, "fixed_fffe", {"rec_len": 10, "group": "chapter_num", "shared": "chapters"}),
        ("chap_sub", 0x06225C, 0x0622A2, "fixed_fffe", {"rec_len": 14, "group": "chapter_title", "shared": "chap_sub"}),
        ("stages", 0x0622A4, 0x06287C, "fixed_fffe", {"rec_len": 34, "group": "stage_name", "shared": "stages"}),
        ("places", 0x06287C, 0x062BB0, "fixed_fffe", {"rec_len": 20, "group": "place_name", "shared": "places"}),
        ("map_places", 0x062BC0, 0x06328C, "fixed_fffe", {"rec_len": 20, "group": "map_place_name"}),
        ("skills_1", 0x063290, 0x063560, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_1"}),
        ("skills_2", 0x063564, 0x0638E8, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_2"}),
        ("weapons", 0x0638EC, 0x064724, "fixed_fffe", {"rec_len": 20, "group": "weapon_name", "shared": "weapons"}),
        ("memcard", 0x071D44, 0x072884, "fixed_len", {"rec_len": 160, "group": "memcard_msg", "pad": "8140", "shared": "memcard"}),
    ],
    "KOUSEI.EXE": [
        ("save_clear_fmt", 0x001A58, 0x001A88, "single", {"group": "save_label", "spans": [
            (0x001A58, 0x001A7A, "clear_fmt"),
            (0x001A7A, 0x001A88, "prologue_clear"),
        ]}),
        ("misc_arakure", 0x003448, 0x003458, "single", {"group": "battle_misc", "spans": [
            (0x003448, 0x003458, "000"),
        ]}),
        ("terrain_info", 0x0E29F8, 0x0E3176, "term_ffff", {"group": "terrain_info"}),
        ("victory_conds", 0x0E3578, 0x0E4196, "term_ffff", {"group": "victory_cond"}),
        ("retreat_quote", 0x0E436A, 0x0E44C4, "le_script", {"group": "battle_dialogue"}),
        ("battle_menu", 0x0E62F0, 0x0E64B0, "fixed_len", {"rec_len": 28, "group": "battle_menu", "pad": "8140"}),
        ("battle_prompts", 0x0E64F0, 0x0E6834, "term_ffff", {"group": "battle_prompt"}),
        ("misc_aiueo", 0x0E68BC, 0x0E68C6, "single", {"group": "battle_misc", "spans": [
            (0x0E68BC, 0x0E68C6, "000"),
        ]}),
        ("item_get", 0x0E6950, 0x0E6968, "term_ffff", {"group": "battle_prompt"}),
        ("suspend_titles", 0x0E6F88, 0x0E7108, "fixed_len", {"rec_len": 64, "group": "suspend_title", "pad": "8140"}),
        ("kousei_memcard", 0x0E75B4, 0x0E78E0, "term_ffff", {"group": "memcard_msg"}),
        ("skill_descs", 0x0EB15C, 0x0EBC00, "term_ffff", {"group": "skill_desc"}),
        ("boss_quote_4", 0x0EBCA2, 0x0EBCCE, "le_script", {"group": "battle_dialogue"}),
        ("ss_skill_prompts", 0x0EBD54, 0x0EBE7A, "term_ffff", {"group": "battle_prompt"}),
        ("unit_names", 0x0EE770, 0x0F06B0, "fixed_fffe", {"rec_len": 16, "group": "unit_name", "shared": "unit_names"}),
        ("weapons", 0x0F06B4, 0x0F14EC, "fixed_fffe", {"rec_len": 20, "group": "weapon_name", "shared": "weapons"}),
        ("items_extra", 0x0F14EC, 0x0F185C, "fixed_fffe", {"rec_len": 20, "group": "item_name"}),
        ("classes_k_no0", 0x0F297C, 0x0F3458, "fixed_fffe", {"rec_len": 20, "group": "class_kana"}),
        ("skills_1", 0x0F3458, 0x0F3728, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_1"}),
        ("skills_2", 0x0F3728, 0x0F3AAC, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_2"}),
    ],
    "CASINO.EXE": [
        ("save_prompts", 0x0008D0, 0x000910, "fixed_len", {"rec_len": 32, "group": "save_prompt", "pad": None, "shared": "save_prompts"}),
        ("save_labels", 0x000970, 0x0009DA, "single", {"group": "save_label", "shared_prefix": "save_labels", "spans": [
            (0x000970, 0x00097A, "file1"),
            (0x00097A, 0x000984, "file2"),
            (0x000984, 0x000990, "no_data"),
            (0x000990, 0x0009A4, "corrupt"),
            (0x0009A4, 0x0009CC, "clear_fmt"),
            (0x0009CC, 0x0009DA, "prologue_clear"),
        ]}),
        ("unit_names", 0x0432F4, 0x045234, "fixed_fffe", {"rec_len": 16, "group": "unit_name", "shared": "unit_names"}),
        ("classes", 0x045238, 0x045D28, "fixed_fffe", {"rec_len": 20, "group": "class_name", "shared": "classes"}),
        ("weapons", 0x045D2C, 0x046B64, "fixed_fffe", {"rec_len": 20, "group": "weapon_name", "shared": "weapons"}),
        ("skills_1", 0x049E6C, 0x04A13C, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_1"}),
        ("skills_2", 0x04A140, 0x04A4C4, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_2"}),
        ("classes_k", 0x04A4C8, 0x04AFB8, "fixed_fffe", {"rec_len": 20, "group": "class_kana", "shared": "classes_k"}),
        ("chapters", 0x04AFBC, 0x04AFEE, "fixed_fffe", {"rec_len": 10, "group": "chapter_num", "shared": "chapters"}),
        ("chap_sub", 0x04AFF0, 0x04B036, "fixed_fffe", {"rec_len": 14, "group": "chapter_title", "shared": "chap_sub"}),
        ("stages", 0x04B038, 0x04B610, "fixed_fffe", {"rec_len": 34, "group": "stage_name", "shared": "stages"}),
        ("places", 0x04B610, 0x04B944, "fixed_fffe", {"rec_len": 20, "group": "place_name", "shared": "places"}),
        ("memcard", 0x04F110, 0x04FC50, "fixed_len", {"rec_len": 160, "group": "memcard_msg", "pad": "8140", "shared": "memcard"}),
    ],
    "KEIBA.EXE": [
        ("save_prompts", 0x0008D0, 0x000910, "fixed_len", {"rec_len": 32, "group": "save_prompt", "pad": None, "shared": "save_prompts"}),
        ("save_labels", 0x000970, 0x0009DA, "single", {"group": "save_label", "shared_prefix": "save_labels", "spans": [
            (0x000970, 0x00097A, "file1"),
            (0x00097A, 0x000984, "file2"),
            (0x000984, 0x000990, "no_data"),
            (0x000990, 0x0009A4, "corrupt"),
            (0x0009A4, 0x0009CC, "clear_fmt"),
            (0x0009CC, 0x0009DA, "prologue_clear"),
        ]}),
        ("unit_names", 0x036000, 0x037F40, "fixed_fffe", {"rec_len": 16, "group": "unit_name", "shared": "unit_names"}),
        ("classes", 0x037F44, 0x038A34, "fixed_fffe", {"rec_len": 20, "group": "class_name", "shared": "classes"}),
        ("weapons", 0x038A38, 0x039870, "fixed_fffe", {"rec_len": 20, "group": "weapon_name", "shared": "weapons"}),
        ("skills_1", 0x03CB78, 0x03CE48, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_1"}),
        ("skills_2", 0x03CE4C, 0x03D1D0, "fixed_fffe", {"rec_len": 20, "group": "skill_name", "shared": "skills_2"}),
        ("classes_k", 0x03D1D4, 0x03DCC4, "fixed_fffe", {"rec_len": 20, "group": "class_kana", "shared": "classes_k"}),
        ("chapters", 0x03DCC8, 0x03DCFA, "fixed_fffe", {"rec_len": 10, "group": "chapter_num", "shared": "chapters"}),
        ("chap_sub", 0x03DCFC, 0x03DD42, "fixed_fffe", {"rec_len": 14, "group": "chapter_title", "shared": "chap_sub"}),
        ("stages", 0x03DD44, 0x03E31C, "fixed_fffe", {"rec_len": 34, "group": "stage_name", "shared": "stages"}),
        ("places", 0x03E31C, 0x03E650, "fixed_fffe", {"rec_len": 20, "group": "place_name", "shared": "places"}),
        ("memcard", 0x041E1C, 0x04295C, "fixed_len", {"rec_len": 160, "group": "memcard_msg", "pad": "8140", "shared": "memcard"}),
        ("horse_names", 0x04296C, 0x042BB0, "fixed_fffe", {"rec_len": 20, "group": "horse_name"}),
    ],
}

EXE_JSON_NAME = {
    "SLPS_008.29": "slps_008_29.json",
    "MAIN1.EXE": "main1.json",
    "KOUSEI.EXE": "kousei.json",
    "CASINO.EXE": "casino.json",
    "KEIBA.EXE": "keiba.json",
}


def merge_existing(path, new_entries, force):
    """Preserve existing `en`, `status`, `notes` if file already exists and not --force."""
    if force or not path.exists():
        return new_entries
    old = json.loads(path.read_text(encoding="utf-8"))
    old_by_id = {e["id"]: e for e in old}
    merged = []
    for e in new_entries:
        prev = old_by_id.get(e["id"])
        if prev and prev.get("en"):
            e["en"] = prev["en"]
            e["status"] = prev.get("status", e["status"])
            e["notes"] = prev.get("notes", e["notes"])
        merged.append(e)
    return merged


def write_json(path, obj, force=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force and isinstance(obj, list):
        obj = merge_existing(path, obj, force=False)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


def extract_all(tree_dir, out_dir, force=False):
    tbl_be = Table.load(ROOT / "tbl/jp_be.tbl")
    tbl_le = Table.load(ROOT / "tbl/jp_le.tbl")
    manifest = {"files": {}}

    # 1. HEXMAP.BIN
    hm_path = tree_dir / "TACTICS/HEXMAP.BIN"
    hm_data = hm_path.read_bytes()
    hm_slots = []
    for slot in range(HEXMAP_SLOTS):
        start = slot * HEXMAP_SLOT + HEXMAP_TEXT_OFF
        end = find_be_stream_end(hm_data, start, start + HEXMAP_TEXT_MAX)
        entries = split_be_stream(
            tbl_be, hm_data, start, end,
            id_prefix=f"hexmap_{slot:02d}",
            container="TACTICS/HEXMAP.BIN",
            slot=slot,
            group="battle_dialogue",
            respect_fca6=True,
        )
        out_path = out_dir / f"hexmap/slot_{slot:02d}.json"
        write_json(out_path, entries, force=force)
        n_dlg = sum(1 for e in entries if e["kind"] == "dialogue")
        hm_slots.append({
            "slot": slot,
            "file": f"hexmap/slot_{slot:02d}.json",
            "start": f"0x{start:x}",
            "end": f"0x{end:x}",
            "bytes": end - start,
            "entries": len(entries),
            "translatable": n_dlg,
        })
    manifest["files"]["TACTICS/HEXMAP.BIN"] = {
        "sha1": sha1_bytes(hm_data),
        "table": "tbl/jp_be.tbl",
        "endian": "be",
        "slots": hm_slots,
    }

    # 2. SCRIPT.BIN
    sc_path = tree_dir / "IMDATA/SCRIPT.BIN"
    sc_data = sc_path.read_bytes()
    sc_slots = []
    for slot in range(SCRIPT_SLOTS):
        base = slot * SCRIPT_SLOT
        hdr_off = 0 if slot == SCRIPT_DESC_SLOT else SCRIPT_HEADER_OFF
        start = base + hdr_off
        end = find_be_stream_end(sc_data, start, base + SCRIPT_SLOT)
        group = "intermission_help" if slot == SCRIPT_DESC_SLOT else "town_dialogue"
        entries = split_be_stream(
            tbl_be, sc_data, start, end,
            id_prefix=f"script_{slot:02d}",
            container="IMDATA/SCRIPT.BIN",
            slot=slot,
            group=group,
            respect_fca6=False,
        )
        out_path = out_dir / f"script/slot_{slot:02d}.json"
        write_json(out_path, entries, force=force)
        n_dlg = sum(1 for e in entries if e["kind"] == "dialogue")
        sc_slots.append({
            "slot": slot,
            "file": f"script/slot_{slot:02d}.json",
            "start": f"0x{start:x}",
            "end": f"0x{end:x}",
            "bytes": end - start,
            "entries": len(entries),
            "translatable": n_dlg,
        })
    manifest["files"]["IMDATA/SCRIPT.BIN"] = {
        "sha1": sha1_bytes(sc_data),
        "table": "tbl/jp_be.tbl",
        "endian": "be",
        "slots": sc_slots,
    }

    # 3. All 5 EXEs
    for exe, specs in EXE_SPECS.items():
        exe_path = tree_dir / exe
        exe_data = exe_path.read_bytes()
        exe_entries = []
        tables_meta = []
        short = exe.replace(".EXE", "").replace(".29", "_29").lower()
        for tname, start, end, kind, kw in specs:
            if kind == "fixed_fffe":
                chunk = extract_fixed_fffe(tbl_le, exe_data, short, tname, start, end, **kw)
            elif kind == "fixed_len":
                chunk = extract_fixed_len(tbl_le, exe_data, short, tname, start, end, **kw)
            elif kind == "term_ffff":
                chunk = extract_term_ffff(tbl_le, exe_data, short, tname, start, end, **kw)
            elif kind == "single":
                chunk = extract_single(tbl_le, exe_data, short, tname, **kw)
            elif kind == "le_script":
                chunk = split_le_script_stream(tbl_le, exe_data, start, end, f"{short}_{tname}", short, **kw)
            else:
                raise ValueError(f"unknown kind {kind}")
            # Verify exact coverage of [start, end)
            assert sum(e["len"] for e in chunk) == end - start, (exe, tname)
            exe_entries.extend(chunk)
            tables_meta.append({
                "table": tname,
                "kind": kind,
                "start": f"0x{start:x}",
                "end": f"0x{end:x}",
                "bytes": end - start,
                "entries": len(chunk),
                "translatable": sum(1 for e in chunk if e["status"] != "data"),
            })
        out_path = out_dir / "exe" / EXE_JSON_NAME[exe]
        write_json(out_path, exe_entries, force=force)
        manifest["files"][exe] = {
            "sha1": sha1_bytes(exe_data),
            "table": "tbl/jp_le.tbl",
            "endian": "le",
            "file": f"exe/{EXE_JSON_NAME[exe]}",
            "tables": tables_meta,
        }

    write_json(out_dir / "manifest.json", manifest, force=True)
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tree", type=Path, default=ROOT / "work/tree")
    ap.add_argument("--out", type=Path, default=ROOT / "script")
    ap.add_argument("--force", action="store_true", help="overwrite existing en/status/notes")
    args = ap.parse_args(argv)
    m = extract_all(args.tree, args.out, force=args.force)
    total_entries = 0
    total_tr = 0
    total_bytes = 0
    for name, info in m["files"].items():
        if "slots" in info:
            b = sum(s["bytes"] for s in info["slots"])
            e = sum(s["entries"] for s in info["slots"])
            t = sum(s["translatable"] for s in info["slots"])
            print(f"{name:22s}: {len(info['slots']):2d} slots, {b:7d} B, {e:5d} entries ({t:5d} translatable)")
        else:
            b = sum(s["bytes"] for s in info["tables"])
            e = sum(s["entries"] for s in info["tables"])
            t = sum(s["translatable"] for s in info["tables"])
            print(f"{name:22s}: {len(info['tables']):2d} tables, {b:6d} B, {e:5d} entries ({t:5d} translatable)")
        total_bytes += b
        total_entries += e
        total_tr += t
    print(f"TOTAL                 : {total_bytes:7d} B, {total_entries:5d} entries ({total_tr:5d} translatable)")


if __name__ == "__main__":
    main()
