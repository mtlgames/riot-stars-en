# Engine and disc notes

## Disc
- **verified** (dumpsxiso listing): 5 PS-X EXEs, all loaded at 0x80010000 after an 0x800 header: `SLPS_008.29` (boot,
  title, name entry), `MAIN1.EXE`, `CASINO.EXE`, `KEIBA.EXE`, `KOUSEI.EXE`. The EXEs reference each other by
  `cdrom:\NAME.EXE`.
- **verified** (RAM dump at the first scene, `work/states/scene1.sstate` made with `tools/routes/scene1.txt`): `KOUSEI`
  = battle, including the story scenes on the battle map; a HEXMAP slot loads at 0x8012FF40.
- **guess** (from the file names each EXE holds): `MAIN1` = field/town, `CASINO`/`KEIBA` = mini-games.
- **verified**: each EXE holds data file paths spaced 0x11C bytes apart (SLPS file offset 0x4F4F0 on). What the rest of
  each record holds (a stored LBA or size?) is unknown: check before any file moves or grows.

## Movies hang the headless emulator
- **verified** (PC samples + disassembly): after the Hector logo the game loops on what looks like `StGetNext`
  (SLPS 0x8004590C, called from 0x800209AC) and no frame ever arrives. Same under `--debugger`, with or without input.
  Why the stream never delivers is not known; real hardware and the GUI are untested.
- **verified** (title reached): `tools/lua/skipmovie.lua` stubs the per-frame wrapper in RAM so it sets the game's own
  "movie ended" flag: SLPS 0x80020908, flag `$gp+0x108`.
- **guess**: MAIN1 has the same wrapper at 0x8003DD4C, flag `$gp+0x12C` (same first four words, same code shape); the
  stub there has not fired yet. No match for the pattern in CASINO, KEIBA or KOUSEI.
- Movies: `MUSIC/*.STR`. OPENING, 3SHO_END, 4SHO_TOP, 4TO5, 5TO4 are 2336-byte XA sectors (`str2352.py`); END01-10
  are 2048-byte video only (`tools/str2048.py`). Japanese on screen: see `graphics.md`. Whether the XA audio has
  speech was not listened to.

## Boot flow (verified, screenshots)
Hector logo -> opening movie -> title (English logo) -> Start -> menu (4 items; 3rd = 最初から始める, new game) -> name entry
(kana pages; Start, then circle on はい) -> chapter card with crossed swords -> first story scene.
Savestates made at the name entry load and play on correctly.
