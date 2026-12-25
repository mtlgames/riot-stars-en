# Visual-QA reviewer brief - Riot Stars

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok` (the controller adds the game's own below):
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet.
- how the sheets were made: every text was played by itself on one of two maps, so the background, the face and the
  speaker do not belong to the text, and the other box may still hold an older text. Judge the letters and the layout;
- dialogue tiles show one box. The game scrolls: a tile may start with the end of the sentence of the tile before it, and
  a sentence may go on in the next tile. That is only an `issue` when words are missing between two tiles;
- the player's name is typed in by the user; here it is the longest one, "Wilhelm" (7 letters). Text is drawn two letters a
  cell, so an odd name has one blank in front of it, also at the start of a line: ok. "A" in menus is a player's name too;
- item, class, person and number names inserted in a line may look out of place ("The -Healing it is"): the test chose no item;
- prices and levels in wide digits beside narrow letters; full-width `INTRO` / `6-1 END` in the save list: the original's;
- test placeholders the game never shows: `Class 41`, `Dummy`, `Mystery (199)`, `No Data`, `8th Army` in an item list;
- a one-word last line that is a sentence of its own ("Brother!?"), that holds the player's name, or that stands under a row
  with no word to spare; the fixed rows `learned.` and `Jewels.` (the game writes the number). Otherwise the wrapper moves
  a word down, so any other one is an `issue`;
- a page that ends mid-sentence when the sentence is longer than the box (4 rows; `dialogue` scrolls or clears, both ok);
- battle dialogue with a portrait but no text, text with no box behind it, or (battle30 e14) a box half off the screen: played
  the same way, the Japanese game shows the same. Two speakers may share one box, one after the other;
- Yes/No: the cursor stands in the blank right before the word and may touch it; the hand cursor on the first letter of the
  System menu: the original's places;
- `cards_names`: every kind of name (people, classes, items) in the shop's list, so the icons and prices do not fit them;
  `cards_horses`: one name in all six rows; `cards_memcard`: a red cursor with no Yes/No under a message that has none;
- battle menu names (`cards_battle_menu`) are centred to the nearest half cell (4 px);
- `cards_graphics` popups: both attack popups are forced over a menu here, so units and window parts cross them;
- `cards_movies`: single frames of a wipe, where the picture itself slides or turns, keep the old letters (docs/re/graphics.md);
- battle36: Eurus's machine code (`>OPERATION`, `CONFIRMED`, rows of signs) is broken text on purpose;
- small fixed labels in capitals (UNIT SET, MERIT, STR, `Combat Ability`, `SuperStar Ability`, `Jwls`) are the original's art.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
