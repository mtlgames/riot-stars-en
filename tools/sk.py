"""Run a skill script by name, the same from any shell: python -X utf8 tools/sk.py emu.py ARGS..."""
import os
import subprocess
import sys

from skill import SCRIPTS

sys.exit(subprocess.run([sys.executable, "-X", "utf8", os.path.join(SCRIPTS, sys.argv[1]), *sys.argv[2:]]).returncode)
