# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build (phase 2 debug tool passed 2026-12-25). Last build: none yet.
- **Done:** repo wired; recon in `docs/re/`; debug tool `tools/debug/warp.lua` + `scenes.tsv` (98 scenes: 44 battles,
  44 town scripts, menus, casino, keiba; `docs/re/engine.md` §Stage number). No earlier patch (two web searches).
- **Next (phase 3):** unpack with dumpsxiso, rebuild with mkpsxiso, byte-identical test; `tools/build.py`
  (runs `tools/check_rom.py` first).
- **Later:** add warps for shops, 編成 screens, battle result / game over before phase 8; save editor + stress saves
  (phase 8, none built: no `--sav-cases` yet); trace MAIN1's use of SCRIPT records (pointer guess); English byte budget
  (`docs/re/text.md` §Free space).
- **Open bugs:** none in a build. QA limit: movies can't play headless (`docs/re/engine.md`).
- **Not checked:** keyboard input in the PCSX-Redux GUI (needs a person; scripted input works); XA movie audio for
  speech.
- **Waiting on the user:** nothing blocking.
