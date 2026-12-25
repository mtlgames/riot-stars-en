# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract (phase 3 identity build passed 2026-12-25). Last build: `build/riot-stars_en.bin`
  (151713408 bytes, SHA-1 `aee23551db3d1f2c3f5a2e2cb6d21130ceb3ca67`, byte-identical to original, smoke ok).
- **Done:** repo wired; recon in `docs/re/`; debug tool `tools/debug/warp.lua` + `scenes.tsv` (98 scenes: 44 battles,
  44 town scripts, menus, casino, keiba; `docs/re/engine.md` §Stage number). No earlier patch (two web searches).
  Phase 3 identity build: `tools/build.py` (calls `tools/check_rom.py`, unpacks with relative paths via `dumpsxiso`,
  repacks via `mkpsxiso`) and `tests/test_identity.py` (byte-identical check + modified-tree marker test); smoke passes.
- **Next (phase 4):** extract text containers (`SCRIPT.BIN`, `HEXMAP.BIN`, EXEs, any remaining text files) to `script/`
  JSON using `tbl/` codecs, with roundtrip (`encode(decode()) == bytes`) and coverage tests.
- **Later:** add warps for shops, 編成 screens, battle result / game over before phase 8; save editor + stress saves
  (phase 8, none built: no `--sav-cases` yet); trace MAIN1's use of SCRIPT records (pointer guess); English byte budget
  (`docs/re/text.md` §Free space).
- **Open bugs:** none in a build. QA limit: movies can't play headless (`docs/re/engine.md`).
- **Not checked:** keyboard input in the PCSX-Redux GUI (needs a person; scripted input works); XA movie audio for
  speech.
- **Waiting on the user:** nothing blocking.
