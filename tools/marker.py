"""Marker build: every string shows its own id, padded with a ruler to the width of its box.

python -X utf8 tools/marker.py [--only REGEX] [--set ID=TEXT ...]     -> build/riot-stars_marker.cue
Ids on screen: b07.123 battle (HEXMAP slot, entry), t41.456 town (SCRIPT slot, entry), else <table letter><number>.
--only marks just the ids that match (the rest stays Japanese), for bisecting a hang; --set gives one string its own text.
"""
import argparse
import re
import sys

import build
import insert
from tbl import TOKEN

RULER = "1234567890" * 20
# letters per line of each box: docs/boxes.tsv has the measurements
WIDTH = {"battle_dialogue": 24, "town_dialogue": 24, "intermission_help": 32}
LETTER = {"unit_names": "U", "classes": "C", "classes_k": "K", "classes_k_no0": "K", "weapons": "W", "items_extra": "X",
          "skills_1": "S", "skills_2": "T", "places": "P", "map_places": "M", "stages": "G", "memcard": "Q",
          "kousei_memcard": "q", "terrain_info": "I", "victory_conds": "V", "battle_menu": "B", "battle_prompts": "b",
          "ss_skill_prompts": "s", "skill_descs": "D", "horse_names": "H", "kousei_retreat_quote": "r", "kousei_boss_quote_4": "z",
          "chapters": "c", "chap_sub": "d", "item_get": "g"}
KEEP = {"name_entry_grid", "suspend_titles", "save_labels", "save_clear_fmt", "now_loading"}  # parsed by code or full width


def label(e):
    m = re.match(r"(hexmap|script)_(\d+)_(\d+)", e["id"])
    if m:
        return f"{'bt'[m[1] == 'script']}{m[2]}.{int(m[3])}"
    num = re.search(r"(\d+)$", e["id"])
    return LETTER.get(e["table"], "?") + (str(int(num[1])) if num else e["id"].split("_")[-1])


def fill(tag, n):
    """`tag|` then a ruler whose digits give the column (mod 10), n letters."""
    s = tag + "|"
    return (s + "".join(str((i + 1) % 10) for i in range(len(s), n)))[:n]


def marker(e):
    plain = e["id"].endswith(("_file1", "_file2", "_no_data", "_corrupt"))  # save labels drawn as they are
    if e["table_"] in KEEP and not plain or e["table_"] == "small":
        return e["en"]
    tag, jp = label(e), e["jp"]
    if "slot" not in e and e["table_"] not in insert.MOVABLE | insert.STREAMS:  # fixed record: bare text
        cells = len(TOKEN.sub("", jp))
        if e["table_"] == "memcard":
            return "{nl}".join(fill(tag, 30) for _ in range(cells // 16))
        return fill(tag, cells * 2)
    width, out, i, first = WIDTH.get(e["group"]), [], 0, True
    while i < len(jp):
        m = TOKEN.match(jp, i)
        if m:
            out.append(m[0])
            i = m.end()
            continue
        j = i
        while j < len(jp) and not TOKEN.match(jp, j):
            j += 1
        n = 2 * (j - i)
        if jp[i:j].strip("\u3000"):
            if e["slack"]:  # full width while the slot has room for it
                grow = max(0, min(width - n, e["slack"][0]))
                e["slack"][0] -= grow
                n += grow
            out.append(fill(tag if first else "", n) if first else fill("", n))
            first = False
        else:
            out.append(jp[i:j])
        i = j
    return "".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default="")
    ap.add_argument("--set", action="append", default=[], metavar="ID=TEXT")
    ap.add_argument("--name", default="riot-stars_marker")
    a = ap.parse_args()
    fixed = dict(s.split("=", 1) for s in a.set)
    slack = {}

    def text(e):
        if e["id"] in fixed:
            return fixed[e["id"]]
        if a.only and not re.search(a.only, e["id"]):
            return ""
        e["table_"] = e.get("table") or ""
        e["slack"] = None
        if "slot" in e:
            key = (e["container"], e["slot"])
            e["slack"] = slack.setdefault(key, [ROOM[key]])
        if e["id"] not in memo:
            memo[e["id"]] = marker(e)
        return memo[e["id"]]

    memo = {}
    ROOM = {}
    for name, es in insert.load_script().items():
        if es and "slot" in es[0]:
            used = sum(x["len"] for x in es)
            size = insert.HEXMAP_TEXT_MAX if name.startswith("hexmap") else insert.SCRIPT_SLOT - insert.SCRIPT_HEADER_OFF
            ROOM[es[0]["container"], es[0]["slot"]] = size - used - 64
    out_bin, out_cue = build.build(name=a.name, patch_fn=lambda tree: print(insert.patch_tree(tree, text), "strings marked"))
    print(out_cue, build.sha1_file(out_bin))


if __name__ == "__main__":
    sys.exit(main())
