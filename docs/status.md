# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build (phase 4 extract passed 2026-12-25). Last build: `build/riot-stars_en.bin`
  (151713408 bytes, SHA-1 `aee23551db3d1f2c3f5a2e2cb6d21130ceb3ca67`, byte-identical to original, smoke ok).
- **Done:** repo wired; recon in `docs/re/`; debug tool `tools/debug/warp.lua` + `scenes.tsv` (98 scenes: 44 battles,
  44 town scripts, menus, casino, keiba; `docs/re/engine.md` §Stage number). No earlier patch (two web searches).
  Phase 3 identity build: `tools/build.py` (calls `tools/check_rom.py`, unpacks with relative paths via `dumpsxiso`,
  repacks via `mkpsxiso`) and `tests/test_identity.py` (byte-identical check + modified-tree marker test); smoke passes.
  Phase 4 extract: `tools/tbl.py` (copied from skill), `tools/make_tbl.py` -> `tbl/jp_be.tbl` & `tbl/jp_le.tbl`,
  `tools/extract.py` -> `script/` JSON (768,710 B, 29,225 entries, 16,180 translatable across HEXMAP.BIN, SCRIPT.BIN,
  and all 5 EXEs; verified `SCRIPT.BIN` parser in MAIN1, `HEXMAP.BIN` parser in KOUSEI, and `ZDATA.BIN` unreferenced).
  `tests/test_extract.py` passes (8/8: roundtrip, exact byte coverage, separator counts, zero bad escapes, uncovered JP
  scan, non-text exclusion, preserve existing `en`).
- **Next (phase 5):** engine spike (1-byte-per-char / VWF / font decision for `MAIN1`, `KOUSEI`, `SLPS`, `CASINO`,
  `KEIBA` — recall `docs/re/text.md` §Free space), marker build with `[id] marker text`, measure every text group in-game
  with `docs/boxes.tsv` and `boxes.py` exiting 0.
- **Later:** add warps for shops, 編成 screens, battle result / game over before phase 8; save editor + stress saves
  (phase 8, none built: no `--sav-cases` yet); check `KOUSEI` adjacent pointer tables before moving EXE strings;
  check `unit_names[455]` diff (`レイス` vs `ゴースト` in KOUSEI) when building shared-string re-inserter.
- **Open bugs:** none in a build. QA limit: movies can't play headless (`docs/re/engine.md`).
- **Not checked:** keyboard input in the PCSX-Redux GUI (needs a person; scripted input works); XA movie audio for
  speech.
- **Waiting on the user:** nothing blocking.
