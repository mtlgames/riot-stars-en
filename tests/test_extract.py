import json
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import extract  # noqa: E402
from sjdump import char  # noqa: E402
from tbl import Table  # noqa: E402

TREE = ROOT / "work/tree"
SCRIPT = ROOT / "script"
HAS_TREE = (TREE / "TACTICS/HEXMAP.BIN").is_file() and (TREE / "IMDATA/SCRIPT.BIN").is_file()

# Documented non-text / CRT / MIPS noise hits outside extracted EXE text ranges (>= 3 consecutive kana/kanji, >= 2 distinct chars)
NOISE_OFFSETS = {
    "SLPS_008.29": {0x00088E, 0x000B24, 0x000B78},  # 0x0b24/0x0b78 = dakuten/handakuten conversion tables
    "MAIN1.EXE": {0x00088E, 0x005308, 0x02B990},
    "KOUSEI.EXE": {
        0x00099A, 0x0016F6,
        0x0E7110, 0x0E7118, 0x0E7190, 0x0E71A0, 0x0E7218,  # save-card icon pixel data after suspend_titles
        0x0F9634, 0x0F9746, 0x0F975E, 0x0FAB22, 0x0FCDA6, 0x0FD144, 0x0FD156, 0x0FD512, 0x0FD51C, 0x105D24,
    },
    "CASINO.EXE": {0x00088E},
    "KEIBA.EXE": {0x00088E},
}


def test_tbl_loads_and_roundtrips():
    tbl_be = Table.load(ROOT / "tbl/jp_be.tbl")
    tbl_le = Table.load(ROOT / "tbl/jp_le.tbl")
    sample_be = "何事だ".encode("cp932") + b"\xff\xfe\xfc\xc0\xfc\x00\x00\x00\xfc\xa6\xff\xff\xff\xff\xff\xff"
    dec_be, used = tbl_be.decode(sample_be, 0, length=len(sample_be))
    assert used == len(sample_be)
    assert dec_be == "何事だ{nl}{page}{player:0000}{fca6:FFFFFFFF}{sep}"
    assert tbl_be.encode(dec_be) == sample_be

    raw = "剣士".encode("cp932")
    sample_le = bytes(raw[i ^ 1] for i in range(len(raw))) + b"\xfe\xff\xff\xff"
    dec_le, used = tbl_le.decode(sample_le, 0, length=len(sample_le))
    assert used == len(sample_le)
    assert dec_le == "剣士{nl}{sep}"
    assert tbl_le.encode(dec_le) == sample_le


@pytest.mark.skipif(not HAS_TREE, reason="work/tree not unpacked")
def test_extract_manifest_and_lf_endings():
    manifest_path = SCRIPT / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    seen_ids = set()
    for p in sorted(SCRIPT.rglob("*.json")):
        raw = p.read_bytes()
        assert b"\r" not in raw, f"CRLF in {p}"
        if p.name == "manifest.json":
            continue
        entries = json.loads(raw.decode("utf-8"))
        for e in entries:
            assert e["id"] not in seen_ids, f"duplicate id {e['id']}"
            seen_ids.add(e["id"])
    for rel, info in manifest["files"].items():
        actual_sha1 = extract.sha1_bytes((TREE / rel).read_bytes())
        assert info["sha1"] == actual_sha1, f"sha1 mismatch for {rel}"


@pytest.mark.skipif(not HAS_TREE, reason="work/tree not unpacked")
def test_all_entries_roundtrip_and_cover_exact_bytes():
    tbl_be = Table.load(ROOT / "tbl/jp_be.tbl")
    tbl_le = Table.load(ROOT / "tbl/jp_le.tbl")
    manifest = json.loads((SCRIPT / "manifest.json").read_text(encoding="utf-8"))

    for rel, info in manifest["files"].items():
        data = (TREE / rel).read_bytes()
        if "slots" in info:
            for s in info["slots"]:
                start = int(s["start"], 16)
                end = int(s["end"], 16)
                entries = json.loads((SCRIPT / s["file"]).read_text(encoding="utf-8"))
                pos = start
                rebuilt = bytearray()
                for e in entries:
                    e_off = int(e["offset"], 16)
                    assert e_off == pos, (rel, s["slot"], hex(e_off), hex(pos))
                    enc = tbl_be.encode(e["jp"])
                    assert len(enc) == e["len"]
                    assert enc == data[pos:pos + e["len"]], (rel, e["id"])
                    rebuilt += enc
                    pos += e["len"]
                assert pos == end, (rel, s["slot"], hex(pos), hex(end))
                assert bytes(rebuilt) == data[start:end]
        else:
            entries = json.loads((SCRIPT / info["file"]).read_text(encoding="utf-8"))
            by_table = {}
            for e in entries:
                by_table.setdefault(e["table"], []).append(e)
            for t in info["tables"]:
                start = int(t["start"], 16)
                end = int(t["end"], 16)
                t_entries = [
                    e for e in entries
                    if start <= int(e["offset"], 16) < end
                ]
                pos = start
                rebuilt = bytearray()
                for e in t_entries:
                    e_off = int(e["offset"], 16)
                    assert e_off == pos, (rel, t["table"], hex(e_off), hex(pos))
                    enc = tbl_le.encode(e["jp"])
                    assert len(enc) == e["len"]
                    assert enc == data[pos:pos + e["len"]], (rel, e["id"])
                    rebuilt += enc
                    pos += e["len"]
                assert pos == end, (rel, t["table"], hex(pos), hex(end))
                assert bytes(rebuilt) == data[start:end]


@pytest.mark.skipif(not HAS_TREE, reason="work/tree not unpacked")
def test_segment_separator_counts_match_engine():
    manifest = json.loads((SCRIPT / "manifest.json").read_text(encoding="utf-8"))

    # HEXMAP: KOUSEI 0x80065588 skips FCA6 + 2 arg words before checking FFFF
    hm = (TREE / "TACTICS/HEXMAP.BIN").read_bytes()
    for s in manifest["files"]["TACTICS/HEXMAP.BIN"]["slots"]:
        start, end = int(s["start"], 16), int(s["end"], 16)
        off, raw_seps = start, 0
        while off < end:
            w = struct.unpack_from(">H", hm, off)[0]
            if w == 0xFCA6:
                off += 6
                continue
            if w == 0xFFFF:
                raw_seps += 1
            off += 2
        entries = json.loads((SCRIPT / s["file"]).read_text(encoding="utf-8"))
        ext_seps = sum(e["jp"].count("{sep}") for e in entries)
        assert ext_seps == raw_seps, (s["file"], ext_seps, raw_seps)
        assert entries[-1]["jp"].endswith("{end}")

    # SCRIPT: MAIN1 0x80031C54 counts every FFFF
    sc = (TREE / "IMDATA/SCRIPT.BIN").read_bytes()
    for s in manifest["files"]["IMDATA/SCRIPT.BIN"]["slots"]:
        start, end = int(s["start"], 16), int(s["end"], 16)
        raw_seps = sum(
            1 for off in range(start, end, 2) if struct.unpack_from(">H", sc, off)[0] == 0xFFFF
        )
        entries = json.loads((SCRIPT / s["file"]).read_text(encoding="utf-8"))
        ext_seps = sum(e["jp"].count("{sep}") for e in entries)
        assert ext_seps == raw_seps, (s["file"], ext_seps, raw_seps)
        assert entries[-1]["jp"].endswith("{end}")


def test_no_translatable_hex_escapes_or_empty_jp():
    bad_hex = []
    empty = []
    for p in sorted(SCRIPT.rglob("*.json")):
        if p.name == "manifest.json":
            continue
        for e in json.loads(p.read_text(encoding="utf-8")):
            if e["status"] != "data":
                if re.search(r"\[[0-9A-Fa-f]{2}\]", e["jp"]):
                    bad_hex.append((e["id"], e["jp"]))
                if not e["jp"].strip():
                    empty.append(e["id"])
    assert not bad_hex, f"hex escapes in translatable entries: {bad_hex[:5]}"
    assert not empty, f"empty translatable entries: {empty[:5]}"


@pytest.mark.skipif(not HAS_TREE, reason="work/tree not unpacked")
def test_coverage_no_missed_japanese_text():
    manifest = json.loads((SCRIPT / "manifest.json").read_text(encoding="utf-8"))

    # Check HEXMAP slots 00..43 have no text outside [0x25000, end) inside the script arena [0x25000, 0x27000)
    hm = (TREE / "TACTICS/HEXMAP.BIN").read_bytes()
    for s in manifest["files"]["TACTICS/HEXMAP.BIN"]["slots"]:
        slot = s["slot"]
        end = int(s["end"], 16)
        tail = hm[end:slot * extract.HEXMAP_SLOT + extract.HEXMAP_TEXT_OFF + extract.HEXMAP_TEXT_MAX]
        assert tail == b"\x00" * len(tail), f"non-zero bytes after HEXMAP slot {slot} FF00"

    # Check SCRIPT slots 00..43 have only zeros after FF00 (and 50x18B FFFC records before 0x384)
    sc = (TREE / "IMDATA/SCRIPT.BIN").read_bytes()
    for s in manifest["files"]["IMDATA/SCRIPT.BIN"]["slots"]:
        slot = s["slot"]
        base = slot * extract.SCRIPT_SLOT
        end = int(s["end"], 16)
        tail = sc[end:base + extract.SCRIPT_SLOT]
        assert tail == b"\x00" * len(tail), f"non-zero bytes after SCRIPT slot {slot} FF00"
        if slot != extract.SCRIPT_DESC_SLOT:
            for r in range(50):
                assert struct.unpack_from(">H", sc, base + r * 18)[0] == 0xFFFC, (slot, r)

    # Check all 5 EXEs for uncovered Japanese runs (>= 3 kana/kanji, >= 2 distinct chars)
    for exe in extract.EXE_SPECS:
        data = (TREE / exe).read_bytes()
        ranges = [(int(t["start"], 16), int(t["end"], 16)) for t in manifest["files"][exe]["tables"]]
        n = len(data) // 2
        words = struct.unpack(f"<{n}H", data[:n * 2])
        allowed = NOISE_OFFSETS.get(exe, set())
        uncovered = []
        i = 0
        while i < n:
            off = i * 2
            if any(a <= off < b for a, b in ranges):
                i += 1
                continue
            c = char(words[i])
            if c and ("\u3040" <= c <= "\u30ff" or "\u4e00" <= c <= "\u9fff"):
                j = i
                run = []
                while j < n and not any(a <= j * 2 < b for a, b in ranges):
                    cj = char(words[j])
                    if cj and ("\u3000" <= cj <= "\u30ff" or "\u4e00" <= cj <= "\u9fff" or "\uff01" <= cj <= "\uff5e"):
                        run.append(cj)
                        j += 1
                    else:
                        break
                if len(run) >= 3 and len(set(run)) >= 2 and off not in allowed:
                    uncovered.append((hex(off), "".join(run)))
                i = j + 1
            else:
                i += 1
        assert not uncovered, f"uncovered JP in {exe}: {uncovered}"


def test_non_text_excluded():
    for p in sorted((SCRIPT / "exe").glob("*.json")):
        for e in json.loads(p.read_text(encoding="utf-8")):
            if e["status"] == "data":
                continue
            assert "BISLPS" not in e["jp"], e["id"]
            assert "RIOT-0" not in e["jp"], e["id"]
            assert "がぎぐげご" not in e["jp"], e["id"]


@pytest.mark.skipif(not HAS_TREE, reason="work/tree not unpacked")
def test_extract_preserves_existing_english(tmp_path):
    target = tmp_path / "hexmap/slot_00.json"
    extract.extract_all(TREE, tmp_path, force=True)
    rows = json.loads(target.read_text(encoding="utf-8"))
    dlg = next(e for e in rows if e["kind"] == "dialogue")
    dlg["en"] = "Search!{nl}They must have fled{nl}around here!{nl}"
    dlg["status"] = "translated"
    dlg["notes"] = "test note"
    target.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    extract.extract_all(TREE, tmp_path, force=False)
    rows2 = json.loads(target.read_text(encoding="utf-8"))
    dlg2 = next(e for e in rows2 if e["id"] == dlg["id"])
    assert dlg2["en"] == dlg["en"]
    assert dlg2["status"] == "translated"
    assert dlg2["notes"] == "test note"
