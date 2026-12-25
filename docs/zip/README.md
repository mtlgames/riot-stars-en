# Riot Stars English translation v{VERSION}

Unofficial English fan translation of **Riot Stars** (PlayStation, Hect, 1997, SLPS-00829). Patch only: you need your own
dump of the Japanese game. Do not share patched or pre-patched images.

## Apply

The patch is an xdelta3 (VCDIFF) file for the `.bin` track:

    xdelta3 -d -s "Riot Stars (Japan).bin" Riot-Stars_EN_v{VERSION}.xdelta "Riot Stars (English).bin"

A GUI such as Delta Patcher also works. Copy the original `.cue`, and change its `FILE` line to the new `.bin` name.
Start the game from a cold boot: savestates made on the Japanese disc keep Japanese code and graphics.

Base dump: {BASE}

Patched image: {PATCHED}

## What is translated

Story and battle dialogue, menus, items, skills, system messages, the casino and race games, text drawn as graphics,
name entry, the text in movies and the ending credits. The title logo was already English. Voices are not dubbed.

Tested in PCSX-Redux (headless). Not tested on real hardware.

## Known issues

- A hero name with an odd number of letters has a small blank in front of it (the game draws two letters a cell).
- As on the Japanese disc: a line sent to a box the script has just closed shows only the portrait, and one box in
  battle 30 is drawn half off the screen.
- One line prints `<item name>` in plain letters, as the Japanese does.
- Readings of some staff names in the credits are guesses.

## Credits

Translation and tools: minhnhattonthat / mtlgames, with extensive AI assistance (Claude by Anthropic).
Source and bug reports: https://github.com/mtlgames/riot-stars-en

Riot Stars is (c) Hect. This project is not affiliated with them.
