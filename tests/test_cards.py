import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import cards
import tour


def test_shown_texts_are_read_with_the_log_s_own_numbers(tmp_path):
    text = tmp_path / "town10/text"
    text.mkdir(parents=True)
    (text / "strings.tsv").write_text("a\t1\nb\t2\n", encoding="utf-8")
    (text / "log.txt").write_text("TEXT 2\n", encoding="utf-8")
    assert tour.shown_in(tmp_path, {"new": "one more string", "a": "A", "b": "B"}) == {"B"}


def test_one_picture_under_two_texts_counts_for_neither():
    got = [("a.png", ["Sword"]), ("b.png", ["Bow"]), ("c.png", ["Axe"]), ("d.png", ["Axe"])]
    pixels = {"a.png": 1, "b.png": 1, "c.png": 2, "d.png": 2}.get
    assert cards.unproven(got, pixels) == (got[2:], ["a.png", "b.png"])
    assert cards.unproven([("casino.png", []), ("double.png", [])], lambda png: 0)[0] == []
