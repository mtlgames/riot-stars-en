"""Take the proof shot of every text box in docs/boxes.tsv from the marker build -> work/qa/shots/<box>.png.

python -X utf8 tools/boxshots.py [BOX ...] [--jobs 6]     (build the marker first: tools/marker.py; about 7 minutes; look at them:
the gate only checks that the files exist)
A shot is a tools/shots.py spec. STATES are saved first, level by level, as work/ms/<name>.sstate: they only fit the
build they were saved on, so a run always makes them again. KOUSEI's screen is the state byte 80116130; its battle menu
item is 801c0d1c (docs/re/engine.md).
"""
import argparse
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import shots

ROOT = shots.ROOT
ITEM = "801c0d1c={},80115934=0000,801157f8=01,80115ddc=00,80116130=01"  # open battle menu item N
DEPLOY = "80116130=00,80115f34=00,80115e00=00"
# 80043ee8 is MAIN1's main loop reading its mode: 05000324 = li v1,5 (stage name), 06 (walk in a town);
# f5d9000c07000424 = jal 800367d4 with 7 (start KEIBA)
TURN = "circle4 -56 "
STATES = [
    {"battle": "battle00@9650%9600", "inter": "intermission", "title": "title", "town0": "town00"},
    {"skill": f"battle+{ITEM.format('01')}@780:-600 circle6 -60", "org": "inter+@260:-20 down6 -20 circle6",
     "map": "inter+@700:-20 circle6 -300 circle6"},
    {"town": "map+80043ee8=06000324,50_8009a42c=0100,800ecb76=0b00@600:-20 circle6",
     "keiba": "map+80043ee8=f5d9000c07000424@1600:-20 circle6"},
    {"shop": "town+@320:-10 right6 -20 right6 -20 circle6",
     "list": "town+@620:-10 right6 -20 right6 -20 circle6 -250 circle6 -120 circle6"},
]
SYS = "-20 down6 -20 down6 -20 circle6 -200 circle6"
SHOTS = {
    "battle_dialogue": "battle00@9000",
    "battle_menu": "unitmove",
    "victory_cond": f"battle+{ITEM.format('0b')},80115924=05@80",
    "battle_options": f"battle+{ITEM.format('0c')}@200",
    "battle_system": f"battle+{ITEM.format('0d')},60_80115ddc=0b@80",
    "leave_hero": "battle+80116130=03,801163a0=0100@120",
    "leave_cargo": "battle+80116130=03,801163a0=0100,80166fbf=05@120",
    "leave_next": "battle+80053cac=0800e00300000000,801156ec=0100,80116130=03@120",
    "leave_confirm": "battle+80116130=03@150",
    "item_full": "battle+80116130=02@200",
    "deploy_menu": f"battle+{DEPLOY}@140",
    "deploy_hero": f"battle+{DEPLOY},60_80115e00=0f@110",
    "deploy_confirm": f"battle+{DEPLOY},60_80115e00=03@110",
    "formation_confirm": "battle+80116130=2a,60_801d6de8=00000000,60_801e07c8=00000000@90",
    "terrain_info": "battle+@300:-40 cross6 -20 cross6 -20 cross6 -20 up60 -20 left30 -20 triangle6",
    "status_label": "battle+80116130=28@200",
    "item_get": "battle+8003a0b0=0800e00305000224,80115c8c=0500,80116130=5a@250",
    "skill_help": "skill+@260:-10 circle6 -80 triangle6",
    "skill_prompt": "skill+@260:-10 circle6 -80 circle6",
    "title_menu": "title+@60",
    "name_prompt": "name",
    "save_prompt": f"inter+@500:{SYS}",
    "memcard_msg": f"inter+@680:{SYS} -150 circle6",
    "save_title": f"inter+@1700:{SYS} -150 circle6 -100 left6 -20 circle6 -900 circle6",
    "system_menu": "inter+@300:-20 down6 -20 down6 -20 circle6",
    "organise_heading": "org+@60",
    "help": "org+@200:-20 triangle6",
    "class_name": "org+@500:-20 circle6 -60 circle6 -60 circle6 -30 triangle6 -60 circle6",
    "map_place_name": "map+@60",
    "stage_name": "map+80043ee8=05000324,800e97b4=0500@220:-20 circle6",
    "place_name": "town+@60",
    "shop_list": "town+@620:-10 right6 -20 right6 -20 circle6 -250 circle6 -120 circle6",
    "town_dialogue": "town0+@60",
    "narration": "intermission@12980",
    "chapter_title": "inter+@60",
    "horse_name": f"keiba+@900:{TURN * 14}",
}


def run(specs, args, save=False):
    jobs = []
    for n, (name, spec) in enumerate(specs.items()):
        a = SimpleNamespace(out=f"work/qa/boxshots/{name}", cue=args.cue, shot_every=2000, save=name if save else None,
                            scenes=[spec])
        jobs.append((n, spec, a))
    with ThreadPoolExecutor(args.jobs) as ex:
        got = list(ex.map(shots.run, jobs))
    bad = [name for name, (_, code, png) in zip(specs, got) if code or not png]
    if save:
        assert not bad, f"no state: {bad}"
        return bad
    for name, (_, code, png) in zip(specs, got):
        if name not in bad:
            shutil.copy(png.with_name("final.png"), ROOT / args.out / f"{name}.png")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("boxes", nargs="*")
    ap.add_argument("--cue", default="build/riot-stars_marker.cue")
    ap.add_argument("--out", default="work/qa/shots", help="another folder for shots of the English build")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--keep-states", action="store_true", help="reuse work/ms (same build as last time)")
    ap.add_argument("--states", action="store_true", help="make every state and no shot (for tour.py and cards.py)")
    ap.add_argument("--intro", type=int, help="stop mashing here, a few pages before the first town: 15470 on the English build "
                    "(±400; if longer intro text moves it further, tools/cards.py fails: look at work/qa/boxshots/inter)")
    a = ap.parse_args()
    if a.intro:
        # cross ends each story page, then moves the town's cursor to Exit and stays there: any page count up to 8 works
        STATES[0]["inter"] = f"intermission@{a.intro + 3000}%{a.intro}:{'-200 cross6 ' * 8}-100 circle6 -100 circle6 -300 circle6 -200 square6 -200 cross6"
        STATES[1]["map"] = "inter+@900:-20 circle6 -300 circle6 -250 circle6 -100 up6"  # one page more to press; end on a town
    (ROOT / a.out).mkdir(parents=True, exist_ok=True)
    (ROOT / "work/ms").mkdir(parents=True, exist_ok=True)
    todo = {k: v for k, v in SHOTS.items() if not a.boxes or k in a.boxes}
    assert not a.boxes or len(todo) == len(set(a.boxes)), f"boxes are {', '.join(SHOTS)}"
    if a.states:
        todo = {}
    need = {k for level in STATES for k in level} if a.states else {v.split("+")[0] for v in todo.values()}
    for level in reversed(STATES):
        need |= {v.split("+")[0] for k, v in level.items() if k in need}
    for level in [] if a.keep_states else STATES:
        run({k: v for k, v in level.items() if k in need}, a, save=True)
    bad = run(todo, a)
    print(f"{len(bad)} boxes without a shot", *bad)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
