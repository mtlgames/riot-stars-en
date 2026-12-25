# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/spleen-8x16.bdf` | https://github.com/fcambus/spleen, 2.3.0 | BSD-2-Clause (`fonts/spleen-LICENSE.txt`) | yes, with the notice | dialogue, menus | top row dropped (8x15) |
| `fonts/spleen-5x8.bdf` | same | same | yes, with the notice | names in status panels and lists | drawn proportionally, with the game's shadow |
| `fonts/Cinzel.ttf` | https://github.com/NDISCOVER/Cinzel (Google Fonts copy) | OFL 1.1 (`fonts/Cinzel-OFL.txt`) | yes, with the notice | chapter cards (`tools/gfx_cards.py`) | none, only drawn |
| `fonts/LiberationSerif-Regular.ttf` | https://github.com/liberationfonts/liberation-fonts | OFL 1.1 (`fonts/Liberation-OFL.txt`) | yes, with the notice | staff names in the ending movies (`tools/movies.py`) | none, only drawn |

The release README has to carry the BSD notice and name the two OFL fonts.
