"""Render the private brand-voice sources to readable HTML pages.

The readable pages are written to a temporary folder OUTSIDE the repo
(argument 1). tools/encrypt.mjs then encrypts them into brand-voice/.
Nothing readable is ever written into this public repo.

Sources default to ../../puente-design-brand-discovery (the workspace folder next to
this repo); set BRAND_SRC to use another folder.

Needs: pip install markdown-it-py mdit-py-plugins
"""
import html
import os
import pathlib
import re
import sys

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin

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

CSS = (HERE / "style.css").read_text(encoding="utf-8")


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

    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    md.use(anchors_plugin, min_level=2, max_level=4, slug_func=slug)
    tokens = md.parse(src_text)
    body = md.renderer.render(tokens, md.options, {})

    badge = '<span class="badge badge-proposed">Proposed</span>'
    body = re.sub(r"<(strong|em)><(em|strong)>Proposed:?</\2></\1>", badge, body)
    body = re.sub(r"<em>\(?Proposed\)?:?</em>", badge, body)
    body = re.sub(r"\(Confidence: (High|Medium|Low)\)",
                  lambda m: f'<span class="chip chip-{m.group(1).lower()}">{m.group(1)} confidence</span>', body)
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")

    toc = [(t.attrs["id"], tokens[i + 1].content) for i, t in enumerate(tokens)
           if t.type == "heading_open" and t.tag == "h2"]
    toc_html = "".join(
        f'<li><a href="#{a}">{html.escape(re.sub(r"\s*\(Confidence: \w+\)", "", n))}</a></li>' for a, n in toc)

    nav = []
    for p, _, label, _ in PAGES:
        cur = ' aria-current="page"' if p == page_path else ""
        cls = ' class="nav-source"' if p.startswith("sources/") else ""
        nav.append(f'<li{cls}><a href="{rel(page_path, p)}"{cur}>{html.escape(label)}</a></li>')

    status = ""
    if page_path == "":
        status = ('<p class="status"><span class="badge badge-draft">Draft for review</span> Not yet adopted. '
                  f'Items marked {badge} are recommendations, not existing Puente copy. Every quotation comes from '
                  'a Puente source and has been checked against it. The source inventories are linked above.</p>')
    else:
        status = '<p class="status"><span class="badge badge-draft">Working material</span> Evidence behind the brand voice guidelines. Confidential.</p>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(title)} · Puente</title>
<link href="https://fonts.googleapis.com/css2?family=Roboto:ital,wght@0,400;0,500;0,700;0,900;1,400&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header class="masthead">
  <div class="masthead-inner">
    <p class="wordmark" aria-label="Puente">PUENTE</p>
    <h1>{html.escape(title)}</h1>
    <nav class="site-nav" aria-label="Pages"><ul>{''.join(nav)}</ul></nav>
    {status}
  </div>
</header>
<div class="layout">
  <nav class="toc" aria-label="On this page">
    <details open><summary>On this page</summary><ol>{toc_html}</ol></details>
  </nav>
  <main id="content" class="content">
{body}
  </main>
</div>
<footer class="footer"><p>Puente Desarrollo Internacional · Confidential draft, 2026-12-16 · <a href="#" data-lock>Lock</a></p></footer>
<script>
document.querySelector('[data-lock]').addEventListener('click', function (e) {{
  e.preventDefault(); try {{ sessionStorage.removeItem('puente-bv-key'); }} catch (_) {{}} location.reload();
}});
function jump() {{ if (!location.hash) return; var t = document.getElementById(decodeURIComponent(location.hash.slice(1))); if (t) t.scrollIntoView({{behavior: "instant"}}); }}
setTimeout(jump, 60); window.addEventListener('load', jump);
</script>
</body>
</html>
"""


for page_path, title, _, src in PAGES:
    text = (SRC / src).read_text(encoding="utf-8")
    out = OUT / page_path / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(page_path, title, text), encoding="utf-8")
    print(f"rendered {page_path or '(guidelines)'}: {out.stat().st_size:,} bytes")
