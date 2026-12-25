# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [engine.md](engine.md) | disc layout, EXEs, movie skip for QA, boot flow | partly verified |
| [text.md](text.md) | encoding, containers, pointers, free space, control words, font | HEXMAP verified; SCRIPT and EXE tables partly |
| [graphics.md](graphics.md) | text drawn as graphics | static TIM and movie sweep done |
