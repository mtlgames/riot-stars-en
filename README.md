# Riot Stars English translation

Unofficial English fan translation of **Riot Stars** (PlayStation, Hect, 1997): the source text and tools that build
the patch.

**Work in progress: there is no patch to download yet.** This repository holds no game data you can play; you need your
own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue / story | Not started |
| Menus, items, skills, system messages | Not started |
| Graphics with text | Not started (the title logo is already English) |
| Name entry | Not started |
| Movies and credits | Not started |

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English (not extracted yet). Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain and QA scripts. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Base dump

Put your dump at `rom/Riot Stars (Japan).bin` with its `.cue`. Any other dump is refused (`rom.sha1`).

| | |
|---|---|
| Serial | SLPS-00829 |
| Size | 151,713,408 bytes |
| SHA-1 | `aee23551db3d1f2c3f5a2e2cb6d21130ceb3ca67` |
| MD5 | `4393f2330002608fa880d7782b2b8557` |
| CRC-32 | `3be523a4` |

`python -X utf8 tools/check.py` (Python 3.12+) runs the tests and the text lint.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Hect's and is included only so the
translation can be checked against it. Riot Stars is (c) Hect; this project is not affiliated with them. Do not share
patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
