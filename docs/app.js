/* maruta site — vanilla JS, no deps */
(function () {
  'use strict';

  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var NS = 'http://www.w3.org/2000/svg';

  /* ---------- hero topology animation ---------- */
  function initTopology() {
    var svg = $('#topo svg');
    if (!svg) return;
    var tunnels = $$('.topo-tunnel', svg);
    var stateEl = $('#topo-state', svg);
    var layer = $('#topo-packets', svg);
    if (!tunnels.length || !layer) return;

    var TY = [50, 104, 158, 212];
    var CLIENT = { x: 64, y: 142 };
    var HAPROXY = { x: 243, y: 142 };
    var REMOTE = { x: 670, y: 142 };
    var LIFETIME = 1600;
    var SPAWN_EVERY = 560;
    var down = -1;
    var rr = 0;

    // static snapshot for reduced-motion users
    if (reduce) {
      tunnels.forEach(function (t, i) {
        var c = document.createElementNS(NS, 'circle');
        c.setAttribute('r', '3');
        c.setAttribute('class', 'topo-pkt');
        c.setAttribute('cx', '475');
        c.setAttribute('cy', String(TY[i]));
        layer.appendChild(c);
      });
      return;
    }

    function pick() {
      for (var k = 0; k < tunnels.length; k++) {
        var i = (rr + k) % tunnels.length;
        if (i !== down) { rr = (i + 1) % tunnels.length; return i; }
      }
      return 0;
    }

    // Every packet follows the real route:
    // client -> haproxy -> tunnel entry -> tunnel exit -> remote host.
    function buildSegments(i) {
      var pts = [CLIENT, HAPROXY, { x: 410, y: TY[i] }, { x: 540, y: TY[i] }, { x: 600, y: 142 }, REMOTE];
      var lens = [], total = 0;
      for (var k = 0; k < pts.length - 1; k++) {
        var len = Math.hypot(pts[k + 1].x - pts[k].x, pts[k + 1].y - pts[k].y);
        lens.push(len); total += len;
      }
      var acc = 0, segs = [];
      for (var j = 0; j < lens.length; j++) {
        var d = lens[j] / total;
        segs.push({ a: pts[j], b: pts[j + 1], from: acc, to: acc + d });
        acc += d;
      }
      return segs;
    }

    var packets = [];

    function spawn() {
      var i = pick();
      var c = document.createElementNS(NS, 'circle');
      c.setAttribute('r', '3.2');
      c.setAttribute('class', 'topo-pkt');
      c.setAttribute('cx', String(CLIENT.x));
      c.setAttribute('cy', String(CLIENT.y));
      layer.appendChild(c);
      packets.push({ el: c, segs: buildSegments(i), tunnel: tunnels[i], t: 0 });
      tunnels[i].classList.add('active');
      setTimeout(function () { tunnels[i].classList.remove('active'); }, 900);
    }

    var last = performance.now();

    function frame(now) {
      var dt = Math.min(50, now - last);
      last = now;
      for (var p = packets.length - 1; p >= 0; p--) {
        var pk = packets[p];
        pk.t += dt / LIFETIME;
        if (pk.t >= 1) {
          layer.removeChild(pk.el);
          packets.splice(p, 1);
          continue;
        }
        var s = 0;
        while (s < pk.segs.length - 1 && pk.t > pk.segs[s].to) s++;
        var seg = pk.segs[s];
        var f = Math.max(0, Math.min(1, (pk.t - seg.from) / (seg.to - seg.from)));
        pk.el.setAttribute('cx', (seg.a.x + (seg.b.x - seg.a.x) * f).toFixed(1));
        pk.el.setAttribute('cy', (seg.a.y + (seg.b.y - seg.a.y) * f).toFixed(1));
      }
      requestAnimationFrame(frame);
    }

    setTimeout(spawn, 120);
    setInterval(spawn, SPAWN_EVERY);
    requestAnimationFrame(frame);

    // simulate one tunnel going down, traffic skips it
    setInterval(function () {
      if (down !== -1) return;
      down = 2;
      tunnels[2].classList.add('down');
      if (stateEl) stateEl.textContent = 't2 DOWN';
      setTimeout(function () {
        down = -1;
        tunnels[2].classList.remove('down');
        if (stateEl) stateEl.textContent = tunnels.length + ' tunnels up';
      }, 2600);
    }, 7000);
  }

  /* ---------- scroll reveal ---------- */
  function initReveal() {
    var targets = $$('[data-reveal]');
    if (!('IntersectionObserver' in window) || reduce) {
      targets.forEach(function (el) { el.classList.add('in'); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add('in');
          io.unobserve(e.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    targets.forEach(function (el, idx) {
      el.style.setProperty('--d', (idx % 4) * 60 + 'ms');
      io.observe(el);
    });
  }

  /* ---------- active nav link (in-page anchors) ---------- */
  function initNavHighlight() {
    var sections = $$('main section[id]');
    var links = $$('.nav a[href^="#"]');
    if (!sections.length || !links.length || !('IntersectionObserver' in window)) return;

    var visible = new Map();
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) visible.set(e.target.id, e.intersectionRatio);
        else visible.delete(e.target.id);
      });
      if (!visible.size) return;
      var best = null, bestRatio = -1;
      visible.forEach(function (ratio, id) {
        if (ratio > bestRatio) { bestRatio = ratio; best = id; }
      });
      links.forEach(function (a) {
        a.classList.toggle('active', a.getAttribute('href') === '#' + best);
      });
    }, { rootMargin: '-20% 0px -60% 0px', threshold: [0, 0.15, 0.4, 0.7] });

    sections.forEach(function (s) { io.observe(s); });
  }

  /* ---------- mobile menu ---------- */
  function initMenu() {
    var burger = $('#burger');
    var nav = $('#nav');
    if (!burger || !nav) return;

    function setOpen(open) {
      nav.classList.toggle('open', open);
      burger.setAttribute('aria-expanded', String(open));
    }
    burger.addEventListener('click', function () {
      setOpen(!nav.classList.contains('open'));
    });
    nav.addEventListener('click', function (e) {
      if (e.target.closest('a')) setOpen(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') setOpen(false);
    });
    window.addEventListener('resize', function () {
      if (window.innerWidth > 720) setOpen(false);
    });
  }

  /* ---------- tabs ---------- */
  function initTabs() {
    var tabs = $$('.tab');
    if (!tabs.length) return;
    tabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        tabs.forEach(function (t) {
          t.setAttribute('aria-selected', 'false');
          var pane = document.getElementById(t.dataset.pane);
          if (pane) pane.hidden = true;
        });
        tab.setAttribute('aria-selected', 'true');
        var pane = document.getElementById(tab.dataset.pane);
        if (pane) pane.hidden = false;
      });
    });
  }

  /* ---------- copy buttons ---------- */
  function initCopy() {
    $$('[data-copy-target]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var target = document.getElementById(btn.dataset.copyTarget);
        if (!target) return;
        var text = target.innerText.replace(/\r/g, '');
        function done() {
          var old = btn.textContent;
          btn.textContent = 'copied';
          btn.classList.add('copied');
          setTimeout(function () { btn.textContent = old; btn.classList.remove('copied'); }, 1400);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text); done(); });
        } else {
          fallbackCopy(text); done();
        }
      });
    });
  }
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', '');
    ta.style.position = 'fixed'; ta.style.left = '-9999px';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (e) {}
    document.body.removeChild(ta);
  }

  /* ---------- year ---------- */
  function initYear() {
    var el = $('#year');
    if (el) el.textContent = new Date().getFullYear();
  }

  document.addEventListener('DOMContentLoaded', function () {
    initTopology();
    initReveal();
    initNavHighlight();
    initMenu();
    initTabs();
    initCopy();
    initYear();
    initTerminal();
  });
})();

  /* ---------- terminal replay ---------- */
  function initTerminal() {
    var code = $('pre.terminal-body code');
    if (!code) return;
    var typedEl = $('.typed', code);
    if (!typedEl) return;
    if (reduce) return;
    var text = typedEl.getAttribute('data-text') || typedEl.textContent;
    typedEl.textContent = '';
    var cursor = document.createElement('span');
    cursor.className = 'cursor';
    typedEl.appendChild(cursor);

    var i = 0;
    function type() {
      if (i >= text.length) { cursor.style.opacity = '0'; return; }
      typedEl.textContent = text.slice(0, i + 1);
      i++;
      setTimeout(type, 34);
    }
    setTimeout(type, 900);
  }
