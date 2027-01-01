"""Turn the rendered guidelines into laid-out sections.

The wording stays in the markdown: the functions here move and wrap it. The little
they add (button labels, swatch notes, counts) carries data-added, so render.py can
leave it out when it checks that no words were lost.
"""
import html
import re

from urllib.parse import quote

from bs4 import BeautifulSoup, NavigableString, Tag

CONTACT = "info@puente-dr.org"      # the address published on puente-dr.org

PHOTO = "https://images.ctfassets.net/jio4rtt9yjb9/"
PHOTOS = {
    # Photos already published on puente-dr.org, served by the same CMS.
    "visit": ("7Muve9OfUJN0uCCGmB9hhW/55432aeabbbabf1824145799eb9aa1e7/med_mission.jpg",
              "At a community clinic, one woman records on her phone while another checks an older man's hand."),
    "class": ("55UwheVVS4kfB0AYanQvIV/159ec0e0d4ebe63648edb29431ba423d/KMDP0590.JPG",
              "Residents seated in a yellow community room listen to a woman leading a session."),
    "floor": ("74IYu2gOLYyu8e7sNyv0FD/06b748c4dba6c2ea40dbe5df188a961e/206246f0-eacb-4e61-a520-4acd5de5ec0f.jpg",
              "A man kneels to smooth a new concrete floor inside a wood and tin house."),
    "street": ("2RnsbVLiFs5Q626ltifcva/25e4283283356fc08ee0fc6dd22fc443/5B5757B4-2A6D-42CB-8D70-7C21886E2314__1_.JPG",
               "Two women in Puente shirts check a seated man's health on a narrow blue street."),
}


def photo_html(name, sizes, cls=""):
    path, alt = PHOTOS[name]
    src = lambda w: f"{PHOTO}{path}?w={w}&fm=webp&q=72"
    srcset = ", ".join(f"{src(w)} {w}w" for w in (640, 1100, 1800))
    return (f'<img class="{cls}" src="{src(1100)}" srcset="{srcset}" sizes="{sizes}" alt="{alt}" '
            'referrerpolicy="no-referrer" decoding="async">')


def frag(markup):
    return list(BeautifulSoup(markup, "html.parser").contents)


def el(soup, name, cls=None, children=(), text=None):
    tag = soup.new_tag(name)
    if cls:
        tag["class"] = cls
    if text is not None:
        tag.append(text)
    for c in children:
        tag.append(c.extract() if isinstance(c, (Tag, NavigableString)) else c)
    return tag


def added(tag):
    """Marks text that isn't in the markdown. render.py skips it when it looks for lost words."""
    tag["data-added"] = ""
    return tag


def take_until(start, stop):
    """Siblings after start, up to the first tag whose name is in stop."""
    out, n = [], start.next_sibling
    while n is not None and not (isinstance(n, Tag) and n.name in stop):
        out.append(n)
        n = n.next_sibling
    return out


def label(li):
    """'<strong>What it means:</strong> text' -> ('what it means', strong tag)."""
    first = next((c for c in li.children if not (isinstance(c, NavigableString) and not c.strip())), None)
    if isinstance(first, Tag) and first.name == "p":
        first = next(iter(first.children), None)
    if isinstance(first, Tag) and first.name == "strong":
        return first.get_text(" ", strip=True).rstrip(" :").lower(), first
    return "", None


def strip_colon(strong):
    """Drop the colon that ended an inline label, now that it is a heading."""
    last = strong.contents[-1] if strong.contents else None
    if isinstance(last, NavigableString):
        last.replace_with(re.sub(r":\s*$", "", last))
    nxt = strong.next_sibling
    if isinstance(nxt, NavigableString):
        nxt.replace_with(re.sub(r"^\s*:?\s*", "", nxt))


def capitalise(node):
    for s in node.find_all(string=True):
        if s.strip():
            if s.find_parent("code") is None:
                t = s.lstrip()
                s.replace_with(t[0].upper() + t[1:])
            return


def block(soup, li, cls):
    """A labelled list item as a small headed block."""
    _, strong = label(li)
    strip_colon(strong)
    head = el(soup, "h5", children=list(strong.contents))
    strong.extract()
    body = list(li.contents)
    box = el(soup, "div", cls, [head])
    loose = el(soup, "p")
    for c in body:
        if isinstance(c, Tag) and c.name in ("ul", "ol", "p", "blockquote"):
            box.append(c.extract())
        else:
            loose.append(c.extract())
    if loose.get_text(strip=True):
        capitalise(loose)
        head.insert_after(loose)
    li.extract()
    return box


QUOTE = re.compile(r"^\s*(“.*”(?:\s+and\s+“.*”)?)\s*\(((?:[^()]|\([^()]*\))*)\)\.?\s*$", re.S)


def quote_items(soup, ul, tag="ul"):
    """'“quote” (source)' items become quotations with their source under them."""
    ul["class"] = "quotes"
    for li in ul.find_all("li", recursive=False):
        m = QUOTE.match(li.decode_contents())
        if m:
            li.clear()
            q = el(soup, "blockquote")
            for n in frag(f"<p>{m[1]}</p>"):
                q.append(n)
            li.append(q)
            c = el(soup, "cite")
            for n in frag(m[2]):
                c.append(n)
            li.append(c)


def do_dont(soup, items):
    """Split labelled items into do / don't / evidence / everything else."""
    out = {"do": [], "dont": [], "proof": [], "lead": [], "rest": []}
    for li in items:
        name, _ = label(li)
        name = name.replace("’", "'")
        if name.startswith(("what it means", "overall tone")):
            key = "lead"
        elif name.startswith(("how it shows up", "do's")):
            key = "do"
        elif name.startswith(("what to avoid", "don'ts")):
            key = "dont"
        elif name.startswith(("evidence", "example")):
            key = "proof"
        else:
            key = "rest"
        out[key].append(block(soup, li, key))
    return out


def article(soup, h, nodes, cls, picture=None):
    """One voice attribute or writing context."""
    art = el(soup, "article", cls)
    h.insert_before(art)
    ul = next((n for n in nodes if isinstance(n, Tag) and n.name == "ul"), None)
    head = el(soup, "header", children=[h])
    art.append(head)
    for n in nodes:
        if n is not ul and isinstance(n, Tag):
            head.append(n.extract())
    if ul is None:
        return art
    parts = do_dont(soup, ul.find_all("li", recursive=False))
    ul.extract()
    for b in parts["lead"]:
        head.append(b)
    if picture:
        fig = el(soup, "figure", f"attr-photo photo-{picture}")
        for n in frag(photo_html(picture, "(max-width: 900px) 100vw, 1100px")):
            fig.append(n)
        art.append(fig)
    if parts["rest"]:
        art.append(el(soup, "div", "rest-row", parts["rest"]))
    if parts["do"] or parts["dont"]:
        row = el(soup, "div", "dodont")
        for key in ("do", "dont"):
            if parts[key]:
                row.append(el(soup, "div", f"col col-{key}", parts[key]))
        art.append(row)
    for b in parts["proof"]:
        for inner in b.find_all("ul", recursive=False):
            quote_items(soup, inner)
        art.append(folded(soup, b) if cls == "attr" else b)
    return art


def folded(soup, b):
    """Evidence is for checking a rule, so it opens on request."""
    d = el(soup, "details", "proof")
    n = len(b.select("ul > li"))
    head = b.h5.extract()
    s = el(soup, "summary", children=list(head.contents))
    s.append(added(el(soup, "span", "count", text=f" {n} source{'' if n == 1 else 's'}")))
    d.append(s)
    for c in list(b.contents):
        d.append(c.extract())
    return d


# Column names in the Collect inventory, so a screen reader switches voice.
LANG = {"es": "es", "hk": "ht"}


def stack_tables(root):
    """Column names on each cell, so tables can stack on a phone."""
    for table in root.find_all("table"):
        heads = [th.get_text(" ", strip=True) for th in table.select("thead th")]
        for tr in table.select("tbody tr"):
            for name, td in zip(heads, tr.find_all("td", recursive=False)):
                td["data-label"] = name
                if name.lower() in LANG:
                    td["lang"] = LANG[name.lower()]


def versus(soup, table):
    table.find_parent("div")["class"] = "versus"
    for td in table.select("tbody td"):
        strong = td.find("strong")
        strip_colon(strong)
        rest = el(soup, "span", "why", [c for c in list(td.contents) if c is not strong])
        capitalise(rest)
        td.append(rest)


# Energy is written in words like Calm and Warm; this places them on the same five steps.
LEVEL = {"Low": 1, "Low-Medium": 2, "Medium": 3, "Medium-High": 4, "High": 5, "Calm": 1, "Warm": 3, "Warm-High": 4}


def match_rows(names, headings):
    """Pairs 'Donor appeal / fundraising' with 'Donor appeals and fundraising'. Stops if a pair is unclear."""
    def key(s):
        return [w.rstrip("s") for w in re.findall(r"[a-z]+", s.lower()) if w not in ("and", "or")]

    def shared(a, b):
        n = 0
        for x, y in zip(key(a), key(b)):
            if x != y:
                break
            n += 1
        return n
    out = {}
    for name in names:
        scores = sorted(((shared(name, h), a) for a, h in headings.items()), reverse=True)
        if not scores or scores[0][0] == 0 or (len(scores) > 1 and scores[0][0] == scores[1][0]):
            raise SystemExit(f"No clear guidance section for the tone row: {name}")
        out[name] = scores[0][1]
    odd = [h for a, h in headings.items() if list(out.values()).count(a) != 1]
    if odd:
        raise SystemExit(f"Each writing context needs exactly one row in the tone table: {odd}")
    return out


def tone_matrix(soup, table, headings):
    """Level bars, and a link from each row to its guidance. Returns the rows for the start tiles."""
    table.find_parent("div")["class"] = "table-wrap matrix"
    tiles = []
    targets = match_rows([tr.td.get_text(strip=True) for tr in table.select("tbody tr")], headings)
    for tr in table.select("tbody tr"):
        cells = tr.find_all("td", recursive=False)
        for i in (1, 2, 3):
            level = LEVEL[cells[i].get_text(strip=True)]
            meter = el(soup, "span", f"meter m{level}")
            meter["aria-hidden"] = "true"
            for _ in range(5):
                meter.append(el(soup, "i"))
            cells[i].append(meter)
        name = cells[0].get_text(strip=True)
        anchor = targets[name]
        a = el(soup, "a", children=list(cells[0].contents))
        a["href"] = "#" + anchor
        cells[0].append(a)
        tiles.append((anchor, name, cells[4].get_text(" ", strip=True)))
    return tiles


def swap(soup, li_or_nodes, title_nodes, points):
    """Copy to avoid on one side, what to write on the other."""
    before, after = el(soup, "div", "before"), el(soup, "div", "after")
    before.append(added(el(soup, "p", "swap-label", text="Avoid")))
    after.append(added(el(soup, "p", "swap-label", text="Instead")))
    before.append(el(soup, "p", "swap-quote", title_nodes))
    for li in points:
        text = li.get_text(" ", strip=True)
        p = el(soup, "p", children=list(li.contents))
        li.extract()
        (before if text.startswith("Problem") else after).append(p)
    return el(soup, "div", "swap", [before, after])


def leftover(soup, li, *used):
    """Text in a list item outside the parts the layout places, so none of it is dropped."""
    for n in used:
        n.extract()
    rest = [c for c in li.contents if (c.get_text() if isinstance(c, Tag) else str(c)).strip()]
    return [el(soup, "p", children=rest)] if rest else []


def pillars(soup, ol):
    ol["class"] = "pillars"
    for li in ol.find_all("li", recursive=False):
        title, detail = li.find("strong"), li.find("ul")
        top, base = el(soup, "div", "pillar-top"), el(soup, "div", "pillar-eg")
        top.append(el(soup, "h4", children=list(title.contents)))
        for item in detail.find_all("li", recursive=False):
            b = block(soup, item, "pillar-block")
            (base if b.h5.get_text().startswith("Example") else top).append(b)
        top.extend(leftover(soup, li, title, detail))
        li.clear()
        arch = el(soup, "div", "pillar-arch")
        arch["aria-hidden"] = "true"
        li.extend([top, arch, base])


def examples(soup, h3):
    nodes = [n for n in take_until(h3, ("h3", "h2", "hr")) if isinstance(n, Tag)]
    wrap, cur = el(soup, "div", "examples"), None
    h3.insert_after(wrap)
    for n in nodes:
        first = next(iter(n.children), None)
        if n.name == "p" and isinstance(first, Tag) and first.name == "strong":
            cur = el(soup, "article", "example")
            wrap.append(cur)
            following = n.find_next_sibling()
            if following is not None and following.name == "ul":      # an example to avoid
                cur.append(swap(soup, None, list(n.contents), following.find_all("li", recursive=False)))
                n.extract()
                following.extract()
                continue
            cur.append(el(soup, "h4", children=list(n.contents)))
            n.extract()
            cur.append(el(soup, "div", "why"))
        elif n.parent is None:
            continue
        elif n.name == "blockquote":
            cur.h4.insert_after(n.extract())
        else:
            if n.name == "p" and n.get_text(strip=True).startswith("Fix next time"):
                cur.append(el(soup, "div", "fix"))
            cur.find_all("div", ["why", "fix"], recursive=False)[-1].append(n.extract())


def questions(soup, h3):
    # A resolved question leaves a gap in the numbers, so one heading can have several lists.
    for ol in h3.find_next_siblings(["ol", "h3"]):
        if ol.name == "h3":
            break
        question_list(soup, ol)


def question_list(soup, ol):
    ol["class"] = "questions"
    n = int(ol.get("start", 1))
    for i, li in enumerate(ol.find_all("li", recursive=False)):
        title, detail = li.find("strong"), li.find("ul")
        head = el(soup, "h4", children=list(title.contents))
        head.insert(0, f"{n + i}. ")        # other sections refer to these numbers
        subject = f"Brand voice question {n + i}: {title.get_text(' ', strip=True)}"
        blocks, need, meta = [], None, el(soup, "dl", "q-meta")
        for item in detail.find_all("li", recursive=False):
            b = block(soup, item, "q-block")
            name = b.h5.get_text()
            if name in ("Who decides", "Due"):
                meta.append(el(soup, "div", children=[el(soup, "dt", text=name),
                                                      el(soup, "dd", children=list(b.p.contents))]))
                continue
            if name.startswith("Need"):
                b["class"], need = "q-block q-need", b
            blocks.append(b)
        if need is None:
            raise SystemExit(f"Question {n + i} needs a 'Need from you' line")
        a = added(el(soup, "a", "reply", text="Reply by email"))
        a["href"] = f"mailto:{CONTACT}?subject={quote(subject)}"
        a["aria-label"] = f"Reply by email to question {n + i}"
        need.extend([meta, a])
        extra = leftover(soup, li, title, detail)
        li.clear()
        li["id"] = f"question-{n + i}"
        li.extend([head, *extra, el(soup, "div", "q-body", blocks)])


PROPOSED = '<span class="badge badge-proposed">Proposed</span>'

# The yellows and the typeface are approved. The rest is what each color is seen doing today.
SWATCHES = [("Butter yellow", "#ffe680", "ink", "The brand color"),
            ("Blue", "#3d80fc", "ink", "Too light for small text on white"),
            ("Blue for text", "#0a46b6", "white", "Collect’s blue for text"),
            ("Black", "#161616", "white", "Text and the bridge"),
            ("Off-white", "#f7f7f7", "ink", "Quiet backgrounds"),
            ("Older yellow", "#f3c409", "ink", "An accent, inside the apps only")]

SPECIMEN = (
    '<div class="specimen" data-added>'
    '<ul class="swatches">' + "".join(
        f'<li class="on-{on}" style="background:{hx}"><span>{name}</span><span class="use">{use}</span>'
        f'<button type="button" data-copy="{hx}" aria-label="Copy {name}, {hx}">{hx}</button></li>'
        for name, hx, on, use in SWATCHES) + "</ul>"
    '<div class="logos">' + "".join(
        f'<div class="logo-tile {c}"><svg role="img" aria-label="Puente logo, {n}"><use href="#logo"/></svg></div>'
        for c, n in (("lt-a", "black on yellow"), ("lt-b", "yellow on blue"), ("lt-c", "white on black"))) + "</div>"
    '<div class="type"><p class="type-big">Roboto</p>'
    '<p class="type-row"><span style="font-weight:400">Regular</span><span style="font-weight:700">Bold</span>'
    '<span style="font-weight:900">Black</span><span style="font-weight:900;font-stretch:75%">Condensed Black</span></p></div></div>')

GROUPS = [
    ("Voice", ["executive-summary", "we-are-we-are-not", "brand-personality"]),
    ("Message and tone", ["messaging-framework", "tone-by-context-matrix"]),
    ("Words", ["terminology-guide", "language-to-avoid", "content-examples"]),
    ("Look", ["visual-identity-notes"]),
    ("Review", ["open-questions-for-team-discussion"]),
]
# How the draft was made: its own page, out of a writer's way.
BACKGROUND = ["data-gaps-recommendations", "confidence-scores", "appendix-sources", "generation-metadata"]


def sections(soup):
    """Wrap each h2 and what follows it in a section that carries the anchor."""
    out = {}
    for h2 in soup.find_all("h2", recursive=False):
        body = take_until(h2, ("h2",))
        sec = el(soup, "section")
        h2.insert_before(sec)
        sec["id"] = h2["id"]
        del h2["id"]
        sec["aria-label"] = h2.get_text(" ", strip=True)
        sec.append(h2.extract())
        for n in body:
            sec.append(n.extract())
        for hr in sec.find_all("hr", recursive=False):
            hr.decompose()
        out[sec["id"]] = sec
    return out


def subs(soup, sec):
    """Wrap each h3 group so it can have its own ground."""
    out = {}
    for h3 in sec.find_all("h3", recursive=False):
        body = take_until(h3, ("h3",))
        div = el(soup, "div", f"sub sub-{h3['id']}")
        h3.insert_before(div)
        div.append(h3.extract())
        for n in body:
            div.append(n.extract())
        out[h3["id"]] = div
    return out


def copyable(soup, bq, cited=False):
    """A quoted line people will paste elsewhere. cited: the brackets at the end name its source."""
    paras = bq.find_all("p", recursive=False)
    m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", paras[-1].decode_contents(), re.S) if cited else None
    if m:
        paras[-1].clear()
        for n in frag(m[1]):
            paras[-1].append(n)
        bq.append(el(soup, "cite", text=m[2]))
    approved, proposed = (bq.parent.select_one(f".badge-{k}") is not None for k in ("approved", "proposed"))
    if approved == proposed:
        raise SystemExit("Text with a Copy button has to be marked Approved or Proposed: " + paras[0].get_text()[:60])
    b = added(el(soup, "button", "copy", text="Copy" if approved else "Copy draft"))
    b["type"] = "button"
    if not approved:
        b["data-copied"] = "Copied. Not approved yet"
    b["data-copy"] = "\n\n".join(p.get_text() for p in paras)
    bq.append(b)


def pull_confidence(soup):
    """Confidence describes how the draft was made, so it moves to the background page as one table."""
    rows, section = [], ""
    for h in soup.find_all(["h2", "h4"]):
        chip = h.select_one(".chip")
        if h.name == "h2":
            section = ""
        if chip is None:
            continue
        chip.extract()
        for s in h.find_all(string=True):
            s.replace_with(s.rstrip() if s is h.contents[-1] else s)
        name = h.get_text(" ", strip=True)
        rows.append((h.name == "h4", name, h["id"], chip))
    return rows


def confidence_table(soup, rows):
    table = el(soup, "table", "confidence")
    for n in frag("<thead data-added><tr><th>Section</th><th>Confidence</th></tr></thead><tbody></tbody>"):
        table.append(n)
    for child, name, anchor, chip in rows:
        a = added(el(soup, "a", text=name))
        a["href"] = f"../#{anchor}"
        table.tbody.append(el(soup, "tr", "child" if child else None,
                              [el(soup, "td", children=[a]), el(soup, "td", children=[chip])]))
    return el(soup, "div", "table-wrap", [table])


def level3(box):
    """These labels sit right under an h2, so they count as its next level down."""
    box.h5["aria-level"] = "3"
    return box


def guidelines(body, hints):
    """Returns the guidelines and the background page, each as (markup, contents).
    hints is word-check.json: spellings and exceptions for the word check."""
    soup = BeautifulSoup(body, "html.parser")
    confidence = pull_confidence(soup)
    sec = sections(soup)

    ex = sec["executive-summary"]
    ps = ex.find_all("p", recursive=False)
    lead, rest = ps[0], None
    first = lead.find("strong")
    ex.h2.insert_after(el(soup, "p", "statement", list(first.contents)))
    first.extract()
    lead["class"] = "lead"
    ex.find("ul")["class"] = "traits"
    for li in ex.select(".traits > li"):
        capitalise(li)

    we = sec["we-are-we-are-not"]
    versus(soup, we.find("table"))
    detail = subs(soup, we)["voice-attributes-detail"]
    pics = {"community-led": "class", "concrete": "floor", "plain-and-multilingual": "street"}
    for h4 in detail.find_all("h4", recursive=False):
        article(soup, h4, take_until(h4, ("h4",)), "attr", pics.pop(re.sub(r"^\d+-", "", h4["id"]), None))
    if pics:
        raise SystemExit(f"Photos without a voice attribute: {list(pics)}")

    per = sec["brand-personality"]
    ul = per.find("ul")
    grid = el(soup, "div", "persona")
    ul.insert_before(grid)
    for li in ul.find_all("li", recursive=False):
        grid.append(level3(block(soup, li, "persona-block")))
    ul.extract()

    msg = subs(soup, sec["messaging-framework"])
    for key in ("primary-value-proposition", "secondary-value-proposition", "boilerplate"):
        copyable(soup, msg[key].blockquote, cited=key.startswith("secondary"))
    quote_items(soup, msg["secondary-value-proposition"].ul)
    msg["secondary-value-proposition"].ul["class"] = "quotes retired"
    old = msg["secondary-value-proposition"].ul
    intro = old.find_previous_sibling("p")
    strip = el(soup, "details", "proof")
    old.insert_before(strip)
    strip.append(el(soup, "summary", children=list(intro.contents)))
    strip.append(old.extract())
    intro.extract()
    pillars(soup, msg["key-message-pillars"].ol)

    tone = sec["tone-by-context-matrix"]
    ctx = subs(soup, tone)["context-specific-guidelines"]
    targets = {}
    for h4 in ctx.find_all("h4", recursive=False):
        targets[h4["id"]] = h4.get_text(" ", strip=True)
        article(soup, h4, take_until(h4, ("h4",)), "context")
    tiles = tone_matrix(soup, tone.find("table"), targets)

    term = sec["terminology-guide"]
    for key, div in subs(soup, term).items():
        div.find("table")["class"] = "terms " + key
    avoid = sec["language-to-avoid"]
    ol = avoid.find("ol")
    ol["class"] = "swaps"
    for i, li in enumerate(ol.find_all("li", recursive=False), 1):
        li["id"] = f"avoid-{i}"
        li.insert(0, f"{i}. ")
        ul = li.find("ul").extract()
        li.append(swap(soup, li, list(li.contents), ul.find_all("li", recursive=False)))

    for h3 in sec["content-examples"].find_all("h3", recursive=False):
        examples(soup, h3)
    subs(soup, sec["content-examples"])

    vis = sec["visual-identity-notes"]
    ul = vis.find("ul", recursive=False)
    for n in frag(SPECIMEN):
        ul.insert_before(n)
    notes = el(soup, "div", "notes")
    ul.insert_before(notes)
    for li in ul.find_all("li", recursive=False):
        notes.append(level3(block(soup, li, "note")))
    ul.extract()

    oq = sec["open-questions-for-team-discussion"]
    for h3 in oq.find_all("h3", recursive=False):
        if not h3["id"].startswith("resolved"):
            questions(soup, h3)
    for li in sec["data-gaps-recommendations"].select("li"):
        t = li.find(string=re.compile(r"^\s*\[ \]"))
        if t:
            t.replace_with(re.sub(r"^\s*\[ \]\s*", "", t))
            li.parent["class"] = "todo"

    table = confidence_table(soup, confidence)
    cs = sec["confidence-scores"]
    cs.append(added(el(soup, "h3", text="Every section")))
    cs.h3["id"] = "confidence-by-section"
    cs.append(table)

    order = [i for _, ids in GROUPS for i in ids]
    missing = set(sec) ^ set(order + BACKGROUND)
    if missing:
        raise SystemExit(f"Sections without a place in GROUPS or BACKGROUND: {missing}")
    main, back = BeautifulSoup("", "html.parser"), BeautifulSoup("", "html.parser")
    for i in order:
        s = sec[i].extract()
        s["class"] = "band ref" if i.startswith("open-questions") else "band"
        main.append(s)
    for i in BACKGROUND:
        s = sec[i].extract()
        s["class"] = "band doc"
        back.append(s)
    link_references(main, main, "")
    link_references(back, main, "../")
    finish(main)
    finish(back)

    def children(i):
        kids = {"we-are-we-are-not": ".attr h4", "messaging-framework": ".sub > h3", "tone-by-context-matrix": ".context h4",
                "terminology-guide": ".sub > h3"}.get(i)
        return [(h["id"], h.get_text(" ", strip=True)) for h in main.find(id=i).select(kids)] if kids else []
    toc = [(g, [(i, main.find(id=i)["aria-label"], children(i)) for i in ids]) for g, ids in GROUPS]
    back_toc = [("", [(i, back.find(id=i)["aria-label"], []) for i in BACKGROUND])]
    return (str(main), toc), (str(back), back_toc), tiles, lookup_index(main, hints)


def start(tiles):
    """The two things people come for: guidance for a piece of writing, and a check on a word."""
    items = "".join(f'<li><a href="#{a}"><strong>{html.escape(n)}</strong><span>{html.escape(k)}</span></a></li>' for a, n, k in tiles)
    return ('<section class="band start" id="start" aria-label="Start here">'
            '<h2>What are you writing?</h2>'
            f'<p class="start-note">Each opens its do’s and don’ts. The one-line summaries are {PROPOSED}</p>'
            f'<ul class="tiles">{items}</ul>'
            '<form class="lookup" role="search" id="lookup-form"><label for="lookup">Can I say this?</label>'
            '<p id="lookup-help">Type a word or phrase. This checks the whole guide.</p>'
            '<input id="lookup" type="search" placeholder="beneficiaries" autocomplete="off" autocapitalize="none" spellcheck="false" aria-describedby="lookup-help">'
            '<p class="lookup-status" role="status"></p><div class="answers"></div></form></section>')


QUOTED = re.compile(r"“([^”]+)”")


def quoted(node):
    """The quoted phrases in a node. A quote with a gap in it is two phrases."""
    return [p.strip(" ,;") for q in QUOTED.findall(node.get_text(" ", strip=True).replace("\xa0", " "))
            for p in q.split("…") if p.strip(" ,;.")]


def plain(node):
    """A cell's text, and whether it carries a Proposed badge. A badge that opens or closes the text
    speaks for all of it, so the caller shows it. One in the middle stays as the word Proposed."""
    copy = BeautifulSoup(str(node), "html.parser")
    for x in copy.select(".meter, .swap-label"):
        x.decompose()
    badges = copy.select(".badge-proposed")
    whole = copy.get_text("", strip=True)
    for x in badges:
        before = "".join(s for s in x.find_all_previous(string=True)).strip()
        after = "".join(s for s in x.find_all_next(string=True) if x not in s.parents).strip()
        if before and after.strip(" .)"):
            x.replace_with("Proposed ")
        else:
            x.decompose()
    text = re.sub(r"\s+", " ", copy.get_text(" ", strip=True))
    text = re.sub(r"\s+([,.;:)”])", r"\1", re.sub(r"([(“])\s+", r"\1", text)).strip()
    return text, bool(badges) and bool(whole)


def lookup_index(root, hints):
    """What the word check knows, read from the guide itself.

    kind is use, avoid, never, rule (a rule about a topic, such as pricing) or depends
    (right in one meaning, wrong in another). proposed marks a replacement, and draft a
    whole entry, that nobody has approved yet. say lists the spellings an entry answers to.
    Each spelling belongs to the first entry that explains it best, so one word gets one answer.
    near lists words that together mean the same thing; unless, what makes a spelling fine.
    """
    out, taken = [], set()

    def same(s):
        return re.sub(r"^(the|an?) ", "", re.sub(r"[^a-z0-9&]+", " ", s.lower()).strip())

    unused = {k for part in ("also", "near", "unless") for k in hints[part]} | set(hints["depends"])
    depends = {same(s) for s in hints["depends"]}

    def add(kind, term, say, why="", instead="", href="", where="", proposed=False, shared=False, draft=False):
        say = [s for s in dict.fromkeys(x.strip() for x in say) if s and (shared or same(s) not in taken)]
        if not say:
            return
        for part in ("also", "near", "unless"):
            for k in hints[part]:
                if k in say:
                    unused.discard(k)
        for s in list(say):
            say += [x for x in hints["also"].get(s, []) if x not in say]
        if kind == "avoid" and any(same(s) in depends for s in say):
            kind = "depends"
            unused.difference_update(k for k in hints["depends"] if same(k) in map(same, say))
        taken.update(same(s) for s in say)
        e = {"kind": kind, "term": term, "say": say, "why": why, "instead": instead, "href": href, "where": where,
             "proposed": proposed, "draft": draft}
        near = [pair for s in say for pair in hints["near"].get(s, [])]
        unless = {s: hints["unless"][s] for s in say if s in hints["unless"]}
        out.append(e | ({"near": near} if near else {}) | ({"unless": unless} if unless else {}))

    def rows(key):
        h = root.find(id=key)
        return h["id"], [tr.find_all("td", recursive=False) for tr in h.parent.select("tbody tr")]

    def names(text, brackets=False):
        """'residents / families', 'community health workers (CHWs)' -> the separate names."""
        inside = re.findall(r"\(([^)]*)\)", text) if brackets else []
        inside = [re.sub(r" after first use$", "", s) for s in inside]
        parts = re.split(r"\s*[/,]\s*", re.sub(r"\([^)]*\)", " ", text)) + inside
        return [p.strip(" “”") for p in parts if p.strip(" “”") and not p.strip().startswith("used as")]

    def sentence(s):
        return s[:1].upper() + s[1:]

    def notes(cell):
        """'“medical missions” (those are the partners’ trips)' -> {'medical missions': 'Those are …'}"""
        text = plain(cell)[0]
        return {m[1].strip(" ,;"): sentence(m[2]) + ". " for m in re.finditer(r"“([^”]+)”\s*\(([^)]*)\)", text)}

    # Why a word is avoided, for words that the must-use table also gives a replacement for.
    reasons = {}
    avoid_key, avoid_rows = rows("avoid-these-terms")
    for term, why, _ in avoid_rows:
        for n in names(plain(term)[0]):
            reasons[same(n)] = plain(why)[0]

    approved, swaps = set(), {}
    for key, where, usage_at, alts_at in (("must-use-terms", "Must-Use Terms", 1, 2), ("preferred-terms", "Preferred Terms", 1, 1)):
        for cells in rows(key)[1]:
            (name, draft), usage = plain(cells[0]), plain(cells[usage_at])[0]
            say = names(name, brackets=True)
            approved.update(s.lower() for s in say)
            add("use", name, say, usage, "", key, where, shared=True, draft=draft)
            for b in cells[usage_at].select(".badge-proposed"):       # '[Proposed] Spanish: promotores de salud'
                other = b.find_next_sibling("em")
                if other:
                    word = other.get_text(" ", strip=True)
                    approved.add(word.lower())
                    add("use", word, [word], f"{str(b.next_sibling).strip(' :')} for {name}.", "", key, where, draft=True)
            note = notes(cells[alts_at])
            for alt in quoted(cells[alts_at]):
                alt = alt.lstrip("…, ")
                swaps.setdefault(same(alt) if "-" not in alt else alt, []).append((alt, name, usage, key, where, draft, note.get(alt, "")))
    for found in swaps.values():
        alt, _, _, key, where, _, note = found[0]
        why = note + (reasons.get(same(alt)) or " ".join(f"{n}: {u.rstrip('.')}." for _, n, u, *_ in found))
        add("avoid", alt, [alt], why, " or ".join(f[1] for f in found), key, where, shared=True, proposed=any(f[5] for f in found))
    for term, why, instead in avoid_rows:
        (text, draft), (better, proposed) = plain(term), plain(instead)
        add("avoid", text, names(text), plain(why)[0], better, avoid_key, "Avoid These Terms", proposed=proposed, draft=draft)
        if "(unexplained)" in text:
            for q in quoted(instead):
                add("use", q, [re.sub(r"\s*\([^)]*\)", "", q)], "Fine once it’s spelled out.", "", avoid_key, "Avoid These Terms")
    never = next(h["id"] for h in root.select("#terminology-guide h3") if h["id"].startswith("never-use"))
    for term, why in rows(never)[1]:
        text = plain(term)[0]
        if quoted(term):
            add("never", text, quoted(term), plain(why)[0], "", never, "Never Use")
        else:
            topic = re.split(r" anywhere | inside | that ", text)[0]
            add("rule", text, re.split(r", | or ", topic), plain(why)[0], "", never, "Never Use")
    better_at = {}
    for sw in root.select("#language-to-avoid .swap, #content-examples .swap"):
        said = sw.select_one(".swap-quote")
        after, proposed = plain(sw.select_one(".after"))
        after = sentence(re.sub(r"^(Better|Fix)( \(source\))?: ", "", after))
        home = sw.find_parent("section")
        href = (sw.find_parent("li") or home)["id"]
        better_at[href] = (after, proposed)
        see = re.fullmatch(r"See Language to Avoid #(\d+)\.?", after)
        if see:
            href = f"avoid-{see[1]}"
            after, proposed = better_at[href]
        why = " ".join(plain(p)[0] for p in sw.select(".before > p:not(.swap-label):not(.swap-quote)"))
        add("avoid", re.sub(r"^\d+\. ", "", plain(said)[0]), quoted(said), sentence(re.sub(r"^Problem: ", "", why)),
            after, href, "Language to Avoid" if see else home["aria-label"], proposed, shared=True)
    for n in root.select(".dont li, .dont > p"):
        h = n.find_parent("article").h4
        for q in quoted(n):
            if q.lower() not in approved:
                add("avoid", q, [q], plain(n)[0], "", h["id"], h.get_text(" ", strip=True),
                    draft=n.find_parent("div", "dont").h5.select_one(".badge-proposed") is not None)
    for li in root.select(".fix li"):         # only the proposed fixes quote the wording to replace
        if li.select_one(".badge-proposed"):
            for q in quoted(li):
                add("avoid", q, [q], sentence(plain(li)[0]), "", "content-examples", "Content Examples", draft=True)
    for h5 in root.select(".attr .rest-row h5"):
        if h5.get_text().startswith("Exclamation"):
            h = h5.find_parent("article").h4
            add("rule", plain(h5)[0], ["exclamation mark", "exclamation point"], plain(h5.find_next_sibling("p"))[0], "", h["id"],
                h.get_text(" ", strip=True), draft=h5.select_one(".badge-proposed") is not None)
    for td in root.select(".versus td:last-child"):
        for q in quoted(td):
            add("avoid", q, [q], sentence(plain(td.select_one(".why"))[0]), "", "we-are-we-are-not", "We Are / We Are Not")
    if unused:
        raise SystemExit(f"word-check.json mentions phrases that aren't in the guide: {sorted(unused)}")
    return {"entries": out, "case": hints["case"]}


def link_references(root, home, path):
    """'Open Question 6', 'Q6' and 'Language to Avoid #3' become links to the entry in home."""
    for pattern, prefix in ((r"(?:Open Question |\bQ)(\d+)\b(?! (?:board|FY))", "question-"), (r"Language to Avoid #(\d+)", "avoid-")):
        for s in root.find_all(string=re.compile(pattern)):
            if s.find_parent(["a", "button", "script"]):
                continue
            linked = re.sub(pattern, lambda m: f'<a href="{path}#{prefix}{m[1]}">{m[0]}</a>' if home.find(id=prefix + m[1]) else m[0],
                            str(s).replace("&", "&amp;").replace("<", "&lt;"))
            s.replace_with(*frag(linked))


def finish(root):
    stack_tables(root)
    for chip in root.select(".chip"):
        chip.insert(0, frag('<span class="bars" aria-hidden="true"><i></i><i></i><i></i></span>')[0])


def short(text):
    """A heading cut down for the contents list."""
    text = re.split(r" — |: (?=http)| \((?=domains/|https?:|shown |full |observed|generated|`)", text)[0]
    return re.sub(r"\s*`[^`]*`", "", text).strip()


def mark_languages(soup):
    """The Collect inventory quotes each string as 'ES: …' and 'HK: …' lines inside long blocks."""
    for s in soup.select("pre code"):
        text = s.string
        if text and re.search(r"^\s*(ES|HK): ", text, re.M):
            s.clear()
            for part in re.split(r"(^\s*(?:ES|HK): .*$)", text, flags=re.M):
                m = re.match(r"(\s*(ES|HK): )(.*)$", part, re.S)
                if m:
                    s.append(m[1])
                    span = el(soup, "span", text=m[3])
                    span["lang"] = LANG[m[2].lower()]
                    s.append(span)
                elif part:
                    s.append(part)


def document(body):
    """The report and the source inventories: long reading, lightly dressed."""
    soup = BeautifulSoup(body, "html.parser")
    out = sections(soup)
    for s in out.values():
        s["class"] = "band doc"
    # Anything before the first h2 is the introduction.
    intro = [n for n in soup.contents if n not in out.values()]
    if any(n.get_text(strip=True) for n in intro):
        sec = el(soup, "section", "band doc intro", intro)
        soup.insert(0, sec)
    finish(soup)
    mark_languages(soup)

    def children(s):
        heads = s.find_all("h3") or s.find_all("h4")
        return [(h["id"], short(h.get_text(" ", strip=True))) for h in heads]
    return str(soup), [("", [(i, short(s["aria-label"]), children(s)) for i, s in out.items()])]


FIND = ('<form class="find" role="search"><label for="find">Find on this page</label>'
        '<input id="find" type="search" autocomplete="off" spellcheck="false">'
        '<p class="find-status" role="status"></p><ol class="find-results"></ol></form>')
