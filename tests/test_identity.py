import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402

HAS_BUILD_INPUTS = build.ROM_BIN.is_file() and build.DUMPSXISO.is_file() and build.MKPSXISO.is_file()


@pytest.mark.skipif(not HAS_BUILD_INPUTS, reason="no dump or mkpsxiso")
def test_identity_build_is_byte_identical(tmp_path):
    out_bin, out_cue = build.build(out_dir=tmp_path, name="identity", identity=True)
    assert out_bin.stat().st_size == build.ROM_BIN.stat().st_size
    assert build.sha1_file(out_bin) == build.sha1_file(build.ROM_BIN)
    cue_text = out_cue.read_text(encoding="utf-8")
    assert 'FILE "identity.bin" BINARY' in cue_text


@pytest.mark.skipif(not HAS_BUILD_INPUTS, reason="no dump or mkpsxiso")
def test_build_packs_modified_tree(tmp_path):
    marker = b"RIOT_STARS_IDENTITY_MARKER_1234"

    def patch_marker(tree):
        target = tree / "SYSTEM.CNF"
        data = target.read_bytes()
        assert len(data) > len(marker)
        target.write_bytes(marker + data[len(marker):])

    out_bin, _ = build.build(out_dir=tmp_path, name="marked", identity=False, patch_fn=patch_marker)
    assert marker in out_bin.read_bytes()
