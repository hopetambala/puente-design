(function () {
  var $ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  $('[data-lock]')[0].addEventListener('click', function (e) {
    e.preventDefault(); try { sessionStorage.removeItem('puente-bv-key'); } catch (_) {} location.reload();
  });

  // The page is written in after decryption, so a #link has to be followed by hand.
  function jump() {
    if (!location.hash) return;
    var t = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (t) t.scrollIntoView({ behavior: 'instant' });
  }
  setTimeout(jump, 60); window.addEventListener('load', jump);

  // Contents: folded on small screens, and marks the section being read.
  var toc = $('.toc details')[0], small = matchMedia('(max-width: 900px)');
  function fold() { toc.open = !small.matches; }
  fold(); small.addEventListener('change', fold);
  var links = $('.toc a'), targets = links.map(function (a) { return document.getElementById(decodeURIComponent(a.hash.slice(1))); });
  links.forEach(function (a) { a.addEventListener('click', function () { if (small.matches) toc.open = false; }); });
  var queued = false;
  function mark() {
    queued = false;
    var now = -1;
    targets.forEach(function (t, i) { if (t && t.getBoundingClientRect().top < innerHeight * 0.3) now = i; });
    links.forEach(function (a, i) {
      if (i === now) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
    });
  }
  addEventListener('scroll', function () { if (!queued) { queued = true; requestAnimationFrame(mark); } }, { passive: true });
  mark();

  // Sources menu closes on Escape or a click elsewhere.
  var menu = $('.menu')[0];
  document.addEventListener('click', function (e) { if (!menu.contains(e.target)) menu.open = false; });
  menu.addEventListener('keydown', function (e) { if (e.key === 'Escape') { menu.open = false; menu.querySelector('summary').focus(); } });

  $('[data-copy]').forEach(function (b) {
    var was = b.textContent;
    b.addEventListener('click', function () {
      navigator.clipboard.writeText(b.dataset.copy).then(function () { b.textContent = 'Copied'; },
        function () { b.textContent = 'Select the text to copy it'; });
      setTimeout(function () { b.textContent = was; }, 1600);
    });
  });

  // Look up a word across the four terminology tables.
  var box = document.getElementById('lookup');
  if (box) {
    var section = box.closest('section'), status = $('.lookup-status')[0], rows = $('.terms tbody tr', section);
    box.form.addEventListener('submit', function (e) { e.preventDefault(); });
    box.addEventListener('input', function () {
      var q = box.value.trim().toLowerCase(), hits = 0;
      rows.forEach(function (r) {
        var hit = !q || r.textContent.toLowerCase().indexOf(q) > -1;
        r.hidden = !hit; if (hit) hits++;
      });
      $('.sub', section).forEach(function (s) { s.hidden = !!q && !s.querySelector('tbody tr:not([hidden])'); });
      status.textContent = !q ? '' : hits ? hits + (hits === 1 ? ' entry' : ' entries') : 'No entry for that word. Try a shorter part of it.';
    });
  }
})();
