# puente-design

Design and brand material for Puente, published with GitHub Pages.

## `brand-voice/`: brand voice guidelines (draft, password-protected)

https://hopetambala.github.io/puente-design/brand-voice/

The pages in this repo are **encrypted**. The repo holds no readable copy, only AES-256-GCM ciphertext, with the key derived from the site password using PBKDF2-SHA256 at 600,000 iterations. The browser decrypts a page once the password is entered. One unlock lasts for the browser tab, and **Lock** in the footer clears it.

The readable sources live outside this repo, in the private `puente-design-brand-discovery/` folder next to it, along with the password file `puente-design-brand-discovery/.site-password`.

To rebuild after editing the sources:

```bash
pip install markdown-it-py mdit-py-plugins beautifulsoup4
python3 brand-voice/tools/render.py /tmp/bv-plain     # readable pages, written OUTSIDE the repo
node brand-voice/tools/encrypt.mjs /tmp/bv-plain      # encrypts into brand-voice/, self-checks
rm -rf /tmp/bv-plain
```

How the build is split, all in `brand-voice/tools/`:

- `render.py` turns the markdown into pages. It stops if the layout loses any words from the source.
- `compose.py` lays out the guidelines section by section. It expects the current headings, so a new `##` section needs a place in its `GROUPS` list.
- `style.css`, `bridge.css` and `page.js` are the look and the interactions. `logo.svg` is the Puente logo.
- `encrypt.mjs` encrypts the pages and holds the unlock screen.

The photos load from the puente-dr.org Contentful account. If one is deleted there, change it in `PHOTOS` in `compose.py`.

To change the password, edit `puente-design-brand-discovery/.site-password` (or set `BRAND_SITE_PASSWORD`), rebuild and push. The old password stops working.
