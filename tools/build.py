"""Build Riot Stars (SLPS-00829) disc image into build/riot-stars_<lang>.bin/.cue.

Always calls check_rom.check() first. Unpacks the verified original cue with relative paths into a clean staging
directory so layout.xml never points at an absolute/stale tree, optionally applies patches, then repacks with mkpsxiso.
"""
import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import check_rom  # noqa: E402
import insert  # noqa: E402

ROM_CUE = ROOT / "rom/Riot Stars (Japan).cue"
ROM_BIN = ROOT / "rom/Riot Stars (Japan).bin"
MKPSXISO_DIR = ROOT / "tools/mkpsxiso/mkpsxiso-2.30-win64"
DUMPSXISO = MKPSXISO_DIR / "dumpsxiso.exe"
MKPSXISO = MKPSXISO_DIR / "mkpsxiso.exe"


def _require_tool(path):
    if not path.is_file():
        sys.exit(f"missing {path.relative_to(ROOT)}: fetch mkpsxiso with `python -X utf8 tools/sk.py fetch_emu.py mkpsxiso`")


def sha1_file(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


def unpack_disc(cue_path, stage_dir):
    """Extract cue_path into stage_dir/tree with relative paths in stage_dir/layout.xml."""
    _require_tool(DUMPSXISO)
    stage_dir = Path(stage_dir).resolve()
    stage_dir.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        [str(DUMPSXISO), "-x", "tree", "-s", "layout.xml", str(Path(cue_path).resolve())],
        cwd=stage_dir,
        stdin=subprocess.DEVNULL,  # a harness may hand us an invalid stdin handle (WinError 6)
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"dumpsxiso failed ({res.returncode}):\n{res.stdout}\n{res.stderr}")
    layout = stage_dir / "layout.xml"
    xml = layout.read_text(encoding="utf-8")
    if 'source="tree"' not in xml or 'file="tree/license_data.dat"' not in xml:
        raise RuntimeError(f"layout.xml does not use relative tree/ paths:\n{xml[:400]}")
    return stage_dir / "tree", layout


def pack_disc(layout_xml, out_bin, out_cue):
    """Build out_bin and out_cue from layout_xml (resolving source paths relative to layout_xml's directory)."""
    _require_tool(MKPSXISO)
    layout_xml = Path(layout_xml).resolve()
    out_bin = Path(out_bin).resolve()
    out_cue = Path(out_cue).resolve()
    out_bin.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        [str(MKPSXISO), "-y", "-o", str(out_bin), "-c", str(out_cue), layout_xml.name],
        cwd=layout_xml.parent,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"mkpsxiso failed ({res.returncode}):\n{res.stdout}\n{res.stderr}")
    return out_bin, out_cue


def build(out_dir=ROOT / "build", name=None, lang="en", identity=False, patch_fn=None, work_dir=None):
    """Verify the source dump, unpack cleanly, optionally patch, and repack the disc image."""
    check_rom.check()
    name = name or f"riot-stars_{lang}"
    out_dir = Path(out_dir).resolve()
    out_bin = out_dir / f"{name}.bin"
    out_cue = out_dir / f"{name}.cue"

    def _run(stage):
        tree, layout = unpack_disc(ROM_CUE, stage)
        if not identity and patch_fn is not None:
            patch_fn(tree)
        pack_disc(layout, out_bin, out_cue)

    if work_dir is not None:
        _run(Path(work_dir))
    else:
        with tempfile.TemporaryDirectory(prefix="riot_stars_build_") as tmp:
            _run(Path(tmp))
    return out_bin, out_cue


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=ROOT / "build", help="output directory (default: build/)")
    ap.add_argument("--name", default=None, help="output base filename (default: riot-stars_<lang>)")
    ap.add_argument("--lang", default="en", help="target language code (default: en)")
    ap.add_argument("--identity", action="store_true", help="skip patching and repack the original disc verbatim")
    ap.add_argument("--work-dir", type=Path, default=None, help="keep unpacked staging files in this directory")
    args = ap.parse_args(argv)
    out_bin, out_cue = build(
        out_dir=args.out_dir,
        name=args.name,
        lang=args.lang,
        identity=args.identity,
        patch_fn=insert.patch_tree,
        work_dir=args.work_dir,
    )
    print(f"built {out_bin.name} ({out_bin.stat().st_size} bytes) sha1={sha1_file(out_bin)}")
    print(f"cue   {out_cue.name}")


if __name__ == "__main__":
    main()
