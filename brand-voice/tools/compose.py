"""Turn the rendered guidelines into laid-out sections.

Every function here only moves and wraps what the markdown already says, so the
wording stays in the source file. render.py checks that no words were lost.
"""
import re

from bs4 import BeautifulSoup, NavigableString, Tag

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


def tags(node):
    return [c for c in node.children if isinstance(c, Tag)]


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
        art.append(b)
    return art


def stack_tables(root):
    """Column names on each cell, so tables can stack on a phone."""
    for table in root.find_all("table"):
        heads = [th.get_text(" ", strip=True) for th in table.select("thead th")]
        for tr in table.select("tbody tr"):
            for name, td in zip(heads, tr.find_all("td", recursive=False)):
                td["data-label"] = name


def versus(soup, table):
    table.find_parent("div")["class"] = "versus"
    for td in table.select("tbody td"):
        strong = td.find("strong")
        strip_colon(strong)
        rest = el(soup, "span", "why", [c for c in list(td.contents) if c is not strong])
        capitalise(rest)
        td.append(rest)


LEVEL = {"Low": 1, "Low-Medium": 2, "Medium": 3, "Medium-High": 4, "High": 5}


def tone_matrix(soup, table, targets):
    table.find_parent("div")["class"] = "table-wrap matrix"
    for tr in table.select("tbody tr"):
        cells = tr.find_all("td", recursive=False)
        for i in (1, 3):
            text = cells[i].get_text(strip=True)
            if text in LEVEL:
                meter = el(soup, "span", f"meter m{LEVEL[text]}")
                meter["aria-hidden"] = "true"
                for _ in range(5):
                    meter.append(el(soup, "i"))
                cells[i].append(meter)
        name = cells[0].get_text(strip=True)
        for start, anchor in targets.items():
            if name.startswith(start):
                a = el(soup, "a", children=list(cells[0].contents))
                a["href"] = "#" + anchor
                cells[0].append(a)


def swap(soup, li_or_nodes, title_nodes, points):
    """Copy to avoid on one side, what to write on the other."""
    before, after = el(soup, "div", "before"), el(soup, "div", "after")
    before.append(el(soup, "p", "swap-label", text="Avoid"))
    after.append(el(soup, "p", "swap-label", text="Instead"))
    before.append(el(soup, "p", "swap-quote", title_nodes))
    for li in points:
        text = li.get_text(" ", strip=True)
        p = el(soup, "p", children=list(li.contents))
        li.extract()
        (before if text.startswith("Problem") else after).append(p)
    return el(soup, "div", "swap", [before, after])


def pillars(soup, ol):
    ol["class"] = "pillars"
    for li in ol.find_all("li", recursive=False):
        title, detail = li.find("strong"), li.find("ul")
        top, base = el(soup, "div", "pillar-top"), el(soup, "div", "pillar-eg")
        top.append(el(soup, "h4", children=list(title.contents)))
        for item in detail.find_all("li", recursive=False):
            b = block(soup, item, "pillar-block")
            (base if b.h5.get_text().startswith("Example") else top).append(b)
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
            cur.find("div", "why").append(n.extract())


def questions(soup, h3):
    ol = h3.find_next_sibling("ol")
    ol["class"] = "questions"
    n = int(ol.get("start", 1))
    for i, li in enumerate(ol.find_all("li", recursive=False)):
        title, detail = li.find("strong"), li.find("ul")
        head = el(soup, "h4", children=list(title.contents))
        head.insert(0, f"{n + i}. ")        # other sections refer to these numbers
        blocks = []
        for item in detail.find_all("li", recursive=False):
            b = block(soup, item, "q-block")
            if b.h5.get_text().startswith("Need"):
                b["class"] = "q-block q-need"
            blocks.append(b)
        li.clear()
        li["id"] = f"question-{n + i}"
        li.extend([head, el(soup, "div", "q-body", blocks)])


SWATCHES = [("Butter yellow", "#ffe680", "ink"), ("Blue", "#3d80fc", "ink"), ("Blue for text", "#0a46b6", "white"),
            ("Brand yellow", "#f3c409", "ink"), ("Black", "#161616", "white"), ("Off-white", "#f7f7f7", "ink")]

SPECIMEN = (
    '<div class="specimen">'
    '<ul class="swatches">' + "".join(
        f'<li class="on-{on}" style="background:{hx}"><span>{name}</span><button type="button" data-copy="{hx}">{hx}</button></li>'
        for name, hx, on in SWATCHES) + "</ul>"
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
    ("Behind this draft", ["open-questions-for-team-discussion", "data-gaps-recommendations", "confidence-scores",
                           "appendix-sources", "generation-metadata"]),
]
REFERENCE = set(GROUPS[-1][1])


def sections(soup):
    """Wrap each h2 and what follows it in a section that carries the anchor."""
    out = {}
    for h2 in soup.find_all("h2", recursive=False):
        body = take_until(h2, ("h2",))
        sec = el(soup, "section")
        h2.insert_before(sec)
        sec["id"] = h2["id"]
        del h2["id"]
        sec["aria-label"] = re.sub(r"\s*(High|Medium|Low) confidence$", "", h2.get_text(" ", strip=True))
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


def copyable(soup, bq):
    """A quoted line people will paste elsewhere, with its source kept apart."""
    p = bq.p
    m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", p.decode_contents(), re.S)
    if m:
        p.clear()
        for n in frag(m[1]):
            p.append(n)
        bq.append(el(soup, "cite", text=m[2]))
    b = el(soup, "button", "copy", text="Copy")
    b["type"] = "button"
    b["data-copy"] = p.get_text()
    bq.append(b)


def guidelines(body):
    soup = BeautifulSoup(body, "html.parser")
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
    pics = {"2": "class", "4": "floor", "5": "street"}
    for h4 in detail.find_all("h4", recursive=False):
        num = h4.get_text(strip=True)[0]
        article(soup, h4, take_until(h4, ("h4",)), "attr", pics.get(num))

    per = sec["brand-personality"]
    ul = per.find("ul")
    grid = el(soup, "div", "persona")
    ul.insert_before(grid)
    for li in ul.find_all("li", recursive=False):
        grid.append(block(soup, li, "persona-block"))
    ul.extract()

    msg = subs(soup, sec["messaging-framework"])
    for key in ("primary-value-proposition", "secondary-value-proposition", "boilerplate"):
        copyable(soup, msg[key].blockquote)
    quote_items(soup, msg["secondary-value-proposition"].ul)
    msg["secondary-value-proposition"].ul["class"] = "quotes retired"
    pillars(soup, msg["key-message-pillars"].ol)

    tone = sec["tone-by-context-matrix"]
    ctx = subs(soup, tone)["context-specific-guidelines"]
    targets = {}
    for h4 in ctx.find_all("h4", recursive=False):
        targets[h4.get_text(strip=True).split()[0]] = h4["id"]
        article(soup, h4, take_until(h4, ("h4",)), "context")
    tone_matrix(soup, tone.find("table"), targets)

    term = sec["terminology-guide"]
    for key, div in subs(soup, term).items():
        div.find("table")["class"] = "terms " + key
    intro = term.find("p", recursive=False)
    for n in reversed(frag(
            '<form class="lookup" role="search"><label for="lookup">Look up a word</label>'
            '<input id="lookup" type="search" placeholder="beneficiaries, dashboard, empower" autocomplete="off">'
            '<p class="lookup-status" role="status"></p></form>')):
        intro.insert_after(n)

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
        notes.append(block(soup, li, "note"))
    ul.extract()

    oq = sec["open-questions-for-team-discussion"]
    for h3 in oq.find_all("h3", recursive=False)[1:]:
        questions(soup, h3)
    for li in sec["data-gaps-recommendations"].select("li"):
        t = li.find(string=re.compile(r"^\s*\[ \]"))
        if t:
            t.replace_with(re.sub(r"^\s*\[ \]\s*", "", t))
            li.parent["class"] = "todo"

    order = [i for _, ids in GROUPS for i in ids]
    missing = set(sec) ^ set(order)
    if missing:
        raise SystemExit(f"Sections without a place in GROUPS: {missing}")
    root = BeautifulSoup("", "html.parser")
    for i in order:
        s = sec[i].extract()
        s["class"] = "band ref" if i in REFERENCE else "band"
        root.append(s)
    link_references(root)
    finish(root)
    toc = [(g, [(i, root.find(id=i)["aria-label"]) for i in ids]) for g, ids in GROUPS]
    toc[0][1].insert(2, ("voice-attributes-detail", "Voice Attributes Detail"))
    return str(root), toc


def link_references(root):
    """'Open Question 6' and 'Language to Avoid #3' become links to the entry."""
    for pattern, prefix in ((r"Open Question (\d+)", "question-"), (r"Language to Avoid #(\d+)", "avoid-")):
        for s in root.find_all(string=re.compile(pattern)):
            if s.find_parent(["a", "button", "script"]):
                continue
            linked = re.sub(pattern, lambda m: f'<a href="#{prefix}{m[1]}">{m[0]}</a>' if root.find(id=prefix + m[1]) else m[0],
                            str(s).replace("&", "&amp;").replace("<", "&lt;"))
            s.replace_with(*frag(linked))


def finish(root):
    stack_tables(root)
    for chip in root.select(".chip"):
        chip.insert(0, frag('<span class="bars" aria-hidden="true"><i></i><i></i><i></i></span>')[0])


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
    return str(soup), [("", [(i, s["aria-label"]) for i, s in out.items()])]
