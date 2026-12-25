import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import cards


def test_one_picture_under_two_texts_counts_for_neither():
    got = [("a.png", ["Sword"]), ("b.png", ["Bow"]), ("c.png", ["Axe"]), ("d.png", ["Axe"])]
    pixels = {"a.png": 1, "b.png": 1, "c.png": 2, "d.png": 2}.get
    assert cards.unproven(got, pixels) == (got[2:], ["a.png", "b.png"])
    assert cards.unproven([("casino.png", []), ("double.png", [])], lambda png: 0)[0] == []
