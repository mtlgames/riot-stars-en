# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check (phase 6, translation, passed 2026-12-25; its review failed, all Critical and Important
  findings fixed 2026-12-26). Last build: `build/riot-stars_en.bin`, SHA-1 `d6cf12de4b34e8c47f11431c80c6581b77cebcc4`,
  with all text, graphics and movie text in English; smoke ok.
- **Done:**
  - Phases 1-5: recon in `docs/re/`; `tools/debug/warp.lua` + `scenes.tsv` (98 scenes); identity build; `script/` JSON;
    English drawn in all 5 EXEs (`docs/re/text.md` §English text); 41 measured boxes (`docs/boxes.tsv`).
  - Phase 6: all 43 batches (4,853 distinct strings; `b043` holds the menu and system strings that were in no batch)
    translated and each read by the review agent. Story pass: 17 chapters (17 = battle quotes), each reviewed again after
    its last edit until the reviewer said `ok`. Findings that were not followed: `docs/polish.md`, with reasons. Names and
    terms: `glossary.md`; voices: `docs/style-reference.md`; plot: `docs/synopsis.md`. Graphics rows all redrawn
    (`docs/re/graphics.md`), the staff names in the ending movies and the unit names in the opening too.
  - Seen in game on the English build: battle windows, name entry, title menu, chapter card 1, town menu, shop list, world
    map, Move/Army/System menu, options, save, status and stage screens, the race's bet screen, the race itself and its
    result (1ST, 2ND, 1-5, Paid). `tools/boxshots.py --cue build/riot-stars_en.cue --out work/qa/shots_en --intro 16170`
    takes them (race: `shots.py`, state `keiba`).
- **Next (phase 7):**
  - Polish pass: the unticked lines in `docs/polish.md` (Minors of the last story round). A changed chapter needs its story
    review again: `batches.py chapters`, `qa_gate.py init`, `review.py story CHAPTER`, `qa_gate.py verdict`.
  - Set the phase's `check`: `batches.py lint`, `batches.py chapters`, `boxcheck.py`, `qa_gate.py check
    work/qa/story/manifest.tsv work/qa/story/verdicts --polish docs/polish.md`, a `romdiff`-style test in
    `tests/test_insert.py`, build.
- **For phase 8 to look at:** popups and casino art in motion; healing cost and
  "learned" rows (numbers drawn into blanks); terrain effects (Evade, Ambush); shops with a 6-digit price; chapter cards
  2-5; an odd-length hero name (it is padded in front, so `Hey, {player}` shows two spaces for some names).
- **Later:** save editor + stress saves (phase 8, no `--sav-cases` yet).
- **Open bugs:** none known. QA limit: movies can't play headless (`docs/re/engine.md`), so movie text was checked as
  decoded frames only.
- **Not checked:** the class-change list and the damaged-save message on screen; keyboard input in the PCSX-Redux GUI
  (needs a person). The race's Paid row was forced with a poke, not won.
- **Waiting on the user:** nothing blocking. Two notes:
  - The readings of some staff names are guesses (`docs/re/graphics.md` §Movies).
  - About 8,600 movie sectors are encoded again, so the patch carries that much changed video; phase 9's `patchaudit.py`
    may ask for a ruling on it.
