"""Width gate: which box every string is drawn in, and does its English fit there.

python -X utf8 tools/boxcheck.py            write work/boxes/text.tsv, run the skill's boxes.py on it and docs/boxes.tsv,
                                            then check the 8x8 name font in pixels (exit 1 on any problem)
Shots for docs/boxes.tsv: tools/boxshots.py.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font
import insert

ROOT = Path(__file__).resolve().parents[1]
TOKEN = re.compile(r"\{[^}]*\}|\[[0-9A-F]{2}\]")
# {player_s:N} in SCRIPT.BIN (MAIN1 8002f0e0): widest thing drawn, in letters. 0 = player's name, 1/2/6 = number of up to
# 6 full-width digits, 3 = weapon or item, 4 = class, 5 = unit
VARS = {0: 8, 1: 12, 2: 12, 3: 18, 4: 18, 5: 14, 6: 12}
# small font: pixels before the next thing on the screen (status panel: terrain icon after a unit name)
PIXELS = {"unit_name": 56, "class_kana": 72, "weapon_name": 72, "item_name": 72, "skill_name": 72, "horse_name": 72}
GROUP = {  # table -> box, where a table is drawn in one box
    "battle_menu": "battle_menu", "terrain_info": "terrain_info", "victory_conds": "victory_cond", "item_get": "battle_dialogue",
    "ss_skill_prompts": "skill_help", "skill_descs": "skill_help", "kousei_memcard": "battle_system",
    "retreat_quote": "battle_dialogue", "boss_quote_4": "battle_dialogue",
    "unit_names": "unit_name", "weapons": "weapon_name", "items_extra": "item_name", "classes": "class_name",
    "classes_k": "class_kana", "classes_k_no0": "class_kana", "skills_1": "skill_name", "skills_2": "skill_name",
    "chapters": "chapter_num", "chap_sub": "chapter_title", "stages": "stage_name", "places": "place_name",
    "map_places": "map_place_name", "horse_names": "horse_name", "memcard": "memcard_msg", "save_prompts": "save_prompt",
    "name_entry_grid": "name_entry_grid", "save_clear_fmt": "save_title", "suspend_titles": "save_title",
}
PROMPTS = ["victory_cond", "battle_options", "battle_system", "deploy_confirm", "deploy_hero", "formation_confirm", "item_full",
           "item_full", "leave_hero", "leave_next", "leave_confirm", "leave_cargo", "item_full"]
SKIP = {"now_loading": "already Latin",
        "misc_aiueo": "no reference in the EXE", "misc_arakure": "copied to the stack and never drawn (800a39cc)"}
HELP_SLOT, HELP_TALK = 40, range(865, 1213)  # SCRIPT.BIN slot 40: menus and descriptions, but these are map dialogue


def boxes(files):
    """Yield (entry, box) for every translatable string."""
    slot40 = files[f"script/slot_{HELP_SLOT}.json"]
    descs = {e["jp"] for i, e in enumerate(slot40) if e["status"] != "data" and i not in HELP_TALK}
    for name, es in files.items():
        speed = None
        for i, e in enumerate(es):
            if e["status"] == "data":
                m = re.findall(r"\[FF\]\[FA\]\[00\]\[(..)\]", e["jp"])
                speed = m[-1] if m else speed
                continue
            table = re.sub("^kousei_(?=retreat|boss)", "", e.get("table") or "")
            if name.startswith("hexmap"):
                box = "battle_dialogue"
            elif name.startswith("script"):
                if e["slot"] == HELP_SLOT and i == 8:
                    box = "system_menu"
                elif e["jp"].startswith("\u3000{nl}\u3000{nl}"):
                    box = "organise_heading"
                elif e["jp"] in descs and not (e["slot"] == HELP_SLOT and i in HELP_TALK):
                    box = "help"
                else:  # text at the fixed speed 2 is the full-screen narration
                    box = "narration" if speed == "02" else "town_dialogue"
            elif table == "small":
                box = e["group"]
            elif table == "battle_prompts":
                box = PROMPTS[int(e["id"][-3:])]
            elif table == "title_and_name":
                box = "title_menu" if "_menu_" in e["id"] else "name_prompt"
            elif table == "save_labels":
                box = "save_title" if e["id"].endswith(("clear_fmt", "prologue_clear")) else "save_label"
            elif table in SKIP:
                continue
            else:
                box = GROUP[table]
            yield e, box


def drawn(text, en=False):
    """As drawn: codes removed, variables at their widest, page and line breaks as \\n; an odd English run takes a space."""
    text = re.sub(r"\{(nl|page)\}", "\n", text)
    text = re.sub(r"\{player_s:000(\d)\}", lambda m: "\0" * VARS[int(m[1])], text)
    text = re.sub(r"\{player:0000\}", "\0" * VARS[0], text)
    if en:
        text = re.sub(r"([ -~]+)(?=\0)", lambda m: m[1] + " " * (len(m[1]) % 2), text)
    return "\n".join(line.rstrip("\u3000 ") for line in TOKEN.sub("", text).replace("\0", "#").split("\n"))


def main():
    files = insert.load_script()
    en = insert.english(files)
    rows, bad = [], []
    for e, box in boxes(files):
        jp, text = e["jp"], en.get(e["id"], "")
        if box == "memcard_msg":  # rows of 16 cells, no break code
            flat = TOKEN.sub("", jp)
            jp = "{nl}".join(flat[i:i + 16] for i in range(0, len(flat), 16))
        jp = drawn(jp).strip("\u3000") if e.get("table") in insert.CENTRED else drawn(jp)
        text = drawn(text, en=True)
        if box == "battle_options":  # one string cut into rows of 14 on purpose
            text = "\n".join(text[i:i + 14].rstrip() for i in range(0, len(text), 14))
        rows.append([e["id"], box, jp.replace("\n", "\\n"), text.replace("\n", "\\n")])
        if box in PIXELS and text and font.small_width(text) > PIXELS[box]:
            bad.append(f"{box}: {e['id']} {text!r} is {font.small_width(text)} px, room for {PIXELS[box]}")
    assert not any("\t" in c for r in rows for c in r)
    out = ROOT / "work/boxes/text.tsv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    code = subprocess.run([sys.executable, "-X", "utf8", "tools/sk.py", "boxes.py", str(out), "docs/boxes.tsv"], cwd=ROOT).returncode
    print(*bad, sep="\n", end="\n" if bad else "")
    print(f"{len(rows)} strings, {len({r[1] for r in rows})} boxes, {len(bad)} names over their pixels")
    return 1 if code or bad else 0


if __name__ == "__main__":
    sys.exit(main())
