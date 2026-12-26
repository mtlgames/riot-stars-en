# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release done, all phases passed (2026-12-26). v1.0 published on GitHub (D10), copy in `release/`;
  build `build/riot-stars_en.bin`, SHA-1 `c9fa8af65e045c966c54ffbe14ae76d8df856a7b`.
- **Done:**
  - Phases 1-5: recon in `docs/re/`; `tools/debug/warp.lua` + `scenes.tsv` (98 scenes); identity build; `script/` JSON;
    English drawn in all 5 EXEs (`docs/re/text.md` §English text); 41 measured boxes (`docs/boxes.tsv`).
  - Phase 6: all 43 batches (4,854 distinct strings) translated and each read by the review agent. Story pass: 17 chapters
    (17 = battle quotes), each reviewed again after its last edit until the reviewer said `ok`. Findings that were not
    followed: `docs/polish.md`, with reasons. Names and terms: `glossary.md`; voices: `docs/style-reference.md`; plot:
    `docs/synopsis.md`. Graphics rows all redrawn (`docs/re/graphics.md`).
  - Phase 7: polish pass, write-range test on the full English build (`tests/test_insert.py`). A changed chapter needs its
    story review again: `batches.py chapters`, `qa_gate.py init`, `review.py story CHAPTER`, `qa_gate.py verdict`. The 4
    Minor findings of its review are not done (`../.harness/reviews/riot-stars-en-phase7.md`).
  - Phase 8: `tools/tour_all.py` plays every event and shows every other text in its own box (372 sheets in
    `work/qa/sheets`); `tools/qa_check.py` is the check (smoke, text coverage, visual verdicts, centred boxes). Stress cases
    are pokes in `tools/cards.py` (`army`: level 99, 999,999 Jewels, full item list, widest names; events: a 7-letter hero).
    Found and fixed: narration cut at 32 letters in the scenes between battles, bonus text running into its prize, two
    speakers' lines joined in one box, one-word last rows, place names in small letters, a leftover test string ("123456789012") in two texts.
- **Next:** nothing. After publishing, `tools/clean.py --yes` removed `build/`, most of `work/` and the downloaded tools:
  fetch the tools, unpack, build and remake the states (AGENTS.md) before more QA. Playtest reports: `docs/bugs.md`. A text change needs
  `tour_all.py SLOT ..`, `vqa.py` on the changed sheets, `review.py story` + `qa_gate.py verdict` for its chapter, the
  new Minor items in `docs/polish.md` ticked, then `release.py` and the README hashes.
- **Open bugs:** none known.
- **The original's own faults, kept:** a line sent to a box the script has just closed is not shown, only its portrait
  (battle07 event 8, battle00 event 10); battle30 event 14 draws its box half off the screen. Compared by playing both discs.
  town25 `script_25_0059` says `<item name>` in plain letters, as the Japanese does.
- **Not checked:** movies only as decoded frames (they can't play headless, `docs/re/engine.md`); 10 texts never shown on
  screen (`docs/text_unshown.tsv`, with reasons); keyboard input in the PCSX-Redux GUI (needs a person); the race's Paid row
  was forced with a poke, not won.
- **Waiting on the user:** nothing blocking. Notes:
  - The game draws two letters a cell, so a hero name with an odd number of letters has a small blank in front of it.
  - The readings of some staff names are guesses (`docs/re/graphics.md` §Movies).
  - About 8,600 movie sectors are encoded again; the patch carries 8.4 MB of its own, under `patchaudit.py`'s 16 MB.
