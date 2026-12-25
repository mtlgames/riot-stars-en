# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon (setup finished 2026-12-25). Last build: none yet.
- **Done:** repo wired (hooks, guard, tools, emulator); disc unpacks; boots to title, name entry and the first story scene
  with `tools/lua/skipmovie.lua`; text encoding found. Notes: `docs/re/engine.md`, `docs/re/text.md`.
- **Next (phase 1):** search for earlier patches (one web search found none); pointer format and record structure of
  `SCRIPT.BIN` and `HEXMAP.BIN`; control words and argument counts; EXE string tables in all 5 EXEs (scan byte-swapped);
  font source and draw routine; the 0x11C-byte file records; graphics-text survey into `docs/re/graphics.md`; look at the
  STR movies for voice or text; free space.
- **Open bugs:** none in a build. QA limit: movies can't play headless (`docs/re/engine.md`).
- **Not checked:** keyboard input in the PCSX-Redux GUI (needs a person at the machine; scripted input works).
- **Waiting on the user:** nothing.
