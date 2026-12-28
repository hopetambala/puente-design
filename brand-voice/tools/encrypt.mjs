// Encrypts the readable pages from tools/render.py into brand-voice/ so the
// public repo only ever holds ciphertext. Each page opens with the site password.
//
//   node tools/encrypt.mjs <plain-dir>
//
// Password: env BRAND_SITE_PASSWORD, else the file named by BRAND_SITE_PASSWORD_FILE
// (default ../../puente-design-brand-discovery/.site-password, outside this repo).
//
// Crypto: PBKDF2-SHA256 (600,000 iterations) derives an AES-256-GCM key from the
// password and a random salt (one per build, shared by all pages so one unlock
// opens every page). Each page has its own random IV. A wrong password fails the
// GCM check, so nothing is shown.
import { webcrypto as crypto } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync, readdirSync, statSync, existsSync, rmSync } from "node:fs";
import { join, dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const site = resolve(here, "..");            // brand-voice/
const plainDir = resolve(process.argv[2] || "");
if (!process.argv[2] || !existsSync(plainDir)) throw new Error("Usage: node tools/encrypt.mjs <plain-dir>");
if (plainDir === site || plainDir.startsWith(site + sep)) throw new Error("Plain pages must live outside the repo");

const pwFile = process.env.BRAND_SITE_PASSWORD_FILE || resolve(site, "..", "..", "puente-design-brand-discovery", ".site-password");
const password = (process.env.BRAND_SITE_PASSWORD || readFileSync(pwFile, "utf8")).trim();
if (password.length < 16) throw new Error("Password too short");

const ITER = 600000;
const salt = crypto.getRandomValues(new Uint8Array(16));
const baseKey = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveKey"]);
const key = await crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt, iterations: ITER },
  baseKey, { name: "AES-GCM", length: 256 }, true, ["encrypt", "decrypt"]);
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
    <input id="pw" type="password" autocomplete="current-password" required autofocus>
    <button id="go" type="submit">Open</button>
    <p id="msg" role="status" aria-live="polite"></p>
  </form>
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
  var saved = null; try { saved = sessionStorage.getItem(K); } catch (_) {}
  var card = document.body;
  if (saved && saved.split(".")[0] === P.salt) {
    card.style.visibility = "hidden";
    open(u(saved.split(".")[1])).then(show, function () {
      try { sessionStorage.removeItem(K); } catch (_) {}
      card.style.visibility = "";
    });
  }
  document.getElementById("f").addEventListener("submit", async function (e) {
    e.preventDefault(); go.disabled = true; say("Opening…");
    try {
      var base = await crypto.subtle.importKey("raw", new TextEncoder().encode(document.getElementById("pw").value.trim()), "PBKDF2", false, ["deriveKey"]);
      var k = await crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt: u(P.salt), iterations: P.iter }, base, { name: "AES-GCM", length: 256 }, true, ["decrypt"]);
      var raw = new Uint8Array(await crypto.subtle.exportKey("raw", k));
      var html = await open(raw);
      try { sessionStorage.setItem(K, P.salt + "." + btoa(String.fromCharCode.apply(null, raw))); } catch (_) {}
      show(html);
    } catch (err) { go.disabled = false; say("That password didn't work. Check it and try again.", true); }
  });
})();
</script>
</body>
</html>
`;

// Clear old encrypted pages (every index.html under brand-voice/ except tools/).
const walk = (d) => readdirSync(d).flatMap((n) => {
  const p = join(d, n);
  return statSync(p).isDirectory() ? walk(p) : [p];
});
for (const p of walk(site)) if (p.endsWith("index.html") && !p.includes(`${sep}tools${sep}`)) rmSync(p);

const outputs = [];
for (const src of walk(plainDir).filter((p) => p.endsWith(".html"))) {
  const plain = readFileSync(src, "utf8");
  const title = (plain.match(/<title>(.*?) · Puente<\/title>/) || [, "Brand voice"])[1];
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode(plain)));
  const out = join(site, relative(plainDir, src));
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, shell({ v: 1, iter: ITER, salt: b64(salt), iv: b64(iv), ct: b64(ct) }, title));
  outputs.push([out, plain]);
}

// Self-check: no readable body text in any output, and each page decrypts back exactly.
const probes = ["Evidence-led", "community health workers", "Edmonds", "brand-discovery", "Creole"];
for (const [out, plain] of outputs) {
  const html = readFileSync(out, "utf8");
  for (const w of probes) if (html.includes(w)) throw new Error(`Readable text "${w}" found in ${out}`);
  const P = JSON.parse(html.match(/var P = (\{.*?\}), K/)[1]);
  const back = new TextDecoder().decode(await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: Buffer.from(P.iv, "base64") }, key, Buffer.from(P.ct, "base64")));
  if (back !== plain) throw new Error(`Round trip failed for ${out}`);
}
console.log(`encrypted ${outputs.length} pages; self-check passed`);
