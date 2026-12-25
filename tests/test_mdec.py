"""Movie frames: blocks survive the bitstream, and pixels survive the blocks."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import mdec  # noqa: E402


def test_blocks_and_pixels_roundtrip():
    rng = np.random.default_rng(1)
    pixels = [rng.normal(0, 40, (8, 8)).cumsum(0).clip(-120, 120) for _ in range(12)]  # two macroblocks
    blocks = [mdec.from_pixels(p, 1) for p in pixels]
    data = mdec.build(1, blocks)
    q, back = mdec.parse(data, macroblocks=2)
    assert q == 1 and back == blocks and mdec.build(q, back) == data
    for p, b in zip(pixels, back):
        assert abs(mdec.to_pixels(b, 1) - p).mean() < 3
