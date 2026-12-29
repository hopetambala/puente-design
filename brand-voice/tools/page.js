(function () {
  var $ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var byId = function (id) { return document.getElementById(id); };
  var make = function (tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  };
  var wait = function (fn, ms) {
    var t, later = function () { clearTimeout(t); t = setTimeout(fn, ms); };
    later.cancel = function () { clearTimeout(t); };
    return later;
  };
  var say = function (t) { var s = $('.said')[0]; s.textContent = ''; setTimeout(function () { s.textContent = t; }, 50); };

  // Lock forgets the key here and in every other open tab of this site.
  var KEY = 'puente-bv-key', LOCK = 'puente-bv-lock', PLACE = 'puente-bv-place:' + location.pathname;
  function lock() {
    try { Object.keys(sessionStorage).forEach(function (k) { if (k.indexOf('puente-bv') === 0) sessionStorage.removeItem(k); }); } catch (_) {}
    try { localStorage.removeItem(KEY); } catch (_) {}
    locked = true;
  }
  var locked = false;
  $('[data-lock]')[0].addEventListener('click', function () {
    lock();
    try { localStorage.setItem(LOCK, String(Date.now())); localStorage.removeItem(LOCK); } catch (_) {}
    location.reload();
  });
  addEventListener('storage', function (e) { if (e.key === LOCK && e.newValue !== null) { lock(); location.reload(); } });

  function hashId() { try { return decodeURIComponent(location.hash.slice(1)); } catch (_) { return ''; } }
  function moved(id) {
    if ((document.body.dataset.moved || '').split(' ').indexOf(id) < 0) return false;
    location.replace('background/#' + id);
    return true;
  }
  // The page is written in after decryption, so a #link has to be followed by hand.
  function jump() {
    var id = hashId(), t = id && byId(id);
    if (!id) return;
    if (!t) return moved(id);
    if (id === 'lookup') return toLookup('instant');
    t.scrollIntoView({ behavior: 'instant' });
  }
  addEventListener('hashchange', function () { var id = hashId(); if (id && !byId(id)) moved(id); });
  // For the same reason, Back and reload may need help returning to the reader's place.
  var nav = (performance.getEntriesByType('navigation')[0] || {}).type, place = null;
  try { if (nav === 'reload' || nav === 'back_forward') place = sessionStorage.getItem(PLACE); } catch (_) {}
  addEventListener('pagehide', function () { if (!locked) try { sessionStorage.setItem(PLACE, String(Math.round(scrollY))); } catch (_) {} });
  function arrive() {
    if (place === null) return jump();
    if (Math.abs(scrollY - place) > 2) scrollTo({ top: +place, behavior: 'instant' });
  }
  setTimeout(arrive, 60); window.addEventListener('load', arrive);

  // Contents: folded on small screens. Marks the section being read and opens its parts.
  var toc = $('.toc')[0], fold = $('.toc > details')[0], small = matchMedia('(max-width: 900px)');
  function refold() { fold.open = !small.matches; }
  refold(); small.addEventListener('change', refold);
  var links = $('.toc-list a'), now = $('.toc-now')[0], last = null;
  var targets = links.map(function (a) { return byId(decodeURIComponent(a.hash.slice(1))); });
  $('.toc a').forEach(function (a) { a.addEventListener('click', function () { if (small.matches) fold.open = false; }); });
  fold.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && small.matches) { fold.open = false; fold.querySelector('summary').focus(); }
  });
  // Tabbing out of the drawer closes it, so it can't cover what has focus.
  toc.addEventListener('focusout', function (e) {
    if (!small.matches || !fold.open || !e.relatedTarget || toc.contains(e.relatedTarget)) return;
    fold.open = false;
    e.relatedTarget.scrollIntoView({ block: 'nearest', behavior: 'instant' });
  });
  function mark() {
    var cur = null;
    targets.forEach(function (t, i) { if (t && t.getBoundingClientRect().top < innerHeight * 0.3) cur = links[i]; });
    if (cur === last) return;
    if (last) last.removeAttribute('aria-current');
    $('.toc-list li.open').forEach(function (li) { li.classList.remove('open'); });
    last = cur;
    now.textContent = cur ? cur.textContent : '';
    if (!cur) return;
    cur.setAttribute('aria-current', 'true');
    for (var li = cur.closest('li'); li; li = li.parentElement.closest('li')) li.classList.add('open');
    if (!small.matches) {
      var a = cur.getBoundingClientRect(), b = toc.getBoundingClientRect();
      if (a.top < b.top + 40 || a.bottom > b.bottom - 40) toc.scrollTop += a.top - b.top - b.height / 3;
    }
  }
  var queued = false;
  addEventListener('scroll', function () {
    if (!queued) { queued = true; requestAnimationFrame(function () { queued = false; mark(); }); }
  }, { passive: true });
  mark();

  // Sources menu closes on Escape, a click elsewhere, or when focus moves on.
  var menu = $('.menu')[0];
  document.addEventListener('click', function (e) { if (!menu.contains(e.target)) menu.open = false; });
  menu.addEventListener('keydown', function (e) { if (e.key === 'Escape') { menu.open = false; menu.querySelector('summary').focus(); } });

  menu.addEventListener('focusout', function (e) { if (e.relatedTarget && !menu.contains(e.relatedTarget)) menu.open = false; });

  // Boxes that scroll can be reached and scrolled with the keyboard, and say what they are.
  function boxes() {
    var head = '';
    $('main h2, main h3, main h4, main pre, main .table-wrap').forEach(function (n) {
      if (/^H/.test(n.tagName)) { head = (n.querySelector('span[id^="name-"]') || n).textContent.trim(); return; }
      var css = getComputedStyle(n);
      var scrolls = (n.scrollHeight > n.clientHeight + 1 && css.overflowY !== 'visible') || (n.scrollWidth > n.clientWidth + 1 && css.overflowX !== 'visible');
      if (!scrolls) { ['tabindex', 'role', 'aria-label'].forEach(function (a) { n.removeAttribute(a); }); return; }
      n.tabIndex = 0;
      n.setAttribute('role', 'group');
      n.setAttribute('aria-label', head + (n.tagName === 'PRE' ? ', text' : ', table'));
    });
  }
  addEventListener('load', boxes); addEventListener('resize', wait(boxes, 200)); setTimeout(boxes, 80);

  function copy(text, done, fail) {
    if (!navigator.clipboard) return fail();
    navigator.clipboard.writeText(text).then(done, fail);
  }
  $('[data-copy]').forEach(function (b) {
    var was = b.textContent, back;
    function show(t) { b.textContent = t; say(t); clearTimeout(back); back = setTimeout(function () { b.textContent = was; }, 2200); }
    b.addEventListener('click', function () {
      copy(b.dataset.copy, function () { show(b.dataset.copied || 'Copied'); }, function () { show('Select the text to copy it'); });
    });
  });

  // Every heading with an address can hand out a link to itself.
  $('main h2, main h3, main h4').forEach(function (h) {
    var holder = h.id ? h : h.closest(h.tagName === 'H2' ? 'section[id]' : 'li[id]');
    if (!holder) return;
    var name = make('span');
    while (h.firstChild) name.appendChild(h.firstChild);
    name.id = 'name-' + holder.id;
    var b = make('button', 'link-to');
    b.type = 'button';
    b.setAttribute('aria-label', 'Copy link to ' + name.textContent.trim());
    b.innerHTML = '<svg aria-hidden="true"><use href="#link"/></svg><span></span>';
    b.addEventListener('click', function () {
      var url = location.href.split('#')[0] + '#' + holder.id, tip = b.querySelector('span');
      function show(t) { tip.textContent = t; say(t); setTimeout(function () { tip.textContent = ''; }, 1800); }
      copy(url, function () { show('Link copied'); }, function () { location.hash = holder.id; show('Copy it from the address bar'); });
    });
    h.setAttribute('aria-labelledby', name.id);
    h.append(name, '\u00a0', b);
  });

  addEventListener('beforeprint', function () { $('main details').forEach(function (d) { d.open = true; }); });

  // ---- Can I say this? ----
  // Words are compared by their stem, so beneficiary finds beneficiaries and empowerment finds empower.
  var ADDRESS = /\S+@\S+|(https?:\/\/)?[\w-]+(\.[\w-]+)*\.(org|com|net)\b\S*/gi;
  // Words whose stem would collide with another word.
  var STEM = { mission: 'mission', missions: 'mission', plane: 'plane', planes: 'plane', formed: 'formed', forming: 'forming',
    recorded: 'recorded', recording: 'recording', recordings: 'recording' };
  var LINKING = /^(the|an?|and|or|of|in|on|at|to|for|by|with|from|as|our|your|we|us|you|i|it|its|this|that|these|their|they|them|is|are|was|were|be|been|has|have|had|not|&)$/;
  function tidy(s) {
    return s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’‘]/g, "'").replace(/\bm & e\b/g, 'm&e')
      .replace(/'s\b/g, '').replace(/[^a-z0-9&']+/g, ' ').replace(/(^|\s)'+|'+(?=\s|$)/g, ' ').replace(/ +/g, ' ').trim();
  }
  // As written, with every kind of dash and quote made the same.
  function literal(s) {
    return s.replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/\s*[-‐‑‒–—]\s*/g, '-').replace(/\s+/g, ' ').trim();
  }
  function stem(w) {
    if (STEM.hasOwnProperty(w)) return STEM[w];
    if (w.length < 4) return w;
    w = w.replace(/(ies|y)$/, 'i');
    for (var i = 0; i < 2; i++) {
      var cut = w.replace(/(ments?|ings?|ions?|ful|ed|ly|es|e|[^s]s)$/, function (m) { return /^[^s]s$/.test(m) ? m[0] : ''; });
      if (cut.length < 4) break;
      w = cut;
    }
    return w;
  }
  function toks(s) {
    var words = tidy(s).split(' ').filter(Boolean);
    while (words.length > 1 && /^(the|a|an)$/.test(words[0])) words.shift();
    return words.map(function (w) { return { w: w, s: stem(w) }; });
  }
  // Where needle sits inside hay as a run of words, or -1. prefix lets the last word be unfinished.
  function at(hay, needle, prefix, start) {
    if (!needle.length) return -1;
    for (var i = start || 0; i + needle.length <= hay.length; i++) {
      for (var j = 0; j < needle.length; j++) {
        var h = hay[i + j], n = needle[j];
        if (h.s === n.s || (prefix && j === needle.length - 1 && n.w.length > 2 && h.w.indexOf(n.w) === 0)) continue;
        break;
      }
      if (j === needle.length) return i;
    }
    return -1;
  }
  function brief(s) { return s.length > 60 ? s.slice(0, 57).trim() + '…' : s; }

  var box = byId('lookup');
  function toLookup(behavior) {
    byId('lookup-form').scrollIntoView({ behavior: behavior || 'auto' });    // auto follows the reader's motion setting
    box.focus({ preventScroll: true });
  }
  if (box) {
    $('a[href="#lookup"]').forEach(function (a) {
      a.addEventListener('click', function (e) { e.preventDefault(); history.pushState(null, '', '#lookup'); toLookup(); });
    });
    var index = JSON.parse(byId('lookup-index').textContent), entries = index.entries;
    var approved = {};
    entries.forEach(function (e) {
      if (e.kind === 'use') e.say.forEach(function (s) { approved[tidy(s)] = 1; });
      e.toks = e.say.map(toks);
      e.pairs = (e.near || []).map(function (p) { return p.map(toks); });
    });
    // The guide's text, by the nearest heading that can be linked to.
    var places = [], seen = new Map();
    $('main p, main li, main td, main dd, main h5').forEach(function (n) {
      if (n.closest('.start')) return;
      var c = n.closest('.attr, .context, .questions > li, .swaps > li, .sub, section');
      var spot = seen.get(c);
      if (!spot) {
        var h = c.querySelector('h2, h3, h4'), id = c.id || (h && h.id), name = h ? byId('name-' + id) || h : null;
        if (c.matches('.swaps > li')) name = { textContent: 'Language to Avoid #' + c.id.replace('avoid-', '') };
        if (!id || !name) return;
        spot = { id: id, name: name.textContent.trim(), text: h ? [{ n: h, t: toks(name.textContent) }] : [] };
        seen.set(c, spot); places.push(spot);
      }
      spot.text.push({ n: n, t: toks(n.textContent) });
    });
    function holding(p, q) { return p.text.filter(function (x) { return at(x.t, q) > -1; }).map(function (x) { return x.n; }); }

    // Does this spelling count here? Some only do as written, in capitals, or without their explanation.
    function counts(e, s, pos, q, raw, written) {
      var whole = e.toks[e.say.indexOf(s)].length === q.length, as = literal(s);
      if (index['case'].indexOf(s) > -1 && !whole && !new RegExp('\\b' + s + '\\b').test(raw)) return false;
      if (e.kind === 'use') return true;
      if (e.unless && e.unless[s] && at(q, toks(e.unless[s])) > -1) return false;
      // "Puente-Collect" and "Success!" are only wrong as written, not as plain words.
      if ((/!/.test(s) || approved[tidy(s)]) && written.indexOf(as.toLowerCase()) < 0) return false;
      // "plans" and "prices" in a sentence are only about pricing when money is involved.
      if (e.kind === 'rule' && q.length > 3) {
        if (/^plan(s|ned)?$/.test(q[pos].w)) return /[$€£]|\bpric|\btiers?\b|subscri|per month/i.test(raw);
        if (/^price[sd]?$/.test(q[pos].w)) return /[$€£]|\btiers?\b|\bplans?\b|subscri|per month|software|\bmanage\b|\bcollect\b/i.test(raw);
      }
      return true;
    }

    function check(raw) {
      raw = raw.replace(ADDRESS, ' ').trim();
      if (/^!+$/.test(raw)) raw = 'exclamation mark';
      var q = toks(raw), written = literal(raw).toLowerCase(), direct = [], partial = [], covered = {};
      function cover(from, to) { for (var i = from; i < to; i++) covered[i] = 1; }
      entries.forEach(function (e) {
        var best = null;
        e.say.forEach(function (s, i) {
          var t = e.toks[i];
          for (var pos = at(q, t); pos > -1; pos = at(q, t, false, pos + 1)) {
            if (!counts(e, s, pos, q, raw, written)) { if (e.unless && e.unless[s]) cover(pos, pos + t.length); continue; }
            cover(pos, pos + t.length);
            var hit = { e: e, s: s, from: pos, to: pos + t.length, all: t.length === q.length, literal: written.indexOf(literal(s).toLowerCase()) > -1 };
            if (!best || best.part || t.length > best.to - best.from) best = hit;
          }
          if (best || e.kind === 'use') return;
          if (!approved[tidy(s)] && at(t, q, true) > -1) best = { e: e, part: s };
        });
        if (!best || best.part) e.pairs.forEach(function (p) {
          var a = at(q, p[0]), b = at(q, p[1]);
          if (a < 0 || b < 0 || Math.abs(a - b) > 6) return;
          var from = Math.min(a, b), to = Math.max(a + p[0].length, b + p[1].length);
          cover(from, to);
          best = { e: e, s: e.say[0], from: from, to: to, all: to - from === q.length };
        });
        if (!best && (e.kind === 'never' || e.kind === 'rule') && at(toks(e.term), q, true) > -1) best = { e: e, part: e.term };
        if (best) (best.part ? partial : direct).push(best);
      });
      // The start of a word the guide uses: someone is still typing it.
      var typing = null;
      if (!direct.some(function (h) { return h.all || h.e.kind !== 'use'; })) entries.forEach(function (e) {
        if (e.kind === 'use' && !typing) e.toks.forEach(function (t, i) { if (!typing && at(t, q, true) === 0) typing = { e: e, part: e.say[i] }; });
      });
      // "Puente Manage" shouldn't also report "Puente". A settled rule stays when the longer match is only proposed or offers nothing instead.
      function settled(h) { return (h.e.kind === 'avoid' || h.e.kind === 'never') && !h.e.draft; }
      direct = direct.filter(function (h) {
        return !direct.some(function (o) {
          return o !== h && o.from <= h.from && o.to >= h.to && o.to - o.from > h.to - h.from &&
            !(settled(h) && o.e.kind !== 'use' && (o.e.draft || (h.e.instead && !o.e.instead)));
        });
      });
      if (direct.some(function (h) { return h.literal && h.e.kind !== 'use'; }))
        direct = direct.filter(function (h) { return h.e.kind !== 'use' || h.literal; });
      // "Puente-Manage" and "Puente - Manage" are one mistake, not two.
      var once = {};
      direct = direct.filter(function (h) { var k = h.e.kind + tidy(h.s) + h.from; return once[k] ? false : (once[k] = true); });
      var rank = { never: 0, avoid: 1, depends: 2, rule: 2.2, use: 4 };
      function weight(h) { return rank[h.e.kind] + (h.e.draft && h.e.kind !== 'use' ? 0.5 : 0) - (h.all ? 0.3 : 0) - (h.e.instead ? 0.1 : 0); }
      direct.sort(function (a, b) { return weight(a) - weight(b); });

      var left = q.filter(function (w, i) { return !covered[i] && !LINKING.test(w.w); });
      function everyday(words) { return places.filter(function (p) { return holding(p, words).length; }).length > 4; }
      // Words nothing matched may still belong to a phrase to avoid: "vulnerable" to "most vulnerable".
      if (direct.length) left.forEach(function (w) {
        if (w.w.length < 5 || everyday([w])) return;
        entries.forEach(function (e) {
          if (e.kind === 'use' || direct.concat(partial).some(function (h) { return h.e === e; })) return;
          e.toks.some(function (t, i) { return t.length < 4 && at(t, [w]) > -1 && !approved[tidy(e.say[i])] && partial.push({ e: e, part: e.say[i] }); });
        });
      });
      // A word the guide uses all the time ("organization") isn't suspect for being inside a long slogan.
      if (everyday(q)) partial = partial.filter(function (h) { return h.e.kind !== 'avoid' || toks(h.part).length < 4; });
      if (typing) partial.unshift(typing);
      var linked = direct.concat(partial).map(function (h) { return h.e.href; }), mentions = [];
      places.forEach(function (p) {
        var nodes = linked.indexOf(p.id) < 0 ? holding(p, q) : [];
        if (nodes.length) mentions.push({ id: p.id, name: p.name, nodes: nodes });
      });
      return { direct: direct, partial: partial, mentions: mentions, left: left, typing: typing, empty: !q.length };
    }

    var VERDICT = { use: 'A term the guide uses', avoid: 'Avoid', never: 'Never use', rule: 'There’s a rule about this', depends: 'Depends what you mean' };
    var NOT_YET = 'Proposed, not approved yet';
    function badge() { return make('span', 'badge badge-proposed', 'Proposed'); }
    function card(h) {
      var e = h.e, part = h.part, c = make('article', 'ans ans-' + (part ? 'part' : e.kind)), v;
      if (e.kind === 'use') v = part ? (e.draft ? 'Part of a proposed term' : 'Part of a term the guide uses') : e.draft ? NOT_YET : VERDICT.use;
      else v = part && e.kind !== 'rule' ? 'Part of a phrase to avoid' : VERDICT[e.kind];
      c.append(make('p', 'verdict', v));
      if (e.draft && e.kind !== 'use') c.firstChild.append(' ', badge());
      c.append(make('p', 'term', e.term));
      if (e.instead) {
        var p = make('p', 'instead');
        p.append(make('strong', '', 'Instead: '), e.instead);
        if (e.proposed) p.append(' ', badge());
        c.append(p);
      }
      if (e.why) c.append(make('p', 'reason', e.why));
      var a = make('a', '', e.where); a.href = '#' + e.href;
      c.append(a);
      return c;
    }
    function group(list, max, wrap) {
      list.slice(0, max).forEach(function (n) { wrap.append(n); });
      if (list.length <= max) return;
      var d = make('details', 'more');
      d.append(make('summary', '', 'Show ' + (list.length - max) + ' more'));
      list.slice(max).forEach(function (n) { d.append(n); });
      wrap.append(d);
    }
    // The answer in words. It is also what a screen reader announces.
    function verdict(r, raw) {
      var said = '“' + brief(raw) + '”', top = r.direct[0], no = ' That isn’t approval.';
      if (!top) {
        if (r.typing) return '“' + r.typing.part + '” is ' + (r.typing.e.draft ? 'a proposed term, not approved yet.' : 'a term the guide uses.') + ' Keep typing.';
        if (r.partial.length) return 'No entry for ' + said + ' on its own, but it’s part of something the guide covers.';
        if (r.mentions.length) return said + ' isn’t in the word lists, but the guide discusses it here.' + no;
        return 'The guide doesn’t cover ' + said + '.' + no;
      }
      function list(test) {
        var names = [];
        r.direct.forEach(function (h) { if (test(h.e) && names.indexOf(h.s) < 0) names.push(h.s.replace(/[.,]$/, '')); });
        return names.length > 6 ? names.slice(0, 6).join(', ') + ' and ' + (names.length - 6) + ' more' : names.join(', ');
      }
      if (r.direct.length === 1 && (top.e.kind === 'avoid' || top.e.kind === 'never')) {
        var name = top.all ? said : '“' + top.s + '”';
        return VERDICT[top.e.kind] + ' ' + name + '.' + (top.e.draft ? ' This rule is proposed.' : '') +
          (top.e.instead && top.e.instead.length < 70 ? ' Instead: ' + top.e.instead.replace(/\.$/, '') + (top.e.proposed ? ' (proposed).' : '.') : '');
      }
      if (r.direct.every(function (h) { return h.e.kind === 'use'; })) {
        var draft = list(function (e) { return e.draft; }), fine = list(function (e) { return !e.draft; });
        if (r.typing && r.left.length) return '“' + r.typing.part + '” is a term the guide uses. Keep typing.';
        var text = (r.left.length || draft ? '' : 'Yes. ') + (fine ? 'The guide uses: ' + fine + '.' : '') + (draft ? ' ' + NOT_YET + ': ' + draft + '.' : '');
        return (text + (r.left.length ? ' It has no rule for the rest of ' + said + '.' + no : '')).trim();
      }
      var kinds = [
        ['Never use', function (e) { return e.kind === 'never'; }],
        ['Avoid', function (e) { return e.kind === 'avoid' && !e.draft; }],
        ['Avoid (proposed)', function (e) { return e.kind === 'avoid' && e.draft; }],
        ['Depends what you mean', function (e) { return e.kind === 'depends'; }],
        ['There’s a rule about', function (e) { return e.kind === 'rule' && !e.draft; }],
        ['There’s a proposed rule about', function (e) { return e.kind === 'rule' && e.draft; }],
        ['The guide uses', function (e) { return e.kind === 'use' && !e.draft; }],
        [NOT_YET, function (e) { return e.kind === 'use' && e.draft; }]];
      return kinds.map(function (k) { var n = list(k[1]); return n ? k[0] + ': ' + n + '.' : ''; }).filter(Boolean).join(' ');
    }

    var out = $('.answers')[0], state = $('.lookup-status')[0];
    function mentioned(r) {
      var m = make('div', 'mentions'), ul = make('ul');
      m.append(make('p', '', 'Also mentioned in'));
      r.mentions.forEach(function (p) {
        var retired = p.nodes.every(function (n) { return n.closest('.retired'); });
        var a = make('a', '', p.name + (retired ? ' (no longer used)' : '')), li = make('li');
        a.href = '#' + p.id;
        // Go to the words themselves, opening the fold they are in if they aren't anywhere else.
        a.addEventListener('click', function (e) {
          var open = p.nodes.filter(function (n) { return !n.closest('details:not([open])'); })[0], n = open || p.nodes[0];
          if (/^H\d$/.test(n.tagName)) return;
          e.preventDefault();
          if (!open) n.closest('details').open = true;
          history.pushState(null, '', '#' + p.id);
          n.tabIndex = -1;
          n.scrollIntoView({ block: 'center' });
          n.focus({ preventScroll: true });
        });
        li.append(a); ul.append(li);
      });
      m.append(ul);
      return m;
    }
    var slow = wait(function () { answer(); }, 420);
    function answer(typing) {
      var raw = box.value.trim(), r;
      slow.cancel();
      out.textContent = '';
      if (!/!/.test(raw) && tidy(raw).length < 2) { state.textContent = ''; return; }
      r = check(raw);
      if (r.empty) { state.textContent = /[a-z]/i.test(raw) ? 'Web and email addresses aren’t checked.' : ''; return; }
      var nothing = !r.direct.length && !r.partial.length && !r.mentions.length;
      if (nothing && typing === true) { state.textContent = ''; slow(); return; }    // an unfinished word isn't an answer yet
      state.textContent = verdict(r, raw);
      if (r.mentions.length && r.left.length && r.direct.length) out.append(mentioned(r));
      group(r.direct.concat(r.partial).map(card), 4, out);
      if (r.mentions.length && !(r.left.length && r.direct.length)) out.append(mentioned(r));
      if (nothing) {
        var p = make('p', 'nothing'), we = make('a', '', 'We Are / We Are Not'), ask = make('a', '', 'ask about it');
        we.href = '#we-are-we-are-not';
        ask.href = 'mailto:info@puente-dr.org?subject=' + encodeURIComponent('Brand voice: can we say “' + brief(raw) + '”?');
        p.append('Check it against ', we, ', or ', ask, '.');
        out.append(p);
      }
    }
    var quick = wait(function () { answer(true); }, 180);
    box.form.addEventListener('submit', function (e) { e.preventDefault(); quick.cancel(); answer(); });
    box.addEventListener('input', quick);
    if (box.value) answer();
  }

  // ---- Find on this page (the long documents) ----
  var find = byId('find');
  if (find) {
    var BLOCK = 'p, li, td, th, pre, h2, h3, h4, blockquote', results = $('.find-results')[0], found = $('.find-status')[0], lit = [];
    var plain = function (s) {       // one character in, one character out, so positions still line up
      return Array.prototype.map.call(s, function (c) {
        if (c === '’' || c === '‘') return "'";
        if (c === '“' || c === '”') return '"';
        if (/\s/.test(c)) return ' ';
        return c.normalize('NFD')[0].toLowerCase()[0];
      }).join('');
    };
    var blocks = null;
    var read = function () {
      if (blocks) return blocks;
      var map = new Map(), walk = document.createTreeWalker(byId('content'), 4), n, head = '';
      while ((n = walk.nextNode())) {
        var b = n.parentElement.closest(BLOCK);
        if (!b || n.parentElement.closest('.link-to')) continue;
        if (!map.has(b)) {
          var inHead = /^H\d$/.test(b.tagName);
          if (inHead) head = (b.firstElementChild || b).textContent.trim();
          map.set(b, { el: b, nodes: [], head: head });
        }
        map.get(b).nodes.push(n);
      }
      blocks = Array.from(map.values());
      blocks.forEach(function (b) {
        b.raw = b.nodes.map(function (x) { return x.data; }).join('');
        b.text = plain(b.raw);
      });
      return blocks;
    };
    var unlight = function () {
      lit.forEach(function (m) {
        var p = m.parentNode;
        while (m.firstChild) p.insertBefore(m.firstChild, m);
        m.remove(); p.normalize();
      });
      if (lit.length) blocks = null;
      lit = [];
    };
    // Each piece of text gets its own mark, so links and code around it are left whole.
    var light = function (index, pos, len) {
      unlight();
      var before = 0;
      read()[index].nodes.forEach(function (n) {
        var size = n.data.length, from = Math.max(0, pos - before), to = Math.min(size, pos + len - before);
        before += size;
        if (from >= to) return;
        if (from) n = n.splitText(from);
        if (to - from < n.data.length) n.splitText(to - from);
        var m = make('mark');
        n.parentNode.insertBefore(m, n); m.appendChild(n);
        lit.push(m);
      });
      blocks = null;
      lit[0].tabIndex = -1;
      lit[0].scrollIntoView({ block: 'center', behavior: 'instant' });
      lit[0].focus({ preventScroll: true });
    };
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape' || !lit.length || document.activeElement !== lit[0]) return;
      var b = $('.find-results [aria-current]')[0];
      if (!b) return;
      if (small.matches) fold.open = true;
      b.focus();
    });
    var search = function () {
      var q = plain(find.value).trim().replace(/ +/g, ' '), hits = [];
      unlight(); results.textContent = '';
      toc.classList.toggle('finding', q.length > 1);
      if (q.length < 2) { found.textContent = ''; return; }
      var pattern = new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/ /g, ' +'), 'g');
      read().forEach(function (b, i) {
        for (var m; (m = pattern.exec(b.text));) hits.push({ b: b, i: i, p: m.index, n: m[0].length });
      });
      found.textContent = hits.length ? hits.length + (hits.length === 1 ? ' match' : ' matches') : 'No match on this page. Try fewer words.';
      var show = function (list) {
        list.forEach(function (h) {
          var nth = results.children.length + 1;
          var li = make('li'), btn = make('button'), s = h.b.raw, from = Math.max(0, h.p - 40), to = Math.min(s.length, h.p + h.n + 60);
          btn.type = 'button';
          btn.append(make('strong', '', h.b.head), (from ? '…' : '') + s.slice(from, h.p));
          btn.append(make('b', '', s.slice(h.p, h.p + h.n)), s.slice(h.p + h.n, to) + (to < s.length ? '…' : ''));
          btn.addEventListener('click', function () {
            $('.find-results [aria-current]').forEach(function (x) { x.removeAttribute('aria-current'); });
            btn.setAttribute('aria-current', 'true');
            if (small.matches) fold.open = false;
            light(h.i, h.p, h.n);
            say('Match ' + nth + ' of ' + hits.length + '. Escape goes back to the results.');
          });
          li.append(btn); results.append(li);
        });
      };
      show(hits.slice(0, 40));
      if (hits.length > 40) {
        var li = make('li'), all = make('button', 'all', 'Show all ' + hits.length);
        all.type = 'button';
        all.addEventListener('click', function () { li.remove(); show(hits.slice(40)); results.children[40].firstChild.focus(); });
        li.append(all); results.append(li);
      }
    };
    var typed = wait(search, 200);
    find.form.addEventListener('submit', function (e) { e.preventDefault(); typed.cancel(); search(); });
    find.addEventListener('input', typed);
  }
})();
