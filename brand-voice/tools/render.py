"""Render the private brand-voice sources to readable HTML pages.

The readable pages are written to a temporary folder OUTSIDE the repo
(argument 1). tools/encrypt.mjs then encrypts them into brand-voice/.
Nothing readable is ever written into this public repo.

Sources default to ../../puente-design-brand-discovery (the workspace folder next to
this repo); set BRAND_SRC to use another folder.

compose.py lays the guidelines out section by section. It only rearranges what
the markdown says: check_words() stops the build if any word goes missing.

Needs: pip install markdown-it-py mdit-py-plugins beautifulsoup4
"""
import html
import os
import pathlib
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

CSS = (HERE / "bridge.css").read_text(encoding="utf-8") + (HERE / "style.css").read_text(encoding="utf-8")
JS = (HERE / "page.js").read_text(encoding="utf-8")
LOGO = re.search(r'<path .*?</path>', (HERE / "logo.svg").read_text(encoding="utf-8"), re.S).group(0).replace(' id="path0"', "")
BRIDGE = '<div class="pillars-row" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div>'


def words(markup):
    text = BeautifulSoup(markup, "html.parser").get_text(" ")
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
    if page_path == "":
        src_text = re.sub(r"\A(> .*\n)+\n*", "", src_text)

    md = MarkdownIt("commonmark", {"html": False, "typographer": True}).enable(["table", "smartquotes"])
    md.use(anchors_plugin, min_level=2, max_level=4, slug_func=slug)
    tokens = md.parse(src_text)
    body = md.renderer.render(tokens, md.options, {})

    badge = '<span class="badge badge-proposed">Proposed</span>'
    body = re.sub(r"<(strong|em)><(em|strong)>Proposed:?</\2></\1>", badge, body)
    body = re.sub(r"<em>\(?Proposed\)?:?</em>", badge, body)
    body = re.sub(r"\(Confidence: (High|Medium|Low)\)",
                  lambda m: f'<span class="chip chip-{m.group(1).lower()}">{m.group(1)} confidence</span>', body)
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")

    plain = body
    body, toc = compose.guidelines(body) if page_path == "" else compose.document(body)
    check_words(page_path or "guidelines", plain, body)

    toc_html = ""
    for group, items in toc:
        links = "".join(f'<li><a href="#{a}">{html.escape(n)}</a></li>' for a, n in items)
        toc_html += (f"<li><span>{html.escape(group)}</span><ol>{links}</ol></li>" if group else links)

    def nav_link(p, label):
        cur = ' aria-current="page"' if p == page_path else ""
        return f'<li><a href="{rel(page_path, p)}"{cur}>{html.escape(label)}</a></li>'
    main_nav = "".join(nav_link(p, label) for p, _, label, _ in PAGES if not p.startswith("sources/"))
    source_nav = "".join(nav_link(p, label) for p, _, label, _ in PAGES if p.startswith("sources/"))
    in_sources = " class=\"here\"" if page_path.startswith("sources/") else ""

    if page_path == "":
        kind = "home"
        status = (f'<p><strong>Draft for review, not yet adopted.</strong> Items marked {badge} are recommendations, '
                  'not existing Puente copy. Every quotation comes from a Puente source and has been checked against it.</p>'
                  '<p><a href="#open-questions-for-team-discussion">See the open questions</a></p>')
        scene = f'<div class="bridge"><div class="under">{compose.photo_html("visit", "110vw")}</div>{BRIDGE}</div>'
    else:
        kind = "report" if page_path == "report" else "source"
        status = '<p><strong>Working material.</strong> Evidence behind the brand voice guidelines. Confidential.</p>'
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
<body class="page-{kind}">
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><symbol id="logo" viewBox="0 0 398.4 265.7">{LOGO}</symbol></svg>
<a class="skip" href="#content">Skip to content</a>
<header class="hero">
  <div class="topbar">
    <a class="logo" href="{rel(page_path, "")}"><svg role="img" aria-label="Puente brand voice guidelines"><use href="#logo"/></svg></a>
    <nav aria-label="Pages"><ul>{main_nav}<li><details class="menu"><summary{in_sources}>Sources</summary><ul>{source_nav}</ul></details></li></ul></nav>
  </div>
  <div class="hero-text"><h1>{html.escape(title)}</h1><div class="status">{status}</div></div>
  {scene}
</header>
<div class="layout">
  <nav class="toc" aria-label="On this page">
    <details open><summary>On this page</summary><ol>{toc_html}</ol></details>
  </nav>
  <main id="content">
{body}
  </main>
</div>
<footer class="footer">
  <svg role="img" aria-label="Puente Desarrollo Internacional"><use href="#logo"/></svg>
  <p>Confidential draft, 2026-12-16. <a href="#" data-lock>Lock this site</a></p>
</footer>
<script>{JS}</script>
</body>
</html>
"""


for page_path, title, _, src in PAGES:
    text = (SRC / src).read_text(encoding="utf-8")
    out = OUT / page_path / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(page_path, title, text), encoding="utf-8")
    print(f"rendered {page_path or '(guidelines)'}: {out.stat().st_size:,} bytes")
