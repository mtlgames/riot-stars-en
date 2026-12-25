# Graphics text survey

Source: static sweep of every TIM on the disc (`python -X utf8 tools/timsheet.py work/gfx/tim FILE...`, from
`work/tree`) read by two agents, plus frames of every STR movie. Offsets are file offsets of the TIM.
`tools/timcrop.py OUT.png ZOOM FILE:OFF` enlarges one. Not yet checked: textures that are not TIMs (`BATANM.BIN`,
`FACE.PXL`, anything compressed) and screens seen only in play; the phase-5 marker tour covers those.

| Where | Japanese | Action |
|---|---|---|
| `IM.BIN` 0, 13000, 26000, 39000, 4c000 | chapter cards 1-5 | redraw |
| `INTER.BIN` 27000 = `INICHR.BIN` 11000 = `ZDATA.BIN` 9a4000 | 特殊能力 header; あいうえおかき and アチ (probably test strings) | redraw header |
| `INTER.BIN` 2f800 = `INICHR.BIN` 8800 = `ZDATA.BIN` 99b800 | menu buttons 移動 編成 システム 総数 ユニット キャラクター | redraw |
| `INTER.BIN` 16000 = `INICHR.BIN` 0 = `ZDATA.BIN` 993000 | font sheet (kana/ASCII) with 枚 払戻 | redraw 枚/払戻; font: see text.md |
| `INICHR.BIN` 66000, `EFFECT.BIN` 11000, `ZDATA.BIN` 94c000, 9f9000 | 包囲攻撃, バックアタック popups | redraw all copies |
| `KEIBA.BIN` 29800 | STARTで レースかいし; banners (red: ...カップ, white: がんばれ ...); booth signs たこやき / おでん | redraw |
| `TRUMP.BIN` 15800 | ダブルアップしますか？ | redraw |
| `MUSIC/END01-10.STR` | ending credits: staff names in kanji, baked into the video | re-encode frames (D3: English) |
| `MUSIC/OPENING.STR` ~42-50 s | gameplay demo footage with Japanese unit panels (ハムちゅーた, ていこくへい, ローテリッター ...) | re-encode frames (D5) |
| `BATOBJ.BIN` 143000-198000, 385000-3c9000; `ZDATA.BIN` 5c7800-60b800 | ナシ filler, hand-written パレットです dev notes | keep: never shown |
| `LAST_B.BIN` 8b000 | abstract panel decoration | not text |

Already English: title logo (`NA.BIN`), PUSH START, battle results, casino and slot art, `OPENING.STR` logo.

Font-drawn on screen (not graphics): title menu, name entry, dialogue (see `text.md`).
