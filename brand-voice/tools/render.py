"""Render the private brand-voice sources to readable HTML pages.

The readable pages are written to a temporary folder OUTSIDE the repo
(argument 1). tools/encrypt.mjs then encrypts them into brand-voice/.
Nothing readable is ever written into this public repo.

Sources default to ../../puente-design-brand-discovery (the workspace folder next to
this repo); set BRAND_SRC to use another folder. word-check.json in that folder holds
extra spellings and exceptions for the word check.

compose.py lays the guidelines out section by section, and splits off the notes on
how the draft was made as their own page (background/). It only rearranges what the
markdown says: check_words() stops the build if any word goes missing.

Needs: pip install markdown-it-py mdit-py-plugins beautifulsoup4
"""
import html
import json
import os
import pathlib
import posixpath
import re
import sys
from collections import Counter

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin

import compose

HERE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path(os.environ.get("BRAND_SRC", HERE / ".." / ".." / ".." / "puente-design-brand-discovery")).resolve()
OUT = pathlib.Path(sys.argv[1]).resolve()
if OUT == HERE.parent or HERE.parent in OUT.parents:
    sys.exit("Refusing to write readable pages inside the public repo.")

# (output path, page title, nav label, source file)
PAGES = [
    ("", "Brand voice guidelines", "Guidelines", "brand-voice-guidelines-DRAFT.md"),
    ("background", "About this draft", "About this draft", "brand-voice-guidelines-DRAFT.md"),
    ("report", "Brand discovery report", "Discovery report", "discovery-report.md"),
    ("sources/notion", "Source inventory: Notion", "Notion", "inventories/notion.md"),
    ("sources/website", "Source inventory: puente-dr.org and annual-report text", "puente-dr.org", "inventories/website.md"),
    ("sources/gatsby", "Source inventory: website repo and Contentful", "Website repo + Contentful", "inventories/gatsby.md"),
    ("sources/collect", "Source inventory: Puente Collect", "Puente Collect", "inventories/collect.md"),
    ("sources/annual-report", "Source inventory: annual-report repo", "Annual reports", "inventories/annual-report.md"),
    ("sources/other-sources", "Source inventory: grant, board deck, store, Manage", "Grant, board deck, stores", "inventories/other-sources.md"),
]
TARGET = {pathlib.Path(src).stem: path for path, _, _, src in PAGES}
TARGET["brand-voice-guidelines-DRAFT"] = ""
HINTS = json.loads((SRC / "word-check.json").read_text(encoding="utf-8"))
UPDATED = re.search(r"\*\*Updated:\*\* (\d{4}-\d{2}-\d{2})", (SRC / PAGES[0][3]).read_text(encoding="utf-8"))[1]

CSS = (HERE / "bridge.css").read_text(encoding="utf-8") + (HERE / "style.css").read_text(encoding="utf-8")
JS = (HERE / "page.js").read_text(encoding="utf-8")
LOGO = re.search(r'<path .*?</path>', (HERE / "logo.svg").read_text(encoding="utf-8"), re.S).group(0).replace(' id="path0"', "")
BRIDGE = '<div class="pillars-row" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div>'


def words(markup):
    soup = BeautifulSoup(markup, "html.parser")
    for n in soup.select("[data-added]"):       # labels the layout adds can't stand in for lost text
        n.decompose()
    text = soup.get_text(" ")
    return Counter(re.findall(r"\w+", text.lower()))


def check_words(name, before, after):
    lost = words(before) - words(after)
    if lost:
        sys.exit(f"{name}: the layout lost words from the source: {dict(lost)}")


def rel(from_path, to_path):
    depth = len([p for p in from_path.split("/") if p])
    return ("../" * depth or "./") + (to_path + "/" if to_path else "")


def slug(text):
    text = re.sub(r"\(Confidence: \w+\)", "", text)
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def render(page_path, title, src_text):
    # Links between the source documents become links between pages.
    def fix_link(m):
        stem = pathlib.Path(m.group(2)).stem
        if stem in TARGET:
            return f"]({rel(page_path, TARGET[stem])}{m.group(3) or ''})"
        return m.group(0)
    src_text = re.sub(r"\]\(((?:\.\./)?(?:inventories/)?)([\w-]+\.md)(#[\w-]+)?\)", fix_link, src_text)

    # The page header carries the title (and, on the guidelines, the draft notice).
    src_text = re.sub(r"\A# .*\n+", "", src_text)
    if page_path in ("", "background"):
        src_text = re.sub(r"\A(> .*\n)+\n*", "", src_text)

    md = MarkdownIt("commonmark", {"html": False, "typographer": True}).enable(["table", "smartquotes"])
    md.use(anchors_plugin, min_level=2, max_level=4, slug_func=slug)
    tokens = md.parse(src_text)
    body = md.renderer.render(tokens, md.options, {})

    badge = '<span class="badge badge-proposed">Proposed</span>'
    body = re.sub(r"<(strong|em)><(em|strong)>Proposed:?</\2></\1>", badge, body)
    body = re.sub(r"<em>\(?Proposed\)?:?</em>", badge, body)
    body = re.sub(r"<strong>Approved by ([^<,]+), (\d{4}-\d\d-\d\d)[.:]?</strong>",
                  r'<span class="badge badge-approved">Approved</span> by \1, \2', body)
    odd = re.search(r"<(?:strong|em)>\(?(?:Proposed|Approved)\b[^<]*", body)
    if page_path == "" and odd:
        sys.exit(f"This status isn't written in a form that becomes a badge: {odd[0]}")
    body = re.sub(r"\(Confidence: (High|Medium|Low)\)",
                  lambda m: f'<span class="chip chip-{m.group(1).lower()}">{m.group(1)} confidence</span>', body)
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")

    plain, extra = body, ""
    if page_path in ("", "background"):
        guide, background, tiles, index = compose.guidelines(body, HINTS)
        check_words("guidelines", plain, guide[0] + background[0])
        body, toc = guide if page_path == "" else background
        if page_path == "":
            body = compose.start(tiles) + body
            toc = [("", [("start", "Start here", [])])] + toc
            data = json.dumps(index, ensure_ascii=False).replace("<", "\\u003c")
            extra = f'<script type="application/json" id="lookup-index">{data}</script>'
    else:
        body, toc = compose.document(body)
        check_words(page_path, plain, body)

    def toc_link(anchor, name, kids=()):
        nested = "<ol>" + "".join(toc_link(*k) for k in kids) + "</ol>" if kids else ""
        return f'<li><a href="#{anchor}">{html.escape(name)}</a>{nested}</li>'
    toc_html = ""
    for group, items in toc:
        links = "".join(toc_link(*i) for i in items)
        toc_html += f"<li><span>{html.escape(group)}</span><ol>{links}</ol></li>" if group else links

    def nav_link(p, label):
        cur = ' aria-current="page"' if p == page_path else ""
        return f'<li><a href="{rel(page_path, p)}"{cur}>{html.escape(label)}</a></li>'
    main_nav = "".join(nav_link(p, label) for p, _, label, _ in PAGES if not p.startswith("sources/"))
    source_nav = "".join(nav_link(p, label) for p, _, label, _ in PAGES if p.startswith("sources/"))
    in_sources = " class=\"here\"" if page_path.startswith("sources/") else ""

    check_word = f'{rel(page_path, "") if page_path else ""}#lookup'
    find = "" if page_path in ("", "background") else compose.FIND
    moved = f' data-moved="{" ".join(compose.BACKGROUND)}"' if page_path == "" else ""

    if page_path == "":
        kind = "home"
        status = (f'<p><strong>Draft for review, not yet adopted.</strong> Items marked {badge} are recommendations, '
                  'not existing Puente copy. Every quotation with a source beside it was checked against that source. The other sample sentences are ours.</p>'
                  '<ul class="jump"><li><a href="#start">What are you writing?</a></li><li><a href="#lookup">Check a word</a></li>'
                  '<li><a href="#open-questions-for-team-discussion">Answer the open questions</a></li></ul>')
        scene = f'<div class="bridge"><div class="under">{compose.photo_html("visit", "110vw")}</div>{BRIDGE}</div>'
    else:
        kind = "source" if page_path.startswith("sources/") else "report"
        status = '<p><strong>Working material.</strong> Evidence behind the brand voice guidelines. Confidential.</p>'
        if page_path == "background":
            status = '<p><strong>Working material.</strong> How the guidelines were made, and how sure we are of each part.</p>'
        scene = f'<div class="bridge">{BRIDGE}</div>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(title)} · Puente</title>
<link href="https://fonts.googleapis.com/css2?family=Roboto:ital,wdth,wght@0,75..100,400..900;1,75..100,400..900&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body class="page-{kind}"{moved}>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><symbol id="logo" viewBox="0 0 398.4 265.7">{LOGO}</symbol>
<symbol id="link" viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.7 0l3.6-3.6a4 4 0 0 0-5.7-5.7L12 6.3M14 10a4 4 0 0 0-5.7 0l-3.6 3.6a4 4 0 0 0 5.7 5.7l1.6-1.6" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></symbol></svg>
<a class="skip" href="#content">Skip to content</a>
<header class="topbar">
  <a class="logo" href="{rel(page_path, "")}"><svg role="img" aria-label="Puente brand voice guidelines"><use href="#logo"/></svg></a>
  <nav aria-label="Pages"><ul>{main_nav}<li><details class="menu"><summary{in_sources}>Sources</summary><ul>{source_nav}</ul></details></li><li class="quick"><a href="{check_word}">Check a word</a></li></ul></nav>
</header>
<div class="hero" role="region" aria-label="{html.escape(title)}">
  <div class="hero-text"><h1>{html.escape(title)}</h1><div class="status">{status}</div></div>
  {scene}
</div>
<div class="layout">
  <nav class="toc" aria-label="On this page">
    <a class="toc-quick" href="{check_word}">Check a word</a>
    <details open><summary><span class="toc-title">On this page</span><span class="toc-now"></span></summary>
    <div class="toc-body">{find}<ol class="toc-list">{toc_html}</ol>
    <div class="toc-pages"><span>Other pages</span><ul>{main_nav}{source_nav}</ul></div></div></details>
  </nav>
  <main id="content" tabindex="-1">
{body}
  </main>
</div>
<footer class="footer">
  <svg role="img" aria-label="Puente Desarrollo Internacional"><use href="#logo"/></svg>
  <p>Confidential draft, updated {UPDATED}. <button type="button" data-lock>Lock this site</button></p>
</footer>
<p class="said" role="status"></p>
{extra}
<script>{JS}</script>
</body>
</html>
"""


def check_links(pages):
    """Stops on a repeated id, or a link to a heading that isn't there."""
    ids, soups = {}, {}
    for path, markup in pages.items():
        soups[path] = BeautifulSoup(markup, "html.parser")
        ids[path] = Counter(n["id"] for n in soups[path].select("[id]"))
        twice = [i for i, n in ids[path].items() if n > 1]
        if twice:
            sys.exit(f"{path or 'guidelines'}: ids used more than once: {twice}")
    for path, soup in soups.items():
        for a in soup.select("a[href]"):
            if re.match(r"[a-z]+:", a["href"]):
                continue
            to, _, anchor = a["href"].partition("#")
            target = posixpath.normpath(posixpath.join(path, to)) if to else path
            target = "" if target == "." else target
            if target not in ids or (anchor and anchor not in ids[target]):
                sys.exit(f"{path or 'guidelines'}: broken link {a['href']}")


# Everything is rendered and checked first, so a failed build leaves nothing half written.
pages = {path: render(path, title, (SRC / src).read_text(encoding="utf-8")) for path, title, _, src in PAGES}
check_links(pages)
for path, markup in pages.items():
    out = OUT / path / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markup, encoding="utf-8")
    print(f"rendered {path or '(guidelines)'}: {out.stat().st_size:,} bytes")
