"""Turn review reports (tools/review.py) into a fix file for tools/batches.py fix, after a person or agent judged them.

python -X utf8 tools/findings.py show b006 [story_01_..]            each finding: severity, reason, = English now, > suggestion
python -X utf8 tools/findings.py fix OUT.tsv [--skip ID,ID] [--patch FILE] b006 ..
  Writes the suggested lines, first report wins. Suggestions much shorter than the line now are listed, not written: they
  quote one speaker of several. FILE: `id<TAB>old words<TAB>new words` replaces a phrase, or `id<TAB><TAB>whole line`.
"""
import argparse
import re
from pathlib import Path

import batches

ROOT = Path(__file__).resolve().parents[1]
ID = r"\b((?:hexmap|script|kousei|casino|keiba|main1|slps_008_29)_[a-z0-9_]*\d)\b"
STAT = r" (?=(?:Attack|Defense|Magic Defense|Gem Type|Raises)\b)"


def findings(name):
    """(severity letter, id, the report's line, suggested English or '')"""
    level = ""
    for line in (ROOT / f"work/review/{name}.md").read_text(encoding="utf-8").splitlines():
        if m := re.match(r"#+ .*?(Critical|Important|Minor|Assessment)", line):
            level = m[1]
        elif level and level != "Assessment" and (found := re.search(ID, line)):
            ticks = re.findall(r"`([^`]+)`", line)
            new = ticks[-1] if ticks and not re.fullmatch(r"[a-z0-9_]+", ticks[-1]) and not batches.JAPANESE.search(ticks[-1]) else ""
            yield level[0], found[1], line, new


def show(entries, names):
    for name in names:
        for level, i, line, new in findings(name):
            why = re.sub(r"^\W*`?[a-z0-9_]+`?\W*", "", line).replace(f"`{new}`", "")
            now = batches.prose(entries[i], entries[i]["en"]) if i in entries else "?"
            print(f"{level} {i} {why[:230]}\n   = {now[:260]}\n   > {new[:260]}")


def tidy(entry, new):
    new = re.sub(r"\s*—\s*", " -- ", new).replace("’", "'").replace("…", "...")
    if batches.box_of(entry) == "help" and "{nl}" not in new:
        head, *stats = re.split(STAT, new, maxsplit=1)
        if stats and len(head) <= 32:
            new = head + "{nl}" + stats[0]  # the stats stand on the second line
    return new


def fix(entries, out, skip, patches, names):
    done = {}
    for line in Path(patches).read_text(encoding="utf-8").splitlines() if patches else []:
        i, old, new = line.split("\t")
        now = batches.prose(entries[i], entries[i]["en"])
        assert old in now, f"{i}: {old!r} is not in {now!r}"
        done[i] = now.replace(old, new) if old else new
    for name in names:
        for _, i, _, new in findings(name):
            if not new or i in skip or i in done or i not in entries:
                continue
            now = batches.prose(entries[i], entries[i]["en"])
            if len(new) < len(now) * .6:
                print(f"partial {i}\n   = {now}\n   > {new}")
                continue
            done[i] = tidy(entries[i], new)
    Path(out).write_text("".join(f"{i}\t{en}\n" for i, en in done.items()), encoding="utf-8", newline="\n")
    print(len(done), "lines in", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["show", "fix"])
    ap.add_argument("names", nargs="+")
    ap.add_argument("--skip", default="")
    ap.add_argument("--patch")
    a = ap.parse_intermixed_args()
    index = batches.index()
    if a.what == "show":
        show(index, a.names)
    else:
        fix(index, a.names[0], set(a.skip.split(",")), a.patch, a.names[1:])
