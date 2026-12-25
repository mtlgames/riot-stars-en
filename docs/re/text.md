# Text

## Encoding
- **verified** (decoded readable Japanese): Shift-JIS held as 16-bit words, uncompressed.
  - `IMDATA/SCRIPT.BIN`, `TACTICS/HEXMAP.BIN`: big-endian words on disc. KOUSEI byte-swaps HEXMAP on load
    (**verified**: RAM dump at the first battle holds the words little-endian).
  - EXE string tables: little-endian words, `FFFE` after each string, padded with 0x8140.

## Containers and text ranges
| File | Layout | Text | State |
|---|---|---|---|
| `TACTICS/HEXMAP.BIN` (battle script) | 46 slots of 0x2A800; 44 hold text | one stream per slot from about +0x25000, ends `ff00` then zeros; ~128 KB total | verified (slot 0 in RAM) |
| `IMDATA/SCRIPT.BIN` (town/intermission) | 44 slots of 0xA000; slot 0x19A000 spans two | 50 records of 18 bytes (start `FFFC`), then strings from about +0x384, ends `ff00`; ~515 KB total incl. copies. Slot 0x190000 is a description list with no records | layout read from the file; loader not traced |
| EXE tables (all 5 EXEs) | little-endian | see below | read from the files |

`python -X utf8 tools/textmap.py FILE [--le] --list` lists strings; `tools/sjdump.py FILE START END` dumps a range.

EXE table offsets (file offsets): title/save menus `SLPS` 0x9B0-0xC28 and 0x51B2C; chapter, stage, place names
`SLPS` 0x4580C-0x46170; unit names (499), classes, weapons, skills from `SLPS` 0x46170, `MAIN1` 0x5ECFC, `KOUSEI`
0xEE770, `CASINO` 0x432F4, `KEIBA` 0x36000 (copies per EXE); victory conditions `KOUSEI` 0xE357A-0xE4166; battle
menus and prompts `KOUSEI` 0xE62F0-0xE78C4; skill descriptions `KOUSEI` 0xEB164-0xEBE24; memory-card messages in
every EXE (~0x4F110 `CASINO`, 0x41E1C `KEIBA`, 0x71D44 `MAIN1`).

## Pointer format
- **HEXMAP: no stored pointers** (**verified**): KOUSEI builds a table of 32-bit RAM pointers at load (seen at
  0x801DC784: slot 0's script at 0x80154F40, then every position after an `FFFF`, skipping `FFFF` words that are
  command arguments). Strings may grow; keep the order and count of `FFFF`.
- **SCRIPT.BIN: guess**: same idea (the records' last word looks like a string number). Trace MAIN1 in phase 4.
- EXE tables: **guess**: sequential `FFFE`-terminated strings with 0x8140 padding, addressed by index or pointer.
  Check each table's consumer before moving a string.

## Free space (`python -X utf8 tools/freespace.py`)
- HEXMAP: at least 1,078 bytes after the script in every slot (most have 3 KB+). Later data follows (0x27008 on).
- SCRIPT: slot 0x19A000 has 352 bytes; 0x190000 10 KB; every other slot 14 KB+.
- **Consequence**: 2-byte full-width English would overflow. English needs 1 byte per character (two letters per
  16-bit word, high byte 0x20-0x7E can't collide with SJIS or the `FCxx/FFxx` controls): a design for phase 5.

## Control words
| Word | Meaning | State |
|---|---|---|
| `FFFE` | line break | verified |
| `FFFF` | end of event / string | verified (KOUSEI's table) |
| `FF00` | end of a slot's script | guess |
| `FC30` | wait for a button | guess |
| `FCC0` | new page | guess |
| `FC50` / `FC51` | switch speaker box (top/bottom) | guess |
| `FCB0 a b`, `FCB1/2/4-8 a`, `FCA6-8 a`, `FCE0 a`, `FC03 a` | script commands | guess |
| `FC00 a` | player's name (`<FC00><0000>です`) | guess |
| `FB00 a b`, `FB01` | event condition / separator | guess |
| `FFC2`, `FFD1`-`FFDA`, `FFFC`, `FFFD`, `FFF2`-`FFFA` | script commands | guess |

Translation replaces only runs of Shift-JIS characters and `FFFE`/`FCC0`; every other word is copied as is.

## Rendering and font
- **verified** (MAIN1 0x8003A578 -> 0x8004587C = B0:51): glyphs come from the BIOS kanji ROM via `Krom2RawAdd`
  (16x15, 1bpp). Every EXE links its own copy (`KOUSEI` 0x800BD688 etc.). MAIN1's glyph draw is 0x8003A51C.
- A font texture also exists (`INICHR.BIN`+0, `INTER.BIN`+0x16000): kana/ASCII, likely the small in-battle
  panel names (**guess**).
- Dialogue box: about 10 full-width characters by 4 lines, beside a portrait.
