"""Play every battle and town event through the game's own text box (tools/debug/events.lua) and shoot each screenful.

python -X utf8 tools/tour.py OUT_DIR [NAME ...] [--cue CUE] [--jobs 8] [--all]
NAME = battleNN or townNN (script slot); default: every slot. A string that several slots hold is played once (--all: every
copy). Needs the states work/ms/{battle,town0,shop}.sstate of the same build. OUT_DIR/<NAME>/ holds the shots, run*.log, and
text/log.txt: "TEXT <hex>" per string shown, with the numbers of build/strings.tsv (textcover.py). A slot already played on
this build is skipped. Then run it again with `--plain OUT_DIR` into another folder: events that wait for units or places of
their own map stop halfway in the first round.
"""
import argparse
import collections
import hashlib
import re
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boxcheck
import insert

ROOT = Path(__file__).resolve().parents[1]
HEX_RAM, SCRIPT_RAM = 0x80154F40, 0x800D8068
HERO = struct.pack("<4H", *struct.unpack(">4H", b" Wilhelm"))  # a name of the full 7 letters, padded as the game does


def strings(en):
    """distinct English text -> number (the hex column of build/strings.tsv)"""
    return {t: n for n, t in enumerate(dict.fromkeys(en.values()), 1)}


def write_strings(path=ROOT / "build/strings.tsv"):
    en = insert.english(insert.load_script())
    first = {}
    for i, t in en.items():
        first.setdefault(t, i)
    path.write_text("".join(f"{first[t]}\t{n:x}\n" for t, n in strings(en).items()), encoding="utf-8")


def shown_in(folder, en):
    """texts the runs in FOLDER showed. Each log's numbers belong to the strings.tsv beside it, which may be an older build's"""
    texts = set()
    for log in folder.glob("*/text/log.txt"):
        ids = {n: i for i, n in (line.split("\t") for line in (log.parent / "strings.tsv").read_text(encoding="utf-8").splitlines())}
        texts |= {en.get(ids[n]) for n in log.read_text(encoding="utf-8").split()[1::2]}
    return texts


def write_log(out, nums):
    """OUT/text/log.txt for textcover.py, with the strings.tsv its numbers belong to"""
    (out / "text").mkdir(exist_ok=True)
    (out / "text/log.txt").write_text("".join(f"TEXT {n:x}\n" for n in nums), encoding="utf-8")
    shutil.copy(ROOT / "build/strings.tsv", out / "text/strings.tsv")


# commands that only show text -> their argument words (docs/re/text.md)
KEEP = {0xFFFE: 0, 0xFFFF: 0, 0xFCC0: 0, 0xFC30: 0, 0xFCB0: 2, 0xFC50: 0, 0xFC51: 0, 0xFB01: 0, 0xFFFD: 0, 0xFC00: 1, 0xFFEC: 1,
        0xFA10: 2, 0xFA11: 2}


class Slot:
    """The English text of one slot as it lies in RAM: spans = (start, end, entry id), events = (number, start, end)."""

    def __init__(self, name, entries, en, skip, plain):
        self.kind = "battle" if name.startswith("hexmap") else "town"
        self.slot = entries[0]["slot"]
        self.name = f"{self.kind}{self.slot:02d}"
        self.base = HEX_RAM if self.kind == "battle" else SCRIPT_RAM + insert.SCRIPT_HEADER_OFF
        data, self.spans = bytearray(), []
        for e in entries:
            blob = insert.encode(en.get(e["id"], e["jp"]), ">")
            if e["id"] in en and e["id"] not in skip:
                self.spans.append((self.base + len(data), self.base + len(data) + len(blob), e["id"]))
            data += blob
        w = struct.unpack(f">{len(data) // 2}H", data)
        i = first = 0
        self.events = []
        while i < len(w):
            if self.kind == "battle" and w[i] == 0xFCA6:
                i += 3
                continue
            if w[i] == 0xFFFF:
                self.events.append((len(self.events), self.base + first * 2, self.base + i * 2 + 2))
                first = i + 1
            i += 1
        if self.kind == "town":  # `FFF8 k FFFF` = go on with event k: wait for a button and stop instead
            w = list(w)
            for i in range(len(w) - 2):
                if w[i] == 0xFFF8 and w[i + 2] == 0xFFFF:
                    w[i:i + 2] = 0xFC30, 0xFC30  # FFFF would shift the event numbers
        if plain or self.kind == "battle":  # on another map the battle effects cover the text or wait for ever
            w, new = self.only_text(w)
            at = lambda a: self.base + new[(a - self.base) // 2] * 2
            self.spans = [(at(a), at(b), i) for a, b, i in self.spans]
            self.events = [(k, at(a), at(b)) for k, a, b in self.events]
        # after the text: portrait 0, open the lower box, go on with event <k>
        self.lead = self.base + len(w) * 2
        self.words = w = [*w, 0xFCB0, 0, 1, 0xFC51, 0xFFF8, 0, 0xFFFF] if self.kind == "town" else w
        self.image = struct.pack(f"{'<' if self.kind == 'battle' else '>'}{len(w)}H", *w)

    def only_text(self, w):
        """the words without the commands that move units, test flags or change the screen, and old index -> new index.
        A text the script takes away by itself waits for a button."""
        out, new, i, pending = [], [], 0, False
        while i < len(w):
            x, n = w[i], 1
            if self.kind == "battle" and x == 0xFCA6:
                n = 3
            elif x in KEEP:
                n += KEEP[x]
            elif x >= 0xF000:
                while i + n < len(w) and w[i + n] < 0x2000:
                    n += 1
            if x < 0xF000 or x in KEEP:
                if pending and x in (0xFFFD, 0xFB01, 0xFFFF):
                    out.append(0xFC30)
                pending = False if x in (0xFC30, 0xFFFD, 0xFB01, 0xFFFF) else pending or 0x2000 <= x < 0xF000
                new.append(len(out))
                out += w[i:i + n]
                new += [len(out)] * (n - 1)
            else:
                new += [len(out)] * n
            i += n
        return out, new + [len(out)]

    def start(self, e):
        """where to start reading: a town event that opens no box (FC50, FC51) before its text follows on another event"""
        w = self.words[(e[1] - self.base) // 2:(e[2] - self.base) // 2]
        text = next((i for i, x in enumerate(w) if 0x2000 <= x < 0xF000), 0)
        return e[1] if self.kind == "battle" or {0xFC50, 0xFC51} & set(w[:text]) else self.lead

    def shown(self, lo, hi):
        return [i for a, b, i in self.spans if a < hi and lo < b]


def slots(plain=False):
    files = insert.load_script()
    en = insert.english(files)
    other = {e["id"] for e, box in boxcheck.boxes(files) if box in ("help", "system_menu", "organise_heading")}  # tools/cards.py
    got = [Slot(n, es, en, other, plain) for n, es in files.items() if n.startswith(("hexmap/", "script/"))]
    return {s.name: s for s in got}, en


def choose(all_slots, en, every, seen):
    """slot name -> events to play: each distinct text once (but none of `seen`), the events with the most new text first"""
    todo = [(s, e, {en[i] for i in s.shown(e[1], e[2])}) for s in all_slots.values() for e in s.events]
    out = collections.defaultdict(list)
    for s, e, texts in sorted(todo, key=lambda x: -len(x[2])):
        if texts and (every or texts - seen):
            out[s.name].append(e)
            seen |= texts
    return {k: sorted(v) for k, v in out.items()}


def play(slot, events, a, number, en, key):
    out = ROOT / a.out / slot.name
    if (out / "done").exists() and (out / "done").read_text() == key:
        return slot.name, "kept", []
    out.mkdir(parents=True, exist_ok=True)
    for f in [*out.glob("*.png"), *out.glob("*.log"), *out.glob("done")]:
        f.unlink()
    (out / "slot.bin").write_bytes(slot.image)
    left, shots, bad, turn = list(events), [], [], 0
    table = [e[1] for e in slot.events][:50]
    while left:
        turn += 1
        run = out / f"r{turn}"
        cmd = [sys.executable, "-X", "utf8", "tools/sk.py", "emu.py", a.cue, "--out", str(run), "--state-in",
               f"work/ms/{'battle' if slot.kind == 'battle' else 'town0' if slot.slot == 41 else 'shop'}.sstate", "--script", "tools/debug/events.lua",
               "--frames", "200000", "--timeout", "240"]
        for k, v in {"KIND": f"'{slot.kind}'", "IMG": f"[[{(out / 'slot.bin').as_posix()}]]", "BASE": hex(slot.base),
                     "NAME": f"'{HERO.hex()}'", "TABLE": "{" + ",".join(map(hex, table)) + "}",
                     "SEGS": "{" + ",".join("{%d,%#x,%#x,%#x}" % (*e, slot.start(e)) for e in left) + "}"}.items():
            cmd += ["--var", f"{k}={v}"]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (out / f"run{turn}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        log = next(iter(run.rglob("log.txt")), None)
        log = log.read_text(encoding="utf-8") if log else ""
        for m in re.finditer(r"^SHOT (\S+) (\w+) (\w+)", log, re.M):
            png = next(iter(run.rglob(m[1])), None)
            if png:
                new = out / f"{turn}_{m[1]}"
                png.replace(new)
                shots.append((new.name, int(m[2], 16), int(m[3], 16)))
        begun = [int(k) for k in re.findall(r"^SEG (\d+)", log, re.M)]
        ended = {int(k) for k in re.findall(r"^END (\d+)", log, re.M)}
        bad += [k for k in begun if k not in ended]
        rest = [e for e in left if e[0] not in begun]
        if not begun:
            bad += [e[0] for e in left]
            break
        left = rest
    seen = [(name, slot.shown(lo, hi)) for name, lo, hi in shots]
    (out / "shots.tsv").write_text("".join(f"{n}\t{' '.join(i)}\n" for n, i in seen), encoding="utf-8")
    nums = sorted({number[en[i]] for _, ids in seen for i in ids})
    write_log(out, nums)
    (out / "done").write_text(key)
    return slot.name, f"{len(shots)} shots, {turn} runs", bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--cue", default="build/riot-stars_en.cue")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--plain", metavar="DIR", help="play the strings DIR's runs did not reach, with the text commands only")
    ap.add_argument("--events", help="only these event numbers, comma separated (one NAME)")
    a = ap.parse_args()
    got, en = slots(bool(a.plain))
    number = strings(en)
    seen = shown_in(ROOT / a.plain, en) if a.plain else set()
    write_strings()
    plan = choose(got, en, a.all, seen)
    if a.events:
        plan = {a.names[0]: [got[a.names[0]].events[int(k)] for k in a.events.split(",")]}
    plan = {k: v for k, v in plan.items() if not a.names or k in a.names}
    build = hashlib.sha1((ROOT / a.cue).with_suffix(".bin").read_bytes()).hexdigest()
    jobs = sorted(plan.items(), key=lambda kv: -len(kv[1]))
    print(f"{len(jobs)} slots, {sum(map(len, plan.values()))} events")
    with ThreadPoolExecutor(a.jobs) as ex:
        for name, what, bad in ex.map(lambda kv: play(got[kv[0]], kv[1], a, number, en, f"{build} {kv[1]}"), jobs):
            print(name, what, f"not finished: {bad}" if bad else "", flush=True)


if __name__ == "__main__":
    main()
