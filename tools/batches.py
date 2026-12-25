"""Translation batches (docs/translator-brief.md): split untranslated text, check translator output, merge it back.

    python -X utf8 tools/batches.py split [--size 3500] [--boxes a,b]   work/tl/bNNN.tsv and build/terms_bNNN.txt for
                                                          untranslated JP (only those boxes), in docs/synopsis.md order
    python -X utf8 tools/batches.py check [bNNN ...] [--overflow-out FILE]   a batch's output; with no batch, all
                                                          shipped English; FILE: only the lines over their box, for
                                                          a fit agent to shorten and `fix` to apply
    python -X utf8 tools/batches.py merge bNNN ... [--overwrite]   check, then write the English into script/
    python -X utf8 tools/batches.py fix FILE [--dry] [--since PAIRS]   review fixes, id<TAB>English rows from any
                                                          batches: check, then overwrite (--dry: check only); --since:
                                                          skip and list rows whose English changed after that pairs file
                                                          (default: the work/review/ one FILE is named after, as
                                                          fix_b012.tsv for b012.txt; `--since none` turns it off)
    python -X utf8 tools/batches.py lint                  whole script: check, and every JP line has English or a
                                                          script/keep_jp.txt line "id reason" (the one-command check)
    python -X utf8 tools/batches.py pairs bNNN ... --out FILE   reviewer pairs file, +-2 context lines
    python -X utf8 tools/batches.py chapters [--synopsis docs/synopsis.md] [--out work/qa/story/chapters]
                                                          one story-pass file per chapter, in story order
    python -X utf8 tools/batches.py fit "text" [--box GROUP | --id ID]   width per line against that box's limit;
                                                          --id: that entry's limit and every check, as check runs them
    python -X utf8 tools/batches.py terms                 names and term families in 2+ batches missing from glossary.md

Copied from the skill's assets/batches.py and fitted to this game (ADAPTER section; tests/test_batches.py). Each distinct
string per box is translated once and merged into every copy; dialogue is written as prose and wrapped by layout().
Batch TSV: id, speaker, box, limit, JP. Output: work/tl/bNNN.out.tsv, id<TAB>English, every id once, same order
(or bNNN.out.json, one {"id": "English"} object in the same order).
"""
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxcheck
import font
import insert
import speakers

ROOT = Path(__file__).resolve().parents[1]
TL = ROOT / "work/tl"
SCRIPT = ROOT / "script"
GLOSSARY = ROOT / "glossary.md"
MAX_ENTRIES = 150
STUB = 6  # a multi-line entry's last line shorter than this is an orphaned word
JAPANESE = re.compile(r"[぀-ヿ一-鿿]")
BLANK = " 　"

# ---- ADAPTER: this game's text format ----
TOKEN = re.compile(r"\{[^}]*\}|\[[0-9A-F]{2}\]")  # control codes and placeholders; must survive translation
FREE = {"{nl}", "{page}", "{sep}", "{nul}"}  # layout codes; {sep}/{nul} end fixed records and insert.py adds them
VARIABLE = r"\{player[^}]*\}"  # a name or number the game draws: "1st" comes out as "1th"
PRINTF = re.compile(r"%[-+ 0#]*\d*(?:\.\d+)?[cdiouxXeEfgGs]")  # sprintf'd text: EN keeps JP's conversions in order
# kept (D1). 様 is also "Lord"/"Your Highness" by the glossary, so reviewers judge that one
HONORIFICS = {"さん": "-san", "くん": "-kun", "君": "-kun", "ちゃん": "-chan", "殿": "-dono"}
HERO = r"\{player(?:_s)?:0000\}(?:\{nl\})?"  # the hero's name is a code, not a glossary row
COMMON = {"隊長", "踊り子", "ホビット", "オヤジ"}  # glossary rows that are no names: 隊長さん is "Captain"
NEWLINE = "{nl}"
PADS = set()
LISTS = set()

# box -> (letters a line, lines a page, joins pages). Boxes not listed: one line, width from docs/boxes.tsv.
# town/battle boxes scroll and {page} only waits for a button, so layout() puts a wait after every 4 lines.
WRAP = {"town_dialogue": (24, 4, True), "battle_dialogue": (24, 4, True), "narration": (32, 9, False), "help": (32, 2, False),
        "skill_help": (32, 3, False), "victory_cond": (32, 8, False)}
CHOICE = re.compile("はい\u3000+いいえ")  # the cursor stops at fixed cells: spaces stay as written
MENU = re.compile("(?:^|\\{nl\\}|\\{page\\})((?:\u3000[^\u3000{][^{]*(?:\\{nl\\}|$)){2,})$")  # options, a cell free for the cursor
TALK = {"town_dialogue", "battle_dialogue", "narration"}
TAIL = re.compile(r"(\{nl\}|\{page\})*$")
MENU_AT = re.compile(r"\[FF\]\[F7\]\[00\]\[(..)\]\[00\]\[..\]\[00\]\[(..)\]")  # options, row of the first
_BOX = {}  # entry id -> box (tools/boxcheck.py)
_REP = {}  # entry id -> id of the first entry with the same Japanese in the same box: translated once, written to all
OWN = {"script_41_0807",  # translated on its own: あれ？ is "Huh?" here and "Have what?" in script_01_0109
       "hexmap_05_0073"}  # starts in an empty box; hexmap_05_0062 follows another text and needs a line break first
_WIDE = {}  # box -> letters a line in docs/boxes.tsv
_WHO = {}  # entry id -> speaker


def docs():
    """(path, entries, entries) per script file."""
    files = insert.load_script()
    if not _BOX:
        first = {}
        for e, box in boxcheck.boxes(files):
            _BOX[e["id"]] = box
            _REP[e["id"]] = e["id"] if e["id"] in OWN else first.setdefault((e["jp"], box), e["id"])
        for r in speakers.rows(ROOT / "docs/boxes.tsv"):
            _WIDE[r[0]] = int(r[2])
        known = speakers.names()
        for battle, _, es in speakers.files():
            _WHO.update((i, known.get(f, f"face {f:x}")) for i, f in speakers.faces(es, battle).items() if f is not None)
    for name, es in files.items():
        yield SCRIPT / name, es, es


def write_doc(path, doc):
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def needs_english(entry):
    text = TOKEN.sub("", entry["jp"]).strip(BLANK) or "{player" in entry["jp"]  # a wide "！" or a lone name counts too
    return entry["status"] != "data" and entry["id"] in _BOX and bool(text) and not entry.get("en")


def entry_key(entry):
    return _REP.get(entry["id"], entry["id"])


def box_of(entry):
    return _BOX.get(entry["id"], "")


def limit_label(entry):
    box = box_of(entry)
    if box in WRAP:
        w, n, pages = WRAP[box]
        return "wraps itself" if pages else f"{n} lines of {w}"
    return f"{boxcheck.PIXELS[box]} px" if box in boxcheck.PIXELS else f"{_WIDE.get(box, '')} letters"


def lines(en):
    """The English as the box shows it, one string per line."""
    return boxcheck.drawn(en, en=True).split("\n")


def width(line, entry):
    return font.small_width(line) if box_of(entry) in boxcheck.PIXELS else len(line)


def fold(text, size):
    """Greedy word wrap on drawn widths (a variable counts as the widest thing it can show)."""
    out = [""]
    for word in text.split():
        one = f"{out[-1]} {word}".strip()
        if out[-1] and len(lines(one)[0]) > size:
            out.append(word)
        else:
            out[-1] = one
    return out[:-2] + balance(out[-2:], size)


def balance(rows, size):
    """No single word on the last row where the row above can spare one. Letters before a name stay even in number: an odd
    run gets a blank of its own (docs/re/text.md)."""
    if len(rows) < 2 or " " in rows[-1] or " " not in rows[-2] or not rows[-1] or re.search(r"[.!?][\"')]*$", rows[-2]):
        return rows  # a one-word sentence of its own is fine
    above, moved = rows[-2].rsplit(" ", 1)
    last = f"{moved} {rows[-1]}"
    if len(lines(last)[0]) > size or "{player" in rows[-1] and len(moved) % 2 == 0:
        return rows
    return [*rows[:-2], above, last]


def fixed(entry):
    """Rows the game puts a cursor or a number on, and Eurus's machine code: line breaks and spaces stay as written."""
    if re.search("[Ａ-Ｚａ-ｚ]", entry["jp"]) and not JAPANESE.search(TOKEN.sub("", entry["jp"])):
        return True
    return bool(CHOICE.search(entry["jp"]) or box_of(entry) == "help" and re.search("(^|\\})\u3000{5,}", entry["jp"]))


def menu(entry, en):
    """(text before, [options]) of a choice list, one option a row; None for other text."""
    found = box_of(entry).endswith("dialogue") and MENU.search(entry["jp"])
    if not found:
        return None
    count = len(re.findall("(?:^|\\{nl\\})\u3000", found[1]))
    parts = re.split(r"\{nl\}|\{page\}", re.sub(r"(\{nl\})+$", "", en))
    options = [p.strip() for p in parts[-count:]]
    head = en[:en.rindex(parts[-count])] if len(parts) > count else ""
    return re.sub(r"(\{nl\}|\{page\})+$", "", head), options


def rows_of(text, size):
    return [r for part in text.split("{nl}") for r in fold(part, size)]


def sentences(text):
    text = re.sub(r"([.!?][\"')]*) +(?=[\"'({A-Z0-9])", "\\1\0", text)
    return re.sub(r"\b(Dr|Mr|Mrs|No|St)\.\0", r"\1. ", text).split("\0")


def boxfuls(text, size, most):
    """Rows for one box after the other. A box ends with a sentence where it can."""
    pages, now = [], None
    for part in text.split("{nl}"):
        for n, sentence in enumerate(sentences(part)):
            joined = sentence if now is None else now + (" " if n else "{nl}") + sentence
            if now is not None and len(rows_of(joined, size)) > most >= len(rows_of(sentence, size)):
                pages.append(rows_of(now, size))
                joined = sentence
            rows = rows_of(joined, size)
            while len(rows) > most:  # a sentence longer than the box
                pages.append(rows[:most])
                rows = rows[most:]
                joined = " ".join(rows)
            now = joined
    return pages + [rows_of(now, size)]


def layout(entry, en):
    """Translator's prose -> the line and page breaks of the box. {nl} and {page} in the prose stay; running it on its own
    output changes nothing."""
    if box_of(entry) not in WRAP or not en.strip() or fixed(entry):
        return en
    if found := menu(entry, en):
        # the cursor stands in the two cells before each option, on the rows after the text (town) or the last rows (battle)
        head, options = found
        rows = "{nl}".join("  " + o for o in options)
        if not head:
            return rows
        head = layout({"id": entry["id"], "jp": ""}, head)
        full = head.split("{page}")[-1].removeprefix("{nl}").count("{nl}") + 1 + len(options) > 4
        return head + ("{page}{nl}" if full else "{nl}") + rows
    size, most, scrolls = WRAP[box_of(entry)]
    pages = []
    for page in re.sub(r"(\{page\}|\{nl\}|\s)+$", "", en).split("{page}"):
        page = re.sub(r"^(\{nl\})+|(\{nl\})+$", "", page.strip())
        pages += boxfuls(page, size, most) if scrolls else [rows_of(page, size)]
    # the Japanese line's own end: a wait, or a break so that the next text or a menu starts on a new row. A break after a
    # full box would scroll its first row away
    end = TAIL.search(entry["jp"])[0]
    end = "{page}{nl}" if "{page}" in end else "{nl}" * (end != "" and (not scrolls or len(pages[-1]) < most))
    head = "{nl}" if en.startswith("{nl}") or box_of(entry) == "victory_cond" and entry["jp"].startswith("{nl}") else ""
    return head + "{page}{nl}".join("{nl}".join(p) for p in pages) + end * (box_of(entry) in TALK)


def prose(entry, en):
    """layout() undone for reviewers: soft breaks become spaces, waits after a full box go."""
    if box_of(entry) not in WRAP or box_of(entry) in ("victory_cond", "skill_help") or not en or fixed(entry):
        return en
    if found := menu(entry, en):
        head, options = found
        return "{nl}".join([prose({"id": entry["id"], "jp": ""}, head)] * bool(head) + ["  " + o for o in options])
    size, most, _ = WRAP[box_of(entry)]
    pages = []
    for page in en.split("{page}"):
        rows = re.sub(r"^(\{nl\})+|(\{nl\})+$", "", page.strip()).split("{nl}")
        text = rows[0]
        for row, after in zip(rows, rows[1:]):  # a break where the next word had room was meant
            first, *more = after.split(" ")
            room = len(fold(f"{row} {first}", size)) == 1 and not (len(more) == 1 and len(fold(f"{row} {after}", size)) > 1)
            text += ("{nl}" if room else " ") + after  # (two words left alone: balance() put the first one there)
        pages.append(text)
    out = "{nl}" * en.startswith("{nl}") + pages[0]
    for page, after in zip(pages, pages[1:]):  # a wait that boxfuls() would put there itself is left out
        sentence = sentences(after.split("{nl}")[0])[0]
        full = len(rows_of(f"{page} {after.split(' ')[0]}", size)) > most
        soft = len(rows_of(f"{page} {sentence}", size)) > most and (full or len(rows_of(sentence, size)) <= most)
        out += (" " if soft else " {page} ") + after
    return out


def width_problems(entry, en):
    box = box_of(entry)
    size, most, pages = WRAP.get(box, (boxcheck.PIXELS.get(box) or _WIDE.get(box), 1, False))
    rows = lines(en)
    if box == "battle_options":  # one string cut into rows of 14
        rows = [en[i:i + size] for i in range(0, len(en), size)]
    out = [f"line {line!r} is {width(line, entry)}, limit {size}" for line in rows
           if size and width(line.rstrip(), entry) > size]
    if box in WRAP and not pages and (n := len(lines(en.removeprefix("{nl}")))) > most:
        out.append(f"{n} lines, room for {most}")
    return out


def story(synopsis):
    """[(chapter, [entries in story order])]: each `## heading` of the synopsis with a `scripts: GLOB ..` line (globs
    under script/, in story order)."""
    files, out = {p: es for p, _, es in docs()}, []
    for line in synopsis.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            out.append((line[3:].strip(), []))
        elif out and line.lower().startswith("scripts:"):
            for g in line.split(":", 1)[1].split():
                for path in sorted(SCRIPT.glob(g)):
                    # an EXE's file is mostly names and menus: only its spoken lines belong to a chapter
                    out[-1][1].extend(e for e in files[path] if path.parent.name != "exe" or box_of(e) in TALK)
    return out


def encodable(char):
    return " " <= char <= "~" or char == "\u3000"  # the name-entry grid keeps its blank cells
# ---- end of ADAPTER ----


def kind(char):
    if "぀" <= char <= "ゟ":
        return "hiragana"
    if "゠" <= char <= "ヿ" and char != "・":  # ・ is a pause or a separator, not part of a name
        return "katakana"
    if "一" <= char <= "鿿" or char == "々":
        return "kanji"
    return "other"


def has_term(jp, term):
    """term occurs as a whole kana or kanji run: ミン isn't in タイミング, くも isn't in ぼくも."""
    jp = jp.replace(" / ", "")
    if term not in jp:  # a thousand glossary rows against every line: the regex below is the slow part
        return False
    for m in re.finditer(re.escape(term), jp):
        a, b = m.start(), m.end()
        if (a == 0 or kind(jp[a - 1]) != kind(term[0])) and (b == len(jp) or kind(jp[b]) != kind(term[-1])):
            return True
    return False


def glossary():
    """[(JP forms, EN forms, avoid forms)] from glossary.md's | JP | EN | max | notes | Avoid | tables. The
    "## Phrasing (from play)" table (| Avoid | Prefer | why | from |, humanqa.py rule) gives ([], [prefer], avoid):
    no JP form, so its Avoid applies to every line."""
    rows = []
    if not GLOSSARY.exists():
        return rows
    phrasing = False
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            phrasing = line.strip() == "## Phrasing (from play)"
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if phrasing:
            if line.startswith("|") and cells[0] not in ("Avoid", "") and not set(cells[0]) <= set("-: "):
                rows.append(([], [cells[1]] if len(cells) > 1 and cells[1] else [],
                             [x.strip() for x in cells[0].split("/") if x.strip()]))
            continue
        if line.startswith("|") and len(cells) >= 2 and cells[0] not in ("JP", "") and not set(cells[0]) <= set("-: "):
            # commas too: "Bran, Plann" read as one form never matched, so the Avoid check passed silently
            avoid = [x.strip() for x in re.split(r"[/,]", cells[4]) if x.strip()] if len(cells) > 4 else []
            rows.append(([x.strip() for x in cells[0].split("/")], [x.strip() for x in cells[1].split("/")], avoid))
    return rows


def problems(entry, en, terms):
    """Every rule, on one line of English."""
    jp = entry["jp"]
    if not en.strip():
        return ["empty English"] if TOKEN.sub("", jp).strip(BLANK) else []  # blank padding stays blank
    out = []
    plain = TOKEN.sub("", en)
    if JAPANESE.search(plain):
        out.append("Japanese left in the English")
    wide = box_of(entry) == "save_title"  # read by the console's memory card screen: full-width Latin
    if bad := sorted({c for c in plain if not (encodable(c) or wide and "！" <= c <= "～") and not JAPANESE.match(c)}):
        out.append(f"unencodable characters {bad}")
    padded = [TOKEN.sub(lambda m: " " if m[0] in PADS else m[0], t) for t in (jp, en)]
    # PADS count only as leading: a centring pad code; trailing pads of a fixed-width field are the build's job
    for side, cut, (j, e) in (("leading", str.lstrip, padded), ("trailing", str.rstrip, (jp, en))):
        if box_of(entry) in ("system_menu", "organise_heading") and cut(j, BLANK) != j and cut(e, BLANK) == e:  # a pad the layout needs was lost; an added one centres
            out.append(f"{side} blank differs from the JP")
    if re.search(r"\\u[0-9a-fA-F]{4}", en) or "\t" in en:
        out.append("escape sequence or tab in the English")
    # beet: descs padded with spaces to a measured wrap of 36 split words in a box that wraps at 38
    if re.search(r" {3,}", plain.strip(BLANK)) and not re.search(f"[{BLANK}]{{2,}}", jp):
        out.append("run of spaces inside the English (padding to force a wrap? use the line-break code)")
    want = Counter(t.lower() for t in TOKEN.findall(jp) if not free(t))  # [color 0f] == [color 0F]
    have = Counter(t.lower() for t in TOKEN.findall(en) if not free(t))
    if want != have:
        out.append(f"control codes differ: JP {dict(want)} EN {dict(have)}")
    # only where the JP has conversions: elsewhere an English "100%" is plain text (guardian, printed by shot)
    if (fmt := [c[-1] for c in PRINTF.findall(jp)]) and fmt != [c[-1] for c in PRINTF.findall(en)]:
        out.append(f"printf conversions differ: JP {fmt} EN {[c[-1] for c in PRINTF.findall(en)]}")
    if re.search(VARIABLE + r"(st|nd|rd|th)\b", en):
        out.append('ordinal suffix after a variable (write "No. [var]")')
    if re.search(r"\{player_s:000[1-6]\}[^ {]", en):  # drawn in 2-letter cells: an odd-length name leaves a blank
        out.append("item, class or number not followed by a space or line end")
    jp_plain = TOKEN.sub("", jp)
    en_terms = " ".join(TOKEN.sub(lambda m: " " if free(m[0]) else m[0], en).replace(NEWLINE, " ").split()).lower()
    # the memory card titles use the short forms of the menu; 30_0111: Rimul's own box opens with a stray "Rimul...",
    # an original-script slip the English drops
    for jps, ens, avoid in terms if not wide and entry.get("id") != "hexmap_30_0111" else ():
        hit = any(has_term(jp_plain, j) for j in jps)
        if hit and not any(" ".join(e.split()).lower() in en_terms for e in ens):
            out.append(f"glossary: {jps[0]} -> {ens[0]}")
        # only where the JP names the term: "Gang" the English word is no misspelt Gangr (gloria-union-en)
        if not jps:  # a Phrasing rule from play: any case, phrases that start or end in punctuation too
            out += [f"phrasing Avoid: {a}" + (f" (prefer {ens[0]})" if ens else "") for a in avoid
                    if re.search(rf"(?<!\w){re.escape(a)}(?!\w)", en, re.I)]
            continue
        out += [f"glossary Avoid: {a}" for a in avoid if (hit or not any(jps)) and re.search(rf"\b{re.escape(a)}\b", en)]
    # only right after a glossary name: お疲れさん, みなさん, 許さん are no honorifics (52 false hits on guardian);
    # a glossary row for name + honorific (a title: 海賊王様 | Pirate King) rules that pair itself
    names = [j for jps, _, _ in terms for j in jps if j not in COMMON]
    for jp_form, en_form in HONORIFICS.items():
        if jp_form not in jp or en_form.lower() in en.lower():  # before the slow scan over every glossary name
            continue
        if any(n + jp_form in jp_plain and n + jp_form not in names for n in names) or re.search(HERO + jp_form, jp):
            out.append(f"honorific {jp_form} needs {en_form}")
    return out + width_problems(entry, en) + (stub(en, jp) if box_of(entry) in ("help", "skill_help") else [])


def free(token):
    return token == NEWLINE or token in FREE or token in PADS or any(f.endswith(":") and token.startswith(f) for f in FREE)


def stub(en, jp=""):
    """An orphaned last word of a wrapped paragraph ("vũ / trụ."). Not one: a line holding a variable (it draws a
    name or number), punctuation only ("...."), a line after a finished sentence, one not starting lowercase (a cry
    "Huh?", a name, a line under a speaker label), or a fixed layout whose JP last line is as short ("Attack / up")."""
    shown = [line.strip() for line in lines(re.sub(VARIABLE, "\0", en)) if line.strip()]
    if len(shown) < 2 or len(shown[-1]) >= STUB:
        return []
    jp_shown = [line.strip(BLANK) for line in lines(jp) if line.strip(BLANK)]
    if len(jp_shown) > 1 and len(jp_shown[-1]) <= STUB:
        return []
    last, prev = shown[-1], shown[-2]
    if "\0" in last or not re.search(r"\w", last) or prev[-1] in ".!?…‼:" or not last[0].islower():
        return []
    return [f"stub last line {last!r}"]


def index():
    result = {}
    for _, _, entries in docs():
        for e in entries:
            if e["id"] in _BOX:  # drawn text only, each distinct string once
                result.setdefault(entry_key(e), e)
    return result


def read_tsv(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def existing():
    return sorted(TL.glob("b[0-9][0-9][0-9].tsv"))


def split(size, boxes=()):
    """Numbers on from the last batch and leaves out ids already batched, so a repeat run can't duplicate work."""
    TL.mkdir(parents=True, exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    taken = {r[0] for p in existing() for r in read_tsv(p)}
    n = max((int(p.stem[1:]) for p in existing()), default=0)
    groups = {}
    first = index()
    synopsis = ROOT / "docs/synopsis.md"
    order = [e for _, es in story(synopsis) for e in es] if synopsis.exists() else []  # story order, then the rest
    for e in order + [e for _, _, es in docs() for e in es]:
        key = entry_key(e)
        if needs_english(e) and key not in taken and (not boxes or box_of(e) in boxes):
            groups.setdefault(key, [first[key]])
    batches, cur, chars = [], [], 0
    for group in groups.values():
        c = sum(len(TOKEN.sub("", e["jp"])) for e in group)
        if cur and (chars + c > size or len(cur) + len(group) > MAX_ENTRIES):
            batches.append(cur)
            cur, chars = [], 0
        cur += group
        chars += c
    if cur:
        batches.append(cur)
    terms = glossary()
    for batch in batches:
        n += 1
        name = f"b{n:03d}"
        path = TL / f"{name}.tsv"
        if path.exists():
            sys.exit(f"{path} already exists")
        rows = [f"{entry_key(e)}\t{_WHO.get(e['id'], '')}\t{box_of(e)}\t{limit_label(e)}\t{e['jp']}" for e in batch]
        path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        jps = " ".join(TOKEN.sub("", e["jp"]) for e in batch)
        used = [(j, ens[0]) for jpl, ens, _ in terms for j in jpl if has_term(jps, j)]
        # the user's phrasing rulings (glossary Phrasing table): every batch, checked by check
        never = [f"never write\t{a}" + (f"  (write: {ens[0]})" if ens else "") for jpl, ens, av in terms if not jpl
                 for a in av]
        (ROOT / f"build/terms_{name}.txt").write_text("".join(f"{j}\t{e}\n" for j, e in used)
                                                      + "".join(f"{x}\n" for x in never)
                                                      or "(no glossary terms in this batch)\n", encoding="utf-8", newline="\n")
    print(f"{len(batches)} new batches in {TL}, {len(taken)} ids already batched")


def read_out(batch):
    """[(id, English)] from bNNN.out.tsv, else bNNN.out.json ({"id": "English"}); [] when neither exists."""
    tsv, js = TL / f"{batch}.out.tsv", TL / f"{batch}.out.json"
    if tsv.exists():
        return [(r[0], "\t".join(r[1:])) for r in read_tsv(tsv)]
    if not js.exists():
        return []
    rows = list(json.loads(js.read_text(encoding="utf-8")).items())
    if bad := [k for k, v in rows if not isinstance(v, str)]:
        sys.exit(f"{js}: values must be strings: {bad[:8]}")
    return rows


def check_batch(batch, entries, terms):
    want = [r[0] for r in read_tsv(TL / f"{batch}.tsv")]
    rows = read_out(batch)
    bad = []
    if [r[0] for r in rows] != want:
        got = [r[0] for r in rows]
        dup = sorted(i for i, c in Counter(got).items() if c > 1)
        bad.append(f"ids differ: missing {sorted(set(want) - set(got))[:8]} extra {sorted(set(got) - set(want))[:8]} "
                   f"duplicate {dup[:8]} (order must match too)")
    rows = [(eid, layout(entries[eid], en) if eid in entries else en) for eid, en in rows]
    for eid, en in rows:
        if eid in entries:
            bad += [f"{eid}: {p}: {en!r}" for p in problems(entries[eid], en, terms)]
    return bad, dict(rows)


def merge(new, overwrite):
    """Refuses to replace different English unless told to, before anything is written."""
    if not overwrite:
        for _, _, entries in docs():
            for e in entries:
                if entry_key(e) in new and e.get("en") and e["en"] != new[entry_key(e)]:
                    sys.exit(f"{e['id']} would lose {e['en']!r}: pass --overwrite if that is meant")
    changed = 0
    for path, doc, entries in docs():
        touched = False
        for e in entries:
            if entry_key(e) in new and e.get("en") != new[entry_key(e)]:
                if "_row" in e:
                    e["_row"][COLUMNS["en"]] = new[entry_key(e)]
                else:
                    e["en"] = new[entry_key(e)]
                    if "status" in e:  # a format without the field doesn't get one per merged entry
                        e["status"] = "done"
                touched = True
                changed += 1
        if touched:
            write_doc(path, doc)
    print(f"merged: {changed} entries changed")


def menus():
    """(question, number of options, row of the first option) where a town question is followed by a choice list."""
    for path, _, entries in docs():
        if path.parent.name != "script":
            continue
        starts = [0]  # where each {sep}-ended segment begins: [FF][F8] jumps to one by number
        for i, e in enumerate(entries):
            starts += [i + 1] * (e["jp"].count("{sep}") if e["status"] == "data" else 0)
        for i, e in enumerate(entries[:-1]):
            code = entries[i + 1]["jp"]
            if e["status"] == "data" or box_of(e) != "town_dialogue" or not e["jp"].endswith("{nl}"):
                continue
            if jump := re.match(r"\[FF\]\[F8\]\[(..)\]\[(..)\]", code):
                at = int(jump[1] + jump[2], 16)
                at = starts[at] if at < len(starts) else len(entries)
            elif code.startswith("[FF][FA]"):
                at = i + 1
            else:
                continue
            texts = 0
            for x in entries[at:]:
                texts += x["status"] != "data"
                found = x["status"] == "data" and MENU_AT.search(x["jp"])
                if found:
                    yield e, int(found[1], 16), int(found[2], 16)
                if found or texts > 1 or x["status"] == "data" and re.search(r"\{sep\}|\[FB\]", x["jp"]):
                    break


def menu_problems():
    """The cursor's row is fixed, and the options push whatever stands above them out of the box unread."""
    out = {}
    for e, count, row in menus():
        pages = [p.strip().removeprefix("{nl}").removesuffix("{nl}").split("{nl}") for p in e["en"].split("{page}")]
        total = sum(map(len, pages))
        if e["en"] and (len(pages[-1]) > row or total < row or count + row < 4 and total != row and "{page}" not in e["jp"]):
            out[entry_key(e)] = f"{entry_key(e)}: the menu after it leaves {row} rows for the question: {e['en']!r}"
    return list(out.values())


def check_all(entries, terms, strict):
    """All shipped English; strict (lint) also fails JP with no English unless script/keep_jp.txt lists it."""
    bad = [f"{i}: {p}: {e['en']!r}" for i, e in entries.items() if e.get("en") for p in problems(e, e["en"], terms)]
    bad += menu_problems()
    if strict:
        path = SCRIPT / "keep_jp.txt"
        rows = [line.split(None, 1) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        keep = {r[0] for r in rows if r and not r[0].startswith("#")}
        bad += [f"keep_jp.txt: {r[0]}: no reason" for r in rows if len(r) == 1 and not r[0].startswith("#")]
        bad += [f"{i}: no English (if meant, add `{i} <reason>` to script/keep_jp.txt)" for i, e in entries.items()
                if needs_english(e) and i not in keep and e["id"] not in keep]
    print(f"{len(entries)} entries, {len(bad)} problems")
    print("\n".join(bad[:200]))
    return 1 if bad else 0


def overflow(path, rows, entries):
    """id, limit, problem, JP, English for each line over its box: the fit agent's whole input, nothing that fits."""
    out = [f"{i}\t{limit_label(entries[i])}\t{'; '.join(w)}\t{entries[i]['jp']}\t{en}" for i, en in rows
           if i in entries and en and (w := width_problems(entries[i], en))]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(r + "\n" for r in out), encoding="utf-8", newline="\n")
    print(f"{len(out)} lines over their box to {path}")


def digest(en):
    return hashlib.sha1(en.encode("utf-8")).hexdigest()[:10]


def stale(rows, since):
    """Rows whose English changed after the pairs file `since` was written (script first, else the batch output it
    showed), and the fresh rest; a row the pairs file didn't cover counts as fresh."""
    seen = dict(r[:2] for r in read_tsv(ROOT / f"{since}.hashes"))
    now = {k: v for p in existing() for k, v in read_out(p.stem)}
    now.update((k, e["en"]) for k, e in index().items() if e.get("en"))
    old = [r for r in rows if r[0] in seen and now.get(r[0], "") != r[1] and digest(now.get(r[0], "")) != seen[r[0]]]
    return old, [r for r in rows if r not in old]


def reviewed(name):
    """The pairs file a fix file's name points to (fix_b012.tsv -> work/review/b012.txt), or None: story, polish and
    term fixes come from no pairs file and are never held back."""
    stems = [p.name[:-len(".txt.hashes")] for p in (ROOT / "work/review").glob("*.txt.hashes")]
    hits = [s for s in stems if re.search(rf"(?<![A-Za-z0-9]){re.escape(s)}(?![A-Za-z0-9-])", Path(name).stem)]
    return f"work/review/{max(hits, key=len)}.txt" if hits else None


def pairs(names, out):
    """Reviewer pairs file: `>> id | JP` / EN for each batch entry, neighbours within 2 lines as context."""
    want, new = set(), {}
    for b in names:
        want |= {r[0] for r in read_tsv(TL / f"{b}.tsv")}
        new.update(read_out(b))
    text, entries_by_key = [], {}
    for path, _, entries in docs():
        entries = [e for e in entries if e["id"] in _BOX]
        keys = [entry_key(e) for e in entries]
        entries_by_key.update((k, e["en"]) for k, e in zip(keys, entries))
        show = sorted({j for n, k in enumerate(keys) if k in want and entries[n]["id"] == k  # its first copy only
                       for j in range(max(0, n - 2), min(len(keys), n + 3))})
        if show:
            text.append(f"## {path.relative_to(SCRIPT).as_posix()}")
        for j, n in enumerate(show):
            if j and n != show[j - 1] + 1:
                text.append("   ...")
            e, k = entries[n], keys[n]
            text.append(f"{'>>' if k in want else '  '} {k} | {_WHO.get(e['id'], '')} | {e['jp']}")
            text.append(f"   {prose(e, e['en'] or new.get(k, ''))}")
    text.append(f"## END - {len(want)} entries")  # reviewers stop after one Read pass; this tells them they did
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    # the English each reviewed line had, so `fix --since` won't put a fix over a line edited after the review
    shown = {k: entries_by_key.get(k) or new.get(k, "") for k in want}
    (out.parent / f"{out.name}.hashes").write_text("".join(f"{k}\t{digest(v)}\n" for k, v in sorted(shown.items())),
                                                   encoding="utf-8", newline="\n")
    print(f"{len(want)} entries to {out}")
    return 0


def chapters(synopsis, out):
    """One file per chapter for the story pass, `>> id | speaker | JP` / EN in story order (story() maps them)."""
    out.mkdir(parents=True, exist_ok=True)
    placed, written = set(), set()
    for n, (name, entries) in enumerate(story(synopsis), 1):
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "chapter"
        path = out / f"{n:02d}_{slug}.txt"
        rows = [f">> {entry_key(e)} | {_WHO.get(e['id'], '')} | {e['jp']}\n   {prose(e, e['en'])}\n" for e in entries
                if e["id"] in _BOX and box_of(e) != "help"]
        path.write_text("".join(rows) + f"## END - {len(rows)} entries\n", encoding="utf-8", newline="\n")
        placed |= {entry_key(e) for e in entries}
        written.add(path.name)
    lost = [k for k, e in index().items() if box_of(e) in ("town_dialogue", "battle_dialogue", "narration") and k not in placed]
    stray = sorted(p.name for p in out.glob("*.txt") if p.name not in written)
    print(f"{len(written)} chapters in {out}")
    if stray:
        print(f"warning: old chapter files not written this run: {stray[:8]}")
    if lost:
        print(f"{len(lost)} entries in no chapter (add `scripts:` globs to {synopsis}): {lost[:8]}")
    return 1 if lost or not written else 0


def fit(text, box=None, key=None):
    """Dry run for translators: width per line against the limit of an entry in that box; with key, that entry's
    own limit and every check problems() runs (codes, glossary, stub against its JP), as check would see it."""
    entry = index().get(key) if key else next((e for e in index().values() if box_of(e) == box), None)
    if entry is None:
        sys.exit(f"no entry {key!r}" if key else f"no entry has box {box!r}")
    text = layout(entry, text)
    for line in lines(text):
        print(f"{width(line, entry):5}  {line}")
    bad = problems(entry, text, glossary()) if key else width_problems(entry, text)
    print(f"limit {limit_label(entry)}: " + ("; ".join(bad) or "OK"))
    return 1 if bad else 0


def terms():
    """Katakana runs, 『』/「」 names and 弱/中/強, 小/中/大 families in 2+ batches that glossary.md lacks."""
    known = {j for jps, _, _ in glossary() for j in jps}
    seen, tiers = {}, {}
    for p in existing():
        jp = "\n".join(r[-1] for r in read_tsv(p))
        found = {t.strip("・") for t in re.findall(r"[ァ-ヺ][ァ-ヺー・]{2,}", jp)}
        found |= {a or b for a, b in re.findall(r"『([^』\n]{1,12})』|「([^」。、！？…\n]{1,12})」", jp)}
        for t in found - known:
            seen.setdefault(t, set()).add(p.stem)
        for stem, tier in re.findall(r"([ァ-ヺー]{2,}|[一-鿿]{2,})([弱中強小大])", jp):
            tiers.setdefault(stem, {}).setdefault(tier, set()).add(p.stem)
    for stem, by in tiers.items():
        for family in ("弱中強", "小中大"):
            got = [t for t in family if t in by]
            if len(got) > 1 and not any(stem in j for j in known):
                seen[f"{stem}{'/'.join(got)}"] = set().union(*(by[t] for t in got))
    rows = sorted(((len(b), t, sorted(b)) for t, b in seen.items() if len(b) > 1), key=lambda r: (-r[0], r[1]))
    for n, t, b in rows:
        print(f"{t}\t{n} batches\t{' '.join(b[:6])}")
    print(f"{len(rows)} terms in 2+ batches missing from {GLOSSARY.name}")
    return 0


def opt(args, flag, default=None):
    """The value after flag; both leave args."""
    if flag not in args:
        return default
    i = args.index(flag)
    value = args[i + 1]
    del args[i:i + 2]
    return value


def main(argv):
    if "-h" in argv or "--help" in argv:  # also `batches.py split --help`: never run a subcommand by accident
        print(__doc__)
        return 0
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], list(argv[1:])
    if cmd == "split":
        boxes = opt(args, "--boxes")
        return split(int(opt(args, "--size", 3500)), boxes.split(",") if boxes else ())
    if cmd == "terms":
        return terms()
    if cmd == "fit":
        box, key = opt(args, "--box"), opt(args, "--id")
        return fit(" ".join(args), box, key)
    if cmd == "chapters":
        return chapters(ROOT / opt(args, "--synopsis", "docs/synopsis.md"), ROOT / opt(args, "--out", "work/qa/story/chapters"))
    if cmd == "pairs":
        out = opt(args, "--out")
        if not out or not args:
            sys.exit(__doc__)
        return pairs(args, ROOT / out)
    if cmd == "fix":  # a reviewer's corrections across batches: merge takes only whole batches
        dry, since = "--dry" in args, opt(args, "--since")
        names = [a for a in args if a != "--dry"]
        if len(names) != 1:
            sys.exit(__doc__)
        rows = [(r[0], "\t".join(r[1:])) for r in read_tsv(ROOT / names[0])]
        since = since or reviewed(names[0])
        if since and since != "none":
            old, rows = stale(rows, since)
            if old:
                print(f"{len(old)} rows skipped, English changed since {since} was reviewed (review them again; "
                      "--since none writes them anyway):")
                print("\n".join(f"  {i}" for i, _ in old))
        entries, terms_ = index(), glossary()
        rows = [(i, layout(entries[i], en) if i in entries else en) for i, en in rows]
        bad = [f"{i}: {p}: {en!r}" for i, en in rows
               for p in (problems(entries[i], en, terms_) if i in entries else ["unknown id"])]
        print(f"{names[0]}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        if not bad and not dry:
            merge(dict(rows), True)
        return 1 if bad else 0
    overwrite = "--overwrite" in args
    over = opt(args, "--overflow-out")
    names = [a for a in args if a != "--overwrite"]
    entries, terms_ = index(), glossary()
    if over:
        overflow(ROOT / over, [r for b in names for r in read_out(b)] if names else
                 [(i, e.get("en", "")) for i, e in entries.items()], entries)
    if cmd == "lint" or cmd == "check" and not names:
        return check_all(entries, terms_, cmd == "lint")
    if cmd not in ("check", "merge") or not names:
        sys.exit(__doc__)
    failed = 0
    for batch in names:
        bad, rows = check_batch(batch, entries, terms_)
        failed += bool(bad)
        print(f"{batch}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        if cmd == "merge" and not bad:
            merge(rows, overwrite)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
