"""The repo's one-command check: every test, the text lint and the box width gate. Exit 1 on any failure."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
cmds = [[sys.executable, "-X", "utf8", "-m", "pytest", "-q", str(t)] for t in sorted((ROOT / "tests").glob("test_*.py"))]
if (ROOT / "tools/batches.py").exists():
    cmds.append([sys.executable, "-X", "utf8", "tools/batches.py", "lint"])
if (ROOT / "tools/boxcheck.py").exists():
    cmds.append([sys.executable, "-X", "utf8", "tools/boxcheck.py"])
procs = [subprocess.Popen(c, cwd=ROOT) for c in cmds]  # the test files are independent
sys.exit(any([p.wait() != 0 for p in procs]))
