# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate (phase 5 engine spike and marker build passed 2026-12-25). Last build:
  `build/riot-stars_en.bin`, SHA-1 `660c2318bc37c467a2fb6812a0006a0db7cd1afe` (hooks in, no English yet; smoke ok).
- **Done:**
  - Phases 1-4: recon in `docs/re/`; `tools/debug/warp.lua` + `scenes.tsv` (98 scenes); identity build; `script/` JSON
    (29,225 entries, 16,189 to translate). No earlier patch found.
  - Phase 5: English draws in all 5 EXEs (two letters a cell, no layout change; proportional 8x8 names), the entered
    name included. `tools/build.py` now inserts every `en` in `script/`. Design: `docs/re/text.md` §English text.
    Boxes measured: `docs/boxes.tsv` (41); gate: `tools/boxcheck.py`; all printable ASCII checked with `tools/torture.py`.
- **Next (phase 6):** copy `batches.py` from the skill, set up `glossary.md`, briefs and batches; use the box limits in
  `docs/boxes.tsv` as each group's width; redraw the graphics in `docs/re/graphics.md` beside the text.
- **For the translators' brief:**
  - Dialogue is 24 letters by 4 lines a page. Battle dialogue wraps mid-word and town dialogue cuts the line off, so break
    every line yourself.
  - 6,180 town strings repeat slot 40's class and item descriptions: translate once, copy by `jp`.
  - Record sizes: chapter number 8 letters, chapter title 12 (tight), names 18. Small-font names also have a pixel limit
    (unit names 56 px); `boxcheck.py` checks it.
  - Memory card titles stay full-width Latin, and the chapter digits land on fixed cells.
  - SCRIPT.BIN slot 41 has only about 350 bytes free: its text can grow by about nothing. `insert.py` stops on overflow.
- **Later:** translated graphics and movies' text (phase 6); save editor + stress saves (phase 8, no `--sav-cases` yet);
  `unit_names[455]` differs between EXEs (`レイス` / `ゴースト`).
- **Open bugs:** none in a build. QA limit: movies can't play headless (`docs/re/engine.md`).
- **Not checked:** save titles in English (the marker leaves `序章クリア` etc. Japanese: full-width only); the class-change list (labels "OK"/"NO" in `script/small/main1.json`) and the damaged-save message on
  screen; keyboard input in the PCSX-Redux GUI (needs a person); XA movie audio for speech.
- **Waiting on the user:** nothing blocking.
