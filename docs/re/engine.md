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
- **verified** (EXE string scan): `ZDATA.BIN` (28.6 MB) is not referenced by any EXE; it holds older leftover builds of
  `KOUSEI.EXE` and `HEXMAP.BIN` data (padding/dummy file).

## Stage number, shared block and debug warps
- **verified** (disasm + warps): EXEs pass state through VRAM. A 0x3E00-byte block is uploaded to rect (896,256,64,124)
  before `LoadExec` and read back by the next EXE: SLPS 0x80021D38 (buffer 0x800F16C4), MAIN1 0x8003FB28
  (0x800E9790), KOUSEI 0x80053360 (0x801DC874). Block +0x4C = stage number 0-43 = HEXMAP slot. Stage names:
  MAIN1 0x80071AA4, 44 entries of 17 halfwords.
- **verified**: SLPS 0x8002C1C8 picks the EXE after new game (`s0`=0 KOUSEI, else MAIN1); path strings 0x80010xxx.
- **verified**: MAIN1 0x80037B00(n) loads `SCRIPT.BIN` slot n (0xA000) to 0x800D8068, cached in 0x8009A380.
  MAIN1 0x80037F04(n) loads `MISE.BIN` slot n (0x5800, shop/place art) to 0x8016CCE0. `$gp` = 0x8009A0E0.
- The new game's first town scene is SCRIPT slot 41 whatever the stage number.
- `tools/debug/warp.lua` patches these in RAM (scene names in its header; `VIEW=` shows any text range in the game's
  dialogue box). `tools/debug/gen_scenes.py` rewrites `scenes.tsv`; rerun it after changing a warp.
- **Not reached**: shops (town buildings are data-driven, table at 0x80195970; the first castle auto-plays), the 編成
  (organize) screens, battle results/game over, endings. Endings and credits are the END01-10 movies (video only), so
  QA reads their frames with ffmpeg, not the emulator.

## Movies hang the headless emulator
- **verified** (PC samples + disassembly): after the Hector logo the game loops on what looks like `StGetNext`
  (SLPS 0x8004590C, called from 0x800209AC) and no frame ever arrives. Same under `--debugger`, with or without input.
  Why the stream never delivers is not known; real hardware and the GUI are untested.
- **verified** (title reached): `tools/lua/skipmovie.lua` stubs the per-frame wrapper in RAM so it sets the game's own
  "movie ended" flag: SLPS 0x80020908, flag `$gp+0x108`.
- **guess**: MAIN1 has the same wrapper at 0x8003DD4C, flag `$gp+0x12C` (same first four words, same code shape); the
  stub there has not fired yet. No match for the pattern in CASINO, KEIBA or KOUSEI.
- Movie format (**verified**, `tools/mdec.py` gives sampled frames back byte for byte): MDEC bitstream version 3, 2016
  payload bytes a sector, padded with 0xFF. The sector header repeats the frame's code count, magic, quantiser and version
  at offset 20 and its size at 12. A changed frame must fit its old sectors; mkpsxiso computes the EDC/ECC again.
- Movies: `MUSIC/*.STR`. OPENING, 3SHO_END, 4SHO_TOP, 4TO5, 5TO4 are 2336-byte XA sectors (`str2352.py`); END01-10
  are 2048-byte video only (`tools/str2048.py`). Japanese on screen: see `graphics.md`. The XA audio of
  all five is music and sea sounds, no speech (checked by the phase 6 review).

## Opening any screen (verified; `tools/debug/poke.lua`, `tools/boxshots.py`)
From a savestate, write the game's own state variables; `boxshots.py` holds a working recipe for every text box.
- KOUSEI: screen = byte 80116130 (0 deployment, 1 map, 2 item list full, 3 leave the map, 0x28 status, 0x2A formation,
  0x33 quote; switch in 8001631C). Battle menu item N: 801C0D1C=N, 80115934=0, 801157F8=1, 80115DDC=0, state 1.
  Windows are set up by 80030390(kind): columns 80115FF0, rows 80115F44, text pointer 80115D34.
- MAIN1: main loop 80043974, mode at `$gp+0x348` (8009A428): 0 menu/map, 5 stage name, 6 town. 800367D4(6) starts CASINO,
  (7) starts KEIBA with the font sheet loaded; the `casino`/`keiba` warps skip that, so 8x8 text is blank there.

## Forcing events and texts (verified; `tools/tour.py`, `tools/cards.py`)
A savestate is in only after frame 1: poke at frame 3, and drop recompiled code (`PCSX.invalidateCache()`) after a code poke.
- KOUSEI events: state 80116130 = 1, event number u16 801F74C4, pointer table 801DC784, read pointer 80115D34 (state 10
  while a text shows). 8006314C -> 1 ("nobody moves") and 8006575C -> -1 ("whose turn") stop waits for units that
  are not on this map. Play an event's text commands only: effects of another map cover the text or never end. Never press a
  button in state 1, it picks up a unit and draws its range over later texts.
- MAIN1 events: read pointer 8009A2F0, u16 8009A284 = 2 starts it; 8002E508 -> li v0,1 keeps the loop reading.
  `FFCB n` shows chapter card n (IM.BIN).
- KOUSEI tables of text pointers: terrain 800F2978 (256), victory 800F3998 (45), skill help 800FB400 (37), SS prompts
  800FB67C (11), battle menu 800F5CB0 (16). Flags 801157D4 / 80115980 = Surround / Back Attack popup, drawn in state 0x1E.
- MAIN1 slot-40 texts lie at 800D8068; 800133CC(n) finds text n. 8002172C writes a price into the text itself, at a fixed
  cell (10, 16, 14, 13; 8001F778: 16), so the English keeps blanks there. 800277F4 / 8002B224 write skill and level into
  `script_40_0144` ("learned").
- MAIN1 records: character 0x78 bytes at 800E9F0C (+0 class, +2 level, +6 stats, +0x14/+0x30 HP, +0x16 weapon, +0x18
  armour, +0x1C five skills, +0x26 their levels, +0x32 wound, +0x5A growth); money 800E97D8; items 200 x u16 800EC07E
  (KOUSEI 8015F07E); hero name 800E979A; save header 800E97B0.
- CASINO blackjack: step 80068D6C (7 = result), bet 80068D78, win 80068C84; a win of 1-10000 asks "Double or nothing?".

## Boot flow (verified, screenshots)
Hector logo -> opening movie -> title (English logo) -> Start -> menu (4 items; 3rd = 最初から始める, new game) -> name entry
(kana pages; Start, then circle on はい) -> chapter card with crossed swords -> first story scene.
Savestates made at the name entry load and play on correctly.
