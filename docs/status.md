# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check (phase 6, translation, passed 2026-12-25). Last build: `build/riot-stars_en.bin`,
  SHA-1 `d846e752e7ffcee489039998046847d5156ceba0`, with all text, graphics and movie text in English; smoke ok.
- **Done:**
  - Phases 1-5: recon in `docs/re/`; `tools/debug/warp.lua` + `scenes.tsv` (98 scenes); identity build; `script/` JSON;
    English drawn in all 5 EXEs (`docs/re/text.md` §English text); 41 measured boxes (`docs/boxes.tsv`).
  - Phase 6: all 42 batches (4,852 distinct strings) translated, each read by the review agent and again chapter by
    chapter (16 chapters); Critical and Important findings fixed. Names and terms: `glossary.md`; voices:
    `docs/style-reference.md`; plot: `docs/synopsis.md`. Graphics rows all redrawn (`docs/re/graphics.md`), the staff names
    in the ending movies and the unit names in the opening too.
  - Seen in game on the English build: battle windows, name entry, title menu, chapter card 1, town menu, shop list, world
    map, Move/Army/System menu, options, save, status and stage screens, the race's bet screen. `tools/boxshots.py --cue build/riot-stars_en.cue --out work/qa/shots_en --intro 16170` takes them.
- **Next (phase 7):** set the phase's `check` (lint, boxcheck, `romdiff`-style test in `tests/test_insert.py`, build);
  `docs/polish.md` is ticked.
- **For phase 8 to look at:** popups, race and casino art in motion; healing cost and
  "learned" rows (numbers drawn into blanks); terrain effects (Evade, Ambush); shops with a 6-digit price; chapter cards
  2-5; an odd-length hero name (it is padded in front, so `Hey, {player}` shows two spaces for some names).
- **Later:** save editor + stress saves (phase 8, no `--sav-cases` yet).
- **Open bugs:** none known. QA limit: movies can't play headless (`docs/re/engine.md`), so movie text was checked as
  decoded frames only.
- **Not checked:** the class-change list and the damaged-save message on screen; keyboard input in the PCSX-Redux GUI
  (needs a person); XA movie audio for speech.
- **Waiting on the user:** nothing blocking. Two notes:
  - The readings of some staff names are guesses (`docs/re/graphics.md` §Movies).
  - About 8,600 movie sectors are encoded again, so the patch carries that much changed video; phase 9's `patchaudit.py`
    may ask for a ruling on it.
