"""The repo's one-command check: every test, plus the text lint once there are batches. Exit 1 on any failure."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
cmds = [[sys.executable, "-X", "utf8", "-m", "pytest", "-q", "tests"]]
if (ROOT / "tools/batches.py").exists():
    cmds.append([sys.executable, "-X", "utf8", "tools/batches.py", "check"])
sys.exit(max(subprocess.run(c, cwd=ROOT).returncode != 0 for c in cmds))
