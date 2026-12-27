# Riot Stars (PS1, SLPS-00829) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work. `python -X utf8 tools/sk.py <script> ARGS` runs one of its scripts. Never paste a `plugins/cache/<hash>` path.

After cloning: `git config core.hooksPath tools/hooks`.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py` -> build/riot-stars_en.cue/.bin (calls `tools/check_rom.py` first)
- Check:    `python -X utf8 tools/check.py` (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 tools/sk.py emu.py build/riot-stars_en.cue --out work/qa/smoke --route tools/routes/boot.txt --script tools/lua/skipmovie.lua --smoke`
- Warp:     `python -X utf8 tools/sk.py emu.py "rom/Riot Stars (Japan).cue" --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='battle07'" --frames 6000 --sheet` (names, `VIEW=`: warp.lua header; all states: phase 2 check in `docs/status.json`)
- Marker:   `python -X utf8 tools/marker.py` -> build/riot-stars_marker.cue, every string shows its id (`--set ID=TEXT`, `--only REGEX`)
- Boxes:    `python -X utf8 tools/boxcheck.py` (width gate, `docs/boxes.tsv`); proof shots of every box: `tools/boxshots.py`
- Shots:    `python -X utf8 tools/shots.py work/qa/x town00 "battle+80116130=28@200" --cue build/riot-stars_en.cue` (warps, or state + RAM poke; recipes in `boxshots.py`)
- QA tour:  `python -X utf8 tools/boxshots.py --states --cue build/riot-stars_en.cue --intro 15470` (new build = new states), then `tools/tour.py` (events), `tools/cards.py` (all else), `tools/movieshots.py`, `tools/sheets.py` (order: `tools/tour_all.py`); check: `tools/qa_check.py`
- Text:     `python -X utf8 tools/batches.py lint` (also `split`, `merge`, `fix FILE.tsv` = `id<TAB>English`, `chapters`; it wraps lines itself). Who speaks: `tools/speakers.py`
- Review:   `python -X utf8 tools/review.py batch b006` or `story [CHAPTER]` -> work/review/; then `tools/findings.py show|fix`
- Graphics: `python -X utf8 tools/gfx.py` (sheets), `tools/gfx_cards.py`, `tools/movies.py` + `tools/mdec.py` (text in STR movies); the build runs them
- Unpack:   `tools/mkpsxiso/mkpsxiso-2.30-win64/dumpsxiso.exe -x work/tree -s work/layout.xml "rom/Riot Stars (Japan).cue"`
- Disasm:   `python -X utf8 tools/psxdis.py work/tree/MAIN1.EXE 8003dd4c 60`
- Release:  `python -X utf8 tools/release.py` (phase 9; patch + verify; never publish without the user)
- Clean:    `python -X utf8 "$(python tools/skill.py)/scripts/clean.py"` (lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original disc: `rom/Riot Stars (Japan).bin` + `.cue` (gitignored; SHA-1 in `rom.sha1`).
- Tools, all gitignored, all from `tools/sk.py fetch_emu.py <name>`: `pcsx` (PCSX-Redux QA fork qa-3), `psx-bios` (`tools/bios/scph5500.bin`), `mkpsxiso` 2.30, `armips` 0.11.0, `xdelta3` 3.1.0. URLs: `tools/<name>/SOURCE.txt`.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (JSON). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Every emulator run needs `--script tools/lua/skipmovie.lua`: movies hang headless PCSX-Redux on black (`docs/re/engine.md`).
- Confirm is circle: `--mash-key circle`.
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose.
- The user's decisions: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce, fix, commit with `Fixes #N`, update `docs/status.md`.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
