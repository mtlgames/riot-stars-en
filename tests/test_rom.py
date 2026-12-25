import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import check_rom  # noqa: E402


@pytest.mark.skipif(not (ROOT / "rom/Riot Stars (Japan).bin").exists(), reason="no dump")
def test_dump_is_the_supported_one():
    check_rom.check()


def test_wrong_dump_is_refused(tmp_path):
    listing = tmp_path / "rom.sha1"
    listing.write_text("0" * 40 + "  LICENSE\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        check_rom.check(listing)
