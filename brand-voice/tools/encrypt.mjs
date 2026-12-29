// Encrypts the readable pages from tools/render.py into brand-voice/ so the
// public repo only ever holds ciphertext. Each page opens with the site password.
//
//   node tools/encrypt.mjs <plain-dir> [--new-salt] [--allow-removed]
//
//   --new-salt       signs every reader out without changing the password
//   --allow-removed  lets a page that is on the site now disappear from it
//
// Password: env BRAND_SITE_PASSWORD, else the file named by BRAND_SITE_PASSWORD_FILE
// (default ../../puente-design-brand-discovery/.site-password, outside this repo).
//
// Crypto: PBKDF2-SHA256 (600,000 iterations) derives an AES-256-GCM key from the
// password and a random salt (shared by all pages so one unlock opens every page).
// The salt is kept while the password stays the same, so an update doesn't sign
// readers out; a new password gets a new salt. Each page has its own random IV on
// every build. A wrong password fails the GCM check, so nothing is shown.
import { webcrypto as crypto } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync, readdirSync, statSync, existsSync, rmSync } from "node:fs";
import { join, dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const site = resolve(here, "..");            // brand-voice/
const flags = process.argv.slice(2).filter((a) => a.startsWith("--")), args = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const plainDir = resolve(args[0] || "");
if (!args[0] || !existsSync(plainDir)) throw new Error("Usage: node tools/encrypt.mjs <plain-dir>");
if (plainDir === site || plainDir.startsWith(site + sep)) throw new Error("Plain pages must live outside the repo");

const pwFile = process.env.BRAND_SITE_PASSWORD_FILE || resolve(site, "..", "..", "puente-design-brand-discovery", ".site-password");
const password = (process.env.BRAND_SITE_PASSWORD || readFileSync(pwFile, "utf8")).trim();
if (password.length < 16) throw new Error("Password too short");

const ITER = 600000;
const derive = async (salt) => crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt, iterations: ITER },
  await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveKey"]),
  { name: "AES-GCM", length: 256 }, true, ["encrypt", "decrypt"]);
const readPayload = (html) => JSON.parse(html.match(/var P = (\{.*?\}), K/)[1]);
const unb64 = (s) => Buffer.from(s, "base64");

async function currentKey() {
  try {
    const P = readPayload(readFileSync(join(site, "index.html"), "utf8"));
    if (P.iter !== ITER) return null;
    const salt = new Uint8Array(unb64(P.salt)), key = await derive(salt);
    await crypto.subtle.decrypt({ name: "AES-GCM", iv: unb64(P.iv) }, key, unb64(P.ct));
    return { salt, key };
  } catch { return null; }        // no earlier build, or the password has changed
}
const kept = flags.includes("--new-salt") ? null : await currentKey();
const salt = kept?.salt ?? crypto.getRandomValues(new Uint8Array(16));
const key = kept?.key ?? await derive(salt);
console.log(kept ? "same password: readers stay signed in" : "new salt: readers sign in again");
const b64 = (u) => Buffer.from(u).toString("base64");

// The unlock screen uses the same bridge and logo as the pages behind it.
const bridgeCss = readFileSync(join(here, "bridge.css"), "utf8");
const logoPath = readFileSync(join(here, "logo.svg"), "utf8").match(/<path [\s\S]*?<\/path>/)[0].replace(' id="path0"', "");

const shell = (payload, title) => `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>${title} · Puente</title>
<link href="https://fonts.googleapis.com/css2?family=Roboto:wdth,wght@75..100,400..900&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; }
  body { margin: 0; min-height: 100vh; min-height: 100dvh; display: flex; flex-direction: column; background: #ffe680; color: #161616;
         font: 400 1.0625rem/1.5 Roboto, Arial, sans-serif; }
  main { flex: 1; display: grid; grid-template-columns: minmax(0, 1fr) minmax(17rem, 24rem); gap: 2rem clamp(1.5rem, 5vw, 5rem); align-items: end;
         padding: clamp(1.25rem, 4.5vw, 4.5rem); }
  .logo { grid-column: 1 / -1; align-self: start; width: 6.75rem; height: 4.5rem; }
  h1 { margin: 0; font-size: clamp(3rem, 8.4vw, 8rem); line-height: .86; letter-spacing: -.025em; font-weight: 900; font-stretch: 75%; text-wrap: balance; }
  p { margin: 0 0 1.25rem; }
  label { display: block; font-weight: 700; margin-bottom: .35rem; }
  input { width: 100%; font: inherit; font-size: 1.15rem; padding: .7rem .85rem; border: 3px solid #161616; border-radius: 0; background: #fff; color: #161616; }
  input:focus-visible, button:focus-visible { outline: 3px solid #0a46b6; outline-offset: 3px; }
  button { margin-top: .75rem; width: 100%; font: inherit; font-weight: 700; padding: .85rem; border: 0; background: #161616; color: #fff; cursor: pointer; }
  button:hover { background: #0a46b6; }
  .field { position: relative; }
  .field input { padding-right: 5rem; }
  .field button { position: absolute; right: 3px; top: 3px; bottom: 3px; width: auto; margin: 0; padding: 0 1rem; background: #fff; color: #161616; text-decoration: underline; text-underline-offset: .15em; }
  .field button:hover { background: #fff; color: #0a46b6; }
  .remember { display: flex; gap: .6rem; align-items: center; font-weight: 400; margin: .75rem 0 0; padding: .25rem 0; }
  .remember input { width: 1.25rem; height: 1.25rem; flex: none; margin: 0; padding: 0; accent-color: #161616; }
  .help { margin: .5rem 0 0; }
  a { color: inherit; font-weight: 700; text-underline-offset: .15em; }
  a:focus-visible { outline: 3px solid #0a46b6; outline-offset: 3px; }
  button[disabled] { opacity: .7; cursor: wait; }
  #msg { margin: .75rem 0 0; min-height: 1.5em; }
  #msg.err { color: #8f1208; font-weight: 700; }
  ${bridgeCss}
  .bridge { --bridge-h: clamp(6rem, 22vw, 20rem); flex: none; }
  @media (max-width: 760px) { main { grid-template-columns: minmax(0, 1fr); align-content: start; } }
</style>
</head>
<body>
<main>
  <svg class="logo" viewBox="0 0 398.4 265.7" role="img" aria-label="Puente Desarrollo Internacional">${logoPath}</svg>
  <h1>${title}</h1>
  <div>
  <p>Confidential draft for review. Enter the password you were given.</p>
  <form id="f">
    <label for="pw">Password</label>
    <div class="field"><input id="pw" type="password" autocomplete="current-password" autocapitalize="none" spellcheck="false" aria-describedby="msg" required autofocus>
    <button id="see" type="button" aria-label="Show password">Show</button></div>
    <label class="remember"><input id="keep" type="checkbox"> Remember me on this device for 30 days</label>
    <button id="go" type="submit">Open</button>
    <p id="msg" role="status" aria-live="polite"></p>
  </form>
  <p class="help">Need the password? Email <a href="mailto:info@puente-dr.org?subject=Brand%20voice%20guidelines%20password">info@puente-dr.org</a>.</p>
  </div>
</main>
<div class="bridge"><div class="pillars-row" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div></div>
<script>
(function () {
  var P = ${JSON.stringify(payload)}, K = "puente-bv-key";
  var u = function (s) { return Uint8Array.from(atob(s), function (c) { return c.charCodeAt(0); }); };
  var msg = document.getElementById("msg"), go = document.getElementById("go");
  function say(t, err) { msg.textContent = t; msg.className = err ? "err" : ""; }
  function show(html) {
    function go() { document.open(); document.write(html); document.close(); }
    if (document.readyState === "complete") go(); else window.addEventListener("load", go);
  }
  async function open(rawKey) {
    var key = await crypto.subtle.importKey("raw", rawKey, { name: "AES-GCM" }, false, ["decrypt"]);
    return new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: u(P.iv) }, key, u(P.ct)));
  }
  if (!window.crypto || !crypto.subtle) { say("This browser can't open the page. Try a current Chrome, Safari, Edge or Firefox.", true); return; }
  function forget() { try { sessionStorage.removeItem(K); } catch (_) {} try { localStorage.removeItem(K); } catch (_) {} }
  var saved = null;
  try { saved = sessionStorage.getItem(K); } catch (_) {}
  // Only there if the reader ticked "Remember me". It holds the page key, never the password.
  if (!saved) try {
    var kept = JSON.parse(localStorage.getItem(K));
    if (kept && kept.until > Date.now()) saved = kept.key; else localStorage.removeItem(K);
  } catch (_) {}
  var pw = document.getElementById("pw"), see = document.getElementById("see");
  see.addEventListener("click", function () {
    var hidden = pw.type === "password";
    pw.type = hidden ? "text" : "password";
    see.textContent = hidden ? "Hide" : "Show";
    see.setAttribute("aria-label", hidden ? "Hide password" : "Show password");
  });
  pw.addEventListener("input", function () { pw.removeAttribute("aria-invalid"); });
  var card = document.body;
  if (saved && saved.split(".")[0] === P.salt) {
    card.style.visibility = "hidden";
    open(u(saved.split(".")[1])).then(show, function () {
      forget();
      card.style.visibility = "";
    });
  }
  document.getElementById("f").addEventListener("submit", async function (e) {
    e.preventDefault(); go.disabled = true; say("Opening…");
    try {
      var base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw.value.trim()), "PBKDF2", false, ["deriveKey"]);
      var k = await crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt: u(P.salt), iterations: P.iter }, base, { name: "AES-GCM", length: 256 }, true, ["decrypt"]);
      var raw = new Uint8Array(await crypto.subtle.exportKey("raw", k));
      var html = await open(raw);
      var token = P.salt + "." + btoa(String.fromCharCode.apply(null, raw));
      try { sessionStorage.setItem(K, token); } catch (_) {}
      if (document.getElementById("keep").checked)
        try { localStorage.setItem(K, JSON.stringify({ key: token, until: Date.now() + 30 * 864e5 })); } catch (_) {}
      show(html);
    } catch (err) {
      go.disabled = false; say("That password didn't work. Check it and try again.", true);
      pw.setAttribute("aria-invalid", "true"); pw.focus(); pw.select();
    }
  });
})();
</script>
</body>
</html>
`;

const walk = (d) => readdirSync(d).flatMap((n) => {
  const p = join(d, n);
  return statSync(p).isDirectory() ? walk(p) : [p];
});
const pagesIn = (d) => walk(d).filter((p) => p.endsWith("index.html") && !relative(d, p).startsWith("tools" + sep)).map((p) => relative(d, p));

// Every page is encrypted and checked in memory. The site's files change only once all of that has passed.
const names = pagesIn(plainDir), current = pagesIn(site);
if (!names.includes("index.html")) throw new Error(`No index.html in ${plainDir}. Nothing was changed.`);
const gone = current.filter((n) => !names.includes(n));
if (gone.length && !flags.includes("--allow-removed")) throw new Error(`These pages are on the site but not in this build: ${gone.join(", ")}. Nothing was changed. Use --allow-removed if that is meant.`);

// Every run of six words from a page's text. None may show up in what gets published.
const entity = { amp: "&", lt: "<", gt: ">", quot: '"' };
const text = (s) => s.replace(/<(script|style)\b[\s\S]*?<\/\1>/g, " ").replace(/<[^>]+>/g, " ").replace(/&(amp|lt|gt|quot);/g, (_, e) => entity[e]);
const runs = (s) => {
  const w = s.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [], out = new Set();
  for (let i = 0; i + 6 <= w.length; i++) out.add(w.slice(i, i + 6).join(" "));
  return out;
};
const outputs = [];
for (const name of names) {
  const plain = readFileSync(join(plainDir, name), "utf8");
  const title = (plain.match(/<title>(.*?) · Puente<\/title>/) || [, "Brand voice"])[1];
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode(plain)));
  outputs.push({ name, title, plain, html: shell({ v: 1, iter: ITER, salt: b64(salt), iv: b64(iv), ct: b64(ct) }, title) });
}
const secret = new Set();
for (const { name, plain } of outputs) {
  const found = runs(text((plain.match(/<main id="content"[^>]*>([\s\S]*)<\/main>/) || [, ""])[1]));
  if (!found.size) throw new Error(`No text found in ${name} to check against`);
  for (const r of found) secret.add(r);
}
for (const { title } of outputs) for (const r of runs(text(title))) secret.delete(r);       // titles are shown on purpose
for (const { name, plain, html } of outputs) {
  const P = readPayload(html);
  const back = new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: unb64(P.iv) }, key, unb64(P.ct)));
  if (back !== plain) throw new Error(`Round trip failed for ${name}`);
  const open = html.replace(P.ct, " ");
  for (const r of [...runs(open), ...runs(text(open))]) if (secret.has(r)) throw new Error(`Readable text "${r}" would be published in ${name}`);
}

for (const { name, html } of outputs) {
  mkdirSync(dirname(join(site, name)), { recursive: true });
  writeFileSync(join(site, name), html);
}
for (const name of gone) rmSync(join(site, name));
console.log(`encrypted ${outputs.length} pages; self-check passed (${secret.size.toLocaleString("en")} phrases checked)`);
