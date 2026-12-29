# puente-design

Design and brand material for Puente, published with GitHub Pages.

## `brand-voice/`: brand voice guidelines (draft, password-protected)

https://hopetambala.github.io/puente-design/brand-voice/

The current pages are **encrypted** with AES-256-GCM, with the key derived from the site password using PBKDF2-SHA256 at 600,000 iterations. The browser decrypts a page once the password is entered. One unlock lasts for the browser tab. Ticking **Remember me** keeps the page key (never the password) on that device for 30 days. **Lock this site** in the footer clears both, in every open tab. The saved key can be read by other pages on hopetambala.github.io, so publish only trusted pages there.

The readable sources live outside this repo, in the private `puente-design-brand-discovery/` folder next to it, along with the password file `puente-design-brand-discovery/.site-password`.

To rebuild after editing the sources:

```bash
pip install markdown-it-py mdit-py-plugins beautifulsoup4
# Readable pages are written OUTSIDE the repo, then encrypted into brand-voice/ and checked.
python3 brand-voice/tools/render.py /tmp/bv-plain && node brand-voice/tools/encrypt.mjs /tmp/bv-plain
rm -rf /tmp/bv-plain
```

How the build is split, all in `brand-voice/tools/`:

- `render.py` turns the markdown into pages. It stops if the layout loses any words from the source, if a link goes nowhere, or if a Proposed or Approved mark is written in a way it can't show as a badge. The footer date comes from the **Updated** line in the guidelines.
- `compose.py` lays out the guidelines section by section. It expects the current headings, so a new `##` section needs a place in its `GROUPS` list (or in `BACKGROUND`, for the "About this draft" page). Every row in the tone table needs its own guidance section.
- "Can I say this?" reads its answers from the guide: the terminology tables, the "avoid" examples and the quoted phrases under "What to avoid" and "Don'ts". Edit those and the word check follows. Extra spellings and exceptions are in `word-check.json`, next to the private sources.
- `style.css`, `bridge.css` and `page.js` are the look and the interactions. `logo.svg` is the Puente logo.
- `encrypt.mjs` encrypts the pages and holds the unlock screen. It changes nothing unless every page passes: each must decrypt back exactly, and no six words in a row from the text may be readable. Dropping a page needs `--allow-removed`.

The photos load from the puente-dr.org Contentful account. If one is deleted there, change it in `PHOTOS` in `compose.py`.

To change the password, edit `puente-design-brand-discovery/.site-password` (or set `BRAND_SITE_PASSWORD`), rebuild and push. The old password stops working, and everyone signs in again. An ordinary rebuild keeps readers signed in; add `--new-salt` to sign everyone out without a new password.
