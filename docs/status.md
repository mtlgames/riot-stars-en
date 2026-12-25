# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (phase 1 recon passed 2026-12-25). Last build: none yet.
- **Done:** repo wired; disc unpacks; boots to title, name entry and first battle scene with `tools/lua/skipmovie.lua`.
  Recon in `docs/re/` (containers, pointers, free space, BIOS font, graphics list). No earlier patch (two web searches).
- **Next (phase 2):** warp to any HEXMAP slot (battle) and SCRIPT slot (town), casino/keiba, endings and credits.
  Start from `work/states/scene1.sstate` (KOUSEI, slot 0) and `name.sstate`; find where the slot number / chapter is
  held and how MAIN1 is re-entered. `tools/ramfind.py`, `ramat.py`, `ramtext.py` locate data in RAM dumps.
- **Later:** trace MAIN1's SCRIPT.BIN loader (pointer guess); English byte budget (`docs/re/text.md` §Free space).
- **Open bugs:** none in a build. QA limit: movies can't play headless (`docs/re/engine.md`).
- **Not checked:** keyboard input in the PCSX-Redux GUI (needs a person at the machine; scripted input works); XA
  movie audio for speech.
- **Waiting on the user:** nothing blocking.
