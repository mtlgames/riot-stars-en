# Text

- **verified** (decoded readable Japanese): text is Shift-JIS held as 16-bit words, uncompressed.
  - `IMDATA/SCRIPT.BIN`: big-endian words. Kana-bearing runs: ~17,400, ~193,000 characters (rough scan; includes
    copies: the same unit descriptions show up at several offsets).
  - EXE string tables (names, e.g. スカーレット at SLPS file offset 0x467C0): **little-endian** words, `FFFE` after each
    string, padded with 0x8140. A plain Shift-JIS scan shows these as garbage kana: swap bytes first.
- `TACTICS/HEXMAP.BIN` has ~4,800 runs (~41,000 characters) in the same scan: **guess**, battle dialogue; the samples
  were not read.
- Small counts in the other files (FACE, MAP2, MATI, MISE, BATBG, ZDATA...) are probably pixel noise: **guess**, not checked.

## Words seen in SCRIPT.BIN
| Word | Meaning | State |
|---|---|---|
| `FFFE` | line break | verified (falls at line ends in dialogue and descriptions) |
| `FFFF` | end of string in description lists | verified there; also fills unused table entries |
| `FC30`, `FC50`, `FC51`, `FCC0` | box/wait/choice controls, no argument seen | guess |
| `FCB0 a b` | speaker/portrait? two argument words | guess |
| `FB00 a b`, `FB01` | `FB01` sits where the player's or a party member's name would go | guess |
| `FFC2`, `FFD1`-`FFD4`, `FFFC`, `FFFD` | script commands between dialogue | guess |

Offset 0 of `SCRIPT.BIN` is a table of 9-word records starting `FFFC`. Pointer format: not found yet.

## Rendering (from screenshots)
Dialogue box: about 10 full-width characters by 4 lines, beside a portrait. Font source and draw routine: not found yet.
