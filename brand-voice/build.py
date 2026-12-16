"""Build brand-voice/index.html from brand-voice/guidelines.md.

Usage: pip install markdown-it-py mdit-py-plugins && python3 brand-voice/build.py
(CommonMark, so 2-space nested lists and lists right after a line both work.)
"""
import html
import pathlib
import re

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin

HERE = pathlib.Path(__file__).parent
src = (HERE / "guidelines.md").read_text(encoding="utf-8")

# The page header carries the title and the draft notice, so drop the
# document's own H1 and its opening blockquote.
src = re.sub(r"\A# .*\n+", "", src)
src = re.sub(r"\A(> .*\n)+\n*", "", src)


def slug(text):
    text = re.sub(r"\(Confidence: \w+\)", "", text)
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


md = MarkdownIt("commonmark", {"html": False, "typographer": False}).enable("table")
md.use(anchors_plugin, min_level=2, max_level=4, slug_func=slug)
tokens = md.parse(src)
body = md.renderer.render(tokens, md.options, {})

toc = []
for i, t in enumerate(tokens):
    if t.type == "heading_open" and t.tag == "h2":
        toc.append((t.attrs["id"], tokens[i + 1].content))

# Badges for proposed items and confidence levels.
body = re.sub(r"<(strong|em)><(em|strong)>Proposed</\2></\1>",
              '<span class="badge badge-proposed">Proposed</span>', body)
body = re.sub(r"<(strong|em)><(em|strong)>Proposed:</\2></\1>",
              '<span class="badge badge-proposed">Proposed</span>', body)
body = re.sub(r"<em>Proposed:</em>",
              '<span class="badge badge-proposed">Proposed</span>', body)
body = re.sub(r"<em>\(Proposed\)</em>",
              '<span class="badge badge-proposed">Proposed</span>', body)
body = re.sub(r"\(Confidence: (High|Medium|Low)\)",
              lambda m: f'<span class="chip chip-{m.group(1).lower()}">{m.group(1)} confidence</span>',
              body)
# Tables scroll sideways on small screens.
body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")

toc_items = []
for anchor, name in toc:
    name = re.sub(r"\s*\(Confidence: \w+\)", "", name)
    toc_items.append(f'<li><a href="#{anchor}">{html.escape(name)}</a></li>')

page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Brand voice guidelines (draft) · Puente</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Roboto:ital,wght@0,400;0,500;0,700;0,900;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="style.css">
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header class="masthead">
  <div class="masthead-inner">
    <p class="wordmark" aria-label="Puente">PUENTE</p>
    <h1>Brand voice guidelines</h1>
    <p class="subtitle">The bridge between data and development: how Puente sounds, everywhere.</p>
    <p class="status"><span class="badge badge-draft">Draft for review</span> Not yet adopted. Items marked <span class="badge badge-proposed">Proposed</span> are recommendations, not existing Puente copy. Every quotation comes from a Puente source and has been checked against it.</p>
  </div>
</header>
<div class="layout">
  <nav class="toc" aria-label="Contents">
    <details open>
      <summary>Contents</summary>
      <ol>{''.join(toc_items)}</ol>
    </details>
  </nav>
  <main id="content" class="content">
{body}
  </main>
</div>
<footer class="footer">
  <p>Puente Desarrollo Internacional · Draft generated 2026-12-16 from Puente's website, apps, annual reports, Notion and recent grant and board materials.</p>
</footer>
</body>
</html>
"""
(HERE / "index.html").write_text(page, encoding="utf-8")
print(f"wrote {HERE / 'index.html'} ({len(page):,} bytes, {len(toc_items)} sections)")
