/* maruta site — vanilla JS, no deps */
(function () {
  'use strict';

  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  /* ---------- hero terminal typing ---------- */
  var TERM_LINES = [
    { cls: 'cmd', text: '$ docker compose up -d' },
    { cls: 'cmd', text: '$ curl -s -x socks5h://127.0.0.1:18080 https://ifconfig.me' },
    { cls: 'ok',  text: '2600:3c04::5' },
    { cls: 'cmd', text: '$ curl -s -x socks5h://127.0.0.1:18080 https://ifconfig.me' },
    { cls: 'ok',  text: '2a01:7e01:2a3:44b::2' },
    { cls: 'cmd', text: '$ curl -s -x socks5h://127.0.0.1:18080 https://ifconfig.me' },
    { cls: 'ok',  text: '2a01:4f8:1c1c:f7dc::1' },
    { cls: 'cmd', text: '$ _' }
  ];

  function renderTerm() {
    var term = $('#hero-term');
    if (!term) return;
    var i = 0, j = 0, lineEl = null;

    function nextLine() {
      if (i >= TERM_LINES.length) {
        term.classList.remove('typing');
        return;
      }
      var L = TERM_LINES[i];
      lineEl = document.createElement('div');
      lineEl.className = 'line ' + L.cls;
      term.appendChild(lineEl);
      j = 0;
      term.classList.add('typing');
      typeChar(L);
    }

    function typeChar(L) {
      if (j <= L.text.length) {
        lineEl.textContent = L.text.slice(0, j);
        j++;
        setTimeout(function () { typeChar(L); }, reduce ? 0 : 22);
      } else {
        i++;
        setTimeout(nextLine, reduce ? 0 : (L.cls === 'ok' ? 420 : 90));
      }
    }

    if (reduce) {
      TERM_LINES.forEach(function (L) {
        var line = document.createElement('div');
        line.className = 'line ' + L.cls;
        line.textContent = L.text;
        term.appendChild(line);
      });
    } else {
      setTimeout(nextLine, 500);
    }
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

  /* ---------- active nav link ---------- */
  function initNavHighlight() {
    var sections = $$('main section[id]');
    var links = $$('.nav a[href^="#"]');
    if (!sections.length || !('IntersectionObserver' in window)) return;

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
      if (window.innerWidth > 820) setOpen(false);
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
    renderTerm();
    initReveal();
    initNavHighlight();
    initMenu();
    initTabs();
    initCopy();
    initYear();
  });
})();
