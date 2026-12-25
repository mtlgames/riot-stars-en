# Skill gotchas

- `platform-ps1.md`: PCSX-Redux qa-3 headless never delivers STR frames for Riot Stars (`StGetNext` spins, black screen, interpreter too). Stubbing the per-frame wrapper from `L.on_frame` to set the game's movie-ended flag skips it with no debugger (`tools/lua/skipmovie.lua`).
- `platform-ps1.md`: Shift-JIS can be stored as 16-bit words in both byte orders on one disc (big-endian script file, little-endian EXE tables): scan both ways.
- `emulator-qa.md`: `emu.py --selfcheck` at the default 900 frames fails on a game with a long logo; it accepts `--frames` and `--script`.
- `SKILL.md` (stdlib names): `tools/dis.py` broke `import capstone` (via `inspect`).
- `emulator-qa.md`: `scene_states.py` passes no `--debugger`, so a PS1 warp.lua can't use `L.on_exec`; patch code words in RAM from `L.on_frame` instead (`tools/debug/warp.lua`).
- `emulator-qa.md`: a `--var` named like a `local` in `pcsx_lib.lua` (e.g. `KEYS`) overwrites that local, not a global.
- `platform-ps1.md`: video-only STRs come out of dumpsxiso as 2048-byte sectors, which `str2352.py` refuses; wrap them with an XA video subheader (`tools/str2048.py`) for ffmpeg.
- `platform-ps1.md`: armips `-strequ`/`-equ` names are case-insensitive and also replace labels: `-strequ FONT` broke a label `font:`. A macro defined inside `.if` is not registered.
- `platform-ps1.md`: two ASCII letters per 16-bit cell (two 8x15 halves in the 16x15 kanji cell, hook on `Krom2RawAdd`) doubles a fixed-cell game's line length without touching layout, cursor or wrap code.
- `platform-ps1.md`: linked but uncalled library functions are the easiest code caves; the same ones turn up in every EXE of a multi-EXE disc.
- `platform-ps1.md`: warping straight into a sub-EXE skips VRAM the previous EXE loaded (blank 8x8 text): compare with the original before calling it a bug, and launch it from the EXE that normally does.
- `emulator-qa.md`: to reach every text box quickly, write the game's screen-state byte in a savestate (`tools/debug/poke.lua`), or patch one instruction to force a branch; 35 boxes took seconds each this way, with no playing.
- `emulator-qa.md`: a poked state can hang the game and hold an emulator slot: always pass `--timeout`.
- `pipeline.md` §Width gate: `boxes.py` has no wrap type for a box that cuts a long line off; `self` is the closest.
- `pipeline.md` §Width gate: `boxes.py` only checks that the shot file exists; 4 of 35 scripted shots were black or showed another box while it said 0 problems. View them all.
