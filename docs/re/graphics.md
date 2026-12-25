# Graphics text survey

Source: static sweep of every TIM on the disc (`python -X utf8 tools/timsheet.py work/gfx/tim FILE...`, from
`work/tree`) read by two agents, plus frames of every STR movie. Offsets are file offsets of the TIM.
`tools/timcrop.py OUT.png ZOOM FILE:OFF` enlarges one. Data outside TIMs, drawn as grey sheets: `KEIBA.BIN` 0-29800 holds
raw pixels (horses and the ticker below); `BATANM`, `EFFECT`, `INICHR`, `LAST_B` and `SLOT` hold tables, `NA` a cut piece of the shield picture.
Not looked at: `FACE.PXL` (portraits), the map parts of `BATBG`/`HEXMAP`, the short cell tables in front of `INTER`, `MAP*`
and `TRUMP`; the phase-8 tour covers those.

The build redraws every row marked done: `insert.patch_tree` calls `gfx.patch` and `movies.patch`. Before/after sheets:
`python -X utf8 tools/gfx.py` -> `work/gfx/after/`.

| Where | Japanese | Action |
|---|---|---|
| `IM.BIN` 0, 13000, 26000, 39000, 4c000 | chapter cards 1-5 | done, `tools/gfx_cards.py` (card 1 seen in game) |
| `INTER.BIN` 27000 = `INICHR.BIN` 11000 = `ZDATA.BIN` 9a4000 | 特殊能力 header; あいうえおかき and アチ (test strings, kept) | header done: Skills |
| `INTER.BIN` 2f800 = `INICHR.BIN` 8800 = `ZDATA.BIN` 99b800 | menu buttons 移動 編成 システム 総数 ユニット キャラクター | done: Move, Army, System, Units, Members |
| `INTER.BIN` 16000 = `INICHR.BIN` 0 = `ZDATA.BIN` 993000 | font sheet (kana/ASCII) with 倍 着 (tiles DE, DF) and 枚 払 戻 (map values 27E, 27C, 27D); only the race result shows them | done: x, -, blank, ND, ST; `insert.TEXT_CODE["keiba"]` points the screen at them: 1ST, 2ND, [1]-[5], Paid. Font: see text.md |
| `INICHR.BIN` 66000, `EFFECT.BIN` 11000, `ZDATA.BIN` 94c000, 9f9000 | 包囲攻撃, バックアタック popups | done: Surround, Back Attack |
| `KEIBA.BIN` 29800 | STARTで レースかいし; fans' banners with horse names (red: メイジ マックイーン, white: がんばれ スノーパラダイス); booth signs たこやき / おでん | done: START to race, McQUEEN, GO! SNOW PARADISE, TAKO, ODEN |
| `KEIBA.BIN` 148a8 (raw 8bpp, 256 wide, no header) | STARTで レースかいし, the ticker the race screen really shows | done: START to race |
| `TRUMP.BIN` 15800 | ダブルアップしますか？ | done: Double or nothing? |
| `MUSIC/END01-10.STR` | ending credits: staff names in kanji, baked into the video | done, `tools/movies.py` (D3: English) |
| `MUSIC/OPENING.STR` ~42-50 s | gameplay demo footage with Japanese unit panels (ハムちゅーた, ていこくへい, ローテリッター ...) | done, `tools/movies.py` (D5) |
| `BATOBJ.BIN` 143000-198000, 385000-3c9000; `ZDATA.BIN` 5c7800-60b800 | ナシ filler, hand-written パレットです dev notes | keep: never shown |
| `LAST_B.BIN` 8b000 | abstract panel decoration | not text |

`ZDATA.BIN` copies stay Japanese: no EXE opens that file.

Already English: title logo (`NA.BIN`), PUSH START, battle results, casino and slot art, `OPENING.STR` logo.

Font-drawn on screen (not graphics): title menu, name entry, dialogue (see `text.md`).

## Movies
- About 8 single frames (1/15 s each) of wipes, where the picture itself turns or zooms, keep the original letters.
- Staff names: the kanji agree with https://raido.moe/staff/ps1/ps1_riot_stars.html. The readings are the usual ones and
  not confirmed; the least certain: 小達 (Odachi), 剛司 (Tsuyoshi), 高阪 (Kosaka), 暢亮 (Nobuaki).
- Movies can't play in the headless emulator (`engine.md`), so they were checked as decoded frames, not in game.
