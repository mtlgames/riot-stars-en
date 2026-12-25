# Translator brief - Riot Stars (PS1, 1997)

You translate part of the Japanese script of Riot Stars into English for a fan patch. It is a tactical RPG: a young
soldier, named by the player, is put in charge of the kingdom's misfit Ninth Army. Warm, brisk, often funny.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next.
Do all translation yourself; do not dispatch subagents. No git. Don't edit anything under `tools/`, `script/` or `docs/`.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file comes back cut. The same goes for
command output over ~4 KB.

## Read first
1. `docs/style-reference.md` - character voices and approved example pairs. Match this voice.
2. `build/terms_<batch>.txt` - binding glossary rows for this batch (full table in `glossary.md` if you need more).
3. `docs/synopsis.md` - plot, who is who and the late reveals. Don't give a reveal away early.
(Batches of names only: the glossary is enough.)

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese`. Lines are in script order: use neighbours for context. The speaker comes
from the portrait on screen; in town scenes it can be a leftover from the line before, so trust the content over it.
`{nl}` = line break, `{page}` = wait for a button.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII only: straight quotes, `...`, `--`.
- **town_dialogue, battle_dialogue, narration, help, skill_help, victory_cond: write plain prose, no `{nl}`.** The tool wraps
  it and adds the button waits. Don't copy the Japanese line breaks. Write `{page}` only where a real pause belongs (a
  beat before a punchline, a change of topic); the box holds 4 lines of 24 letters, about 80-90 characters, and a longer
  speech gets its waits automatically. Write `{nl}` only for a list or a heading on its own line, or when one entry
  holds the lines of two speakers.
- `help` is 2 lines of 32 letters, `skill_help` 3 lines of 32, `victory_cond` up to 8 lines of 32 (one condition per
  line: put `{nl}` between them). The other boxes are one line, limit in letters or in pixels (narrow font, about 5 px a
  letter). `help` texts that repeat an item or class name use the glossary name.
- Length: room on the disc is tight. Aim for English no longer than twice the number of Japanese characters. Be concise
  the way good subtitles are, without dropping information.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
Dry-run one line with `python -X utf8 tools/batches.py fit --id <id> "text"`.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes).
- Keep the speaker audible. JP register markers carry voice and must turn into English devices, not vanish: old men's
  じゃ/のう/わし, rough men's ぜ/ねぇ, feminine かしら/わよ/のね, stiff military であります, the ノロ and ブヒ of the monster folk. Use the
  devices in `docs/style-reference.md`. A line any speaker could have said is a mistake.
- Use names and terms exactly as in the glossary. Never abbreviate to fit; if a line can't fit without losing meaning,
  keep the meaning and report it as `LONG: id`.
- Honorifics on names are kept and hyphenated (-san, -sama); titles of nobility follow the glossary. Western name order.
  Punctuation: 「」 -> "...", 『』 -> '...', ・・・ -> `...`, ！？ -> `!?`. A lone ・・・・ stays `...`.
- Placeholders: `{player:0000}` / `{player_s:0000}` = the hero's name; `{player_s:0001}`, `0002`, `0006` = a number;
  `0003` = weapon or item; `0004` = class; `0005` = unit. Copy every one exactly. After the hero's name anything
  may follow (`,` `!` `'s` `-san`). The others are drawn in steps of two letters, so an odd-length one leaves a blank
  after it: let a space or the end of the line follow, and no a/an, 's or suffix next to one. The hero is male.
- Text that is only Latin letters, symbols or assembly code (a machine talking) is copied as normal ASCII.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
