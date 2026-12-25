# Skill gotchas

- `platform-ps1.md`: PCSX-Redux qa-3 headless never delivers STR frames for Riot Stars (`StGetNext` spins, black screen, interpreter too). Stubbing the per-frame wrapper from `L.on_frame` to set the game's movie-ended flag skips it with no debugger (`tools/lua/skipmovie.lua`).
- `platform-ps1.md`: Shift-JIS can be stored as 16-bit words in both byte orders on one disc (big-endian script file, little-endian EXE tables): scan both ways.
- `emulator-qa.md`: `emu.py --selfcheck` at the default 900 frames fails on a game with a long logo; it accepts `--frames` and `--script`.
- `SKILL.md` (stdlib names): `tools/dis.py` broke `import capstone` (via `inspect`).
- `emulator-qa.md`: `scene_states.py` passes no `--debugger`, so a PS1 warp.lua can't use `L.on_exec`; patch code words in RAM from `L.on_frame` instead (`tools/debug/warp.lua`).
- `emulator-qa.md`: a `--var` named like a `local` in `pcsx_lib.lua` (e.g. `KEYS`) overwrites that local, not a global.
- `platform-ps1.md`: video-only STRs come out of dumpsxiso as 2048-byte sectors, which `str2352.py` refuses; wrap them with an XA video subheader (`tools/str2048.py`) for ffmpeg.
