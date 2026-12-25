"""layout() wraps prose to the box and prose() undoes it; every string has one translation key and a known box."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import batches

ENTRIES = batches.index()


def first(box):
    return next(e for e in ENTRIES.values() if batches.box_of(e) == box)


def test_layout():
    e = first("town_dialogue")
    text = "I have been waiting for you, " * 4 + "{player_s:0000}. {page} Now go!"
    out = batches.layout(e, text)
    for page in out.split("{page}"):
        assert page.removeprefix("{nl}").count("{nl}") < 4  # 4 lines between waits
    assert all(len(line) <= 24 for line in batches.lines(out))
    assert out.endswith("{page}{nl}Now go!")
    assert batches.layout(e, out) == out
    assert batches.prose(e, out) == " ".join(text.split())
    assert batches.layout(e, batches.prose(e, out)) == out


def test_boxes_end_with_a_sentence():
    e = first("town_dialogue")
    out = batches.layout(e, "This one fills three lines of the box, more or less. This one would be cut in half by the wait.")
    assert "less.{page}{nl}This one" in out
    out = batches.layout(e, "Fay! We came!{nl}Timmie!? What are you doing?")  # two speakers
    assert batches.prose(e, out) == "Fay! We came!{nl}Timmie!? What are you doing?"


def test_menu_rows():
    e = ENTRIES["hexmap_11_0015"]  # text, then two options with a free cell for the cursor
    out = batches.layout(e, "You'd finish off poor little Maya?{nl} Spare her{nl}Don't spare her")
    assert out.endswith("Maya?{nl}  Spare her{nl}  Don't spare her")
    assert batches.layout(e, batches.prose(e, out)) == out
    out = batches.layout(e, "One line that fills the box here, two, and so three.{nl}Spare her{nl}No")
    assert out.endswith("three.{page}{nl}  Spare her{nl}  No")


def test_wide_ascii_needs_english_and_keeps_its_rows():
    e = ENTRIES["hexmap_36_0005"]  # Eurus's machine code: no kana, starts on a new row
    assert batches.needs_english({**e, "en": ""})
    assert batches.needs_english({**ENTRIES["hexmap_43_0116"], "en": ""})  # only the hero's name
    assert batches.layout(e, "{nl} ori v1,zero{nl} sll v1,$00a") == "{nl} ori v1,zero{nl} sll v1,$00a"


def test_fixed_box_too_long():
    e = first("help")
    assert batches.width_problems(e, batches.layout(e, "word " * 30))
    assert not batches.width_problems(e, batches.layout(e, "word " * 10))


def test_honorifics():
    e, terms = {**first("town_dialogue"), "jp": "{player_s:0000}{nl}君、隊長さん！"}, [(["隊長"], ["Captain"], [])]
    assert "honorific 君 needs -kun" in batches.problems(e, "{player_s:0000}, Captain!", terms)
    assert batches.problems(e, "{player_s:0000}-kun, Captain!", terms) == []  # 隊長 is no name
    e["jp"] = "{player_s:0000}、君は"  # "you"
    assert batches.problems(e, "{player_s:0000}, you", terms) == []


def test_every_spoken_line_is_in_a_chapter(tmp_path):
    assert batches.chapters(batches.ROOT / "docs/synopsis.md", tmp_path) == 0


def test_shared_translation():
    assert len(ENTRIES) < len(batches._BOX)
    for key, e in ENTRIES.items():
        assert batches.entry_key(e) == key == e["id"]
