"""Independent reviews of the translation through the skill's review agent, four at a time.

python -X utf8 tools/review.py batch b006 b007 ..     one report a batch      -> work/review/b006.md
python -X utf8 tools/review.py story [CHAPTER ..]     one report a chapter    -> work/review/story_<chapter>.md
The agent can't open files, so the prompt carries the brief, the voices, the terms and the text.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/review"
AGENT = "antigravity:gemini-4-neon-high"
NOTE = """Everything you need is below; don't open files or run anything. Machine checks already passed: ids, codes, widths,
glossary spellings. Line breaks are left out, the game wraps the text. {page} is a button press. Button presses that
fall where a full box ends are in the game but left out here, so never report a missing {page}. An English line that starts with {nl} goes on in a box that still
shows the text before it (checked on screen): there is no blank row, so don't report it. English may be about
twice as long as the Japanese at most, so it is subtitle style on purpose: report lost information, not brevity. Report
only what you can prove from the Japanese, with the exact id and a suggested English line.
"""


def text(path):
    return (ROOT / path).read_text(encoding="utf-8")


def prompt(kind, name):
    if kind == "batch":
        pairs = OUT / f"pairs_{name}.txt"
        subprocess.run([sys.executable, "-X", "utf8", ROOT / "tools/batches.py", "pairs", name, "--out", pairs], check=True, cwd=ROOT,
                       stdout=subprocess.DEVNULL)
        parts = [text("docs/reviewer-brief.md"), text("docs/style-reference.md"), "# Terms\n" + text(f"build/terms_{name}.txt")]
    else:
        pairs = ROOT / f"work/qa/story/chapters/{name}.txt"
        terms = text("glossary.md").split("### Unit names")[0]
        parts = [text("docs/story-reviewer-brief.md"), text("docs/synopsis.md"), text("docs/style-reference.md"), terms]
    return "\n\n".join([NOTE, *parts, "# TEXT TO REVIEW\n" + pairs.read_text(encoding="utf-8")])


def review(job):
    kind, name = job
    out = OUT / (f"{name}.md" if kind == "batch" else f"story_{name}.md")
    run = subprocess.run([sys.executable, "-X", "utf8", ROOT / "tools/sk.py", "review_agent.py", AGENT, "--out", out], input=prompt(kind, name),
                         encoding="utf-8", capture_output=True, cwd=ROOT)
    return name, run.returncode, out if run.returncode == 0 else run.stderr[-300:]


def main():
    kind, names = sys.argv[1], sys.argv[2:]
    if kind == "story" and not names:
        names = sorted(p.stem for p in (ROOT / "work/qa/story/chapters").glob("*.txt"))
    OUT.mkdir(parents=True, exist_ok=True)
    failed = 0
    with ThreadPoolExecutor(4) as pool:
        for name, code, what in pool.map(review, [(kind, n) for n in names]):
            print(name, "ok" if code == 0 else "FAILED", what, flush=True)
            failed += code != 0
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
