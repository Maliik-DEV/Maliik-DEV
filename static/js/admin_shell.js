/* Admin shell: sidebar stays, only the middle changes. */
(function () {
  'use strict';
  var host = document.getElementById('panel');
  var titleEl = document.getElementById('panelTitle');
  var subEl = document.getElementById('panelSub');
  var sections = (window.ADMIN && window.ADMIN.sections) || [];
  var current = 'dashboard';
  var seq = 0;

  function toast(message, tone) {
    var box = document.getElementById('toasts');
    if (!box) return;
    var t = document.createElement('div');
    t.className = 'toast ' + (tone || '');
    t.textContent = message;
    box.appendChild(t);
    setTimeout(function () { t.classList.add('out'); setTimeout(function () { t.remove(); }, 300); }, 4200);
  }

  function nameFromHash() {
    var h = (location.hash || '').replace('#', '');
    return sections.indexOf(h) >= 0 ? h : 'dashboard';
  }

  function setActive(name) {
    document.querySelectorAll('#nav a').forEach(function (a) {
      var on = a.dataset.go === name;
      a.classList.toggle('on', on);
      if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
  }

  function closeMenu() { document.body.classList.remove('menu-open'); }

  function skeleton() {
    host.innerHTML = '<div class="skel"><div class="sk-row"><i></i><i></i><i></i><i></i></div><div class="sk-block"></div><div class="sk-block short"></div></div>';
  }

  function apply(name) {
    var panel = host.querySelector('.panel');
    if (panel) {
      if (panel.dataset.title) titleEl.textContent = panel.dataset.title;
      if (panel.dataset.sub) subEl.textContent = panel.dataset.sub;
      document.title = (panel.dataset.title || 'Admin') + ' · Admin';
      initPanel(panel);
    }
    setActive(name);
  }

  function load(name, opts) {
    opts = opts || {};
    var mine = ++seq;
    current = name;
    setActive(name);
    closeMenu();
    if (!opts.quiet) skeleton();
    return fetch('/admin/panel/' + name, { credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) {
        if (r.redirected || r.status === 401) { location.reload(); return null; }
        return r.text().then(function (html) { return { ok: r.ok || r.status === 403, html: html }; });
      })
      .then(function (res) {
        if (!res || mine !== seq) return;
        if (!res.ok) throw new Error('load');
        host.innerHTML = res.html;
        apply(name);
        if (!opts.keepScroll) { window.scrollTo(0, 0); }
      })
      .catch(function () {
        if (mine !== seq) return;
        host.innerHTML = '<div class="card empty-state"><div class="es-ico">&#9888;</div><h3>Could not load this section</h3><p>Check your connection and try again.</p><button class="btn primary" type="button" data-retry>Try again</button></div>';
      });
  }

  function refreshBadges() {
    fetch('/admin/api/badges', { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (b) {
      if (!b) return;
      Object.keys(b).forEach(function (k) {
        var el = document.querySelector('[data-badge="' + k + '"]');
        if (!el) return;
        el.textContent = b[k];
        el.hidden = !b[k];
      });
    }).catch(function () {});
  }

  /* ---- navigation ---- */
  document.addEventListener('click', function (e) {
    var go = e.target.closest('[data-go]');
    if (go) {
      e.preventDefault();
      var name = go.dataset.go;
      if (name === current && location.hash === '#' + name) { load(name, { quiet: true }); closeMenu(); }
      else location.hash = name;
      return;
    }
    if (e.target.closest('[data-menu]')) { document.body.classList.toggle('menu-open'); return; }
    if (e.target.closest('[data-menu-close]')) { closeMenu(); return; }
    if (e.target.closest('[data-retry]')) { load(current); }
  });
  window.addEventListener('hashchange', function () { load(nameFromHash()); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeMenu(); });

  /* ---- actions (approve / reject / issue) stay in the middle ---- */
  document.addEventListener('submit', function (e) {
    var form = e.target.closest('form[data-ajax]');
    if (!form) return;
    e.preventDefault();
    if (form.dataset.busy) return;
    form.dataset.busy = '1';
    var btns = form.querySelectorAll('button');
    btns.forEach(function (b) { b.disabled = true; });
    fetch(form.action, { method: 'POST', body: new FormData(form), credentials: 'same-origin', redirect: 'manual' })
      .then(function () { return load(current, { quiet: true, keepScroll: true }); })
      .then(refreshBadges)
      .catch(function () { toast('That did not go through. Please try again.', 'bad'); btns.forEach(function (b) { b.disabled = false; }); delete form.dataset.busy; });
  });

  /* ---- panel scripts ---- */
  function initPanel(panel) {
    var kind = panel.dataset.init;
    if (kind === 'table') initTable(panel);
    if (kind === 'brainstorm') initBrainstorm(panel);
  }

  function initTable(panel) {
    var search = panel.querySelector('[data-search]');
    var rows = Array.prototype.slice.call(panel.querySelectorAll('[data-rows] tbody tr'));
    var none = panel.querySelector('[data-none]');
    var chips = panel.querySelectorAll('[data-filter-group] button');
    var tone = '';
    function run() {
      var q = (search && search.value || '').trim().toLowerCase();
      var shown = 0;
      rows.forEach(function (tr) {
        var ok = (!tone || tr.dataset.tone === tone) && (!q || (tr.dataset.text || '').indexOf(q) >= 0);
        tr.hidden = !ok;
        if (ok) shown++;
      });
      if (none) none.hidden = shown > 0;
    }
    if (search) search.addEventListener('input', run);
    chips.forEach(function (c) {
      c.addEventListener('click', function () {
        chips.forEach(function (x) { x.classList.remove('on'); });
        c.classList.add('on');
        tone = c.dataset.filter || '';
        run();
      });
    });
  }

  var chat = { history: [], busy: false };
  function initBrainstorm(panel) {
    var grades = panel.querySelectorAll('#bsGrades button');
    var subject = panel.querySelector('#bsSubject');
    var topic = panel.querySelector('#bsTopic');
    var question = panel.querySelector('#bsQuestion');
    var messages = panel.querySelector('#bsMessages');
    var form = panel.querySelector('#bsForm');
    var start = panel.querySelector('#bsStart');
    var grade = 'Grade 7';
    chat.history = []; chat.busy = false;

    grades.forEach(function (b) {
      if (b.classList.contains('on')) grade = b.dataset.grade;
      b.addEventListener('click', function () {
        grades.forEach(function (x) { x.classList.remove('on'); });
        b.classList.add('on'); grade = b.dataset.grade;
      });
    });

    function add(role, text) {
      var item = document.createElement('div');
      item.className = 'msg ' + role;
      var n = document.createElement('b'); n.textContent = role === 'user' ? 'You' : (document.querySelector('.brand span') ? document.querySelector('.brand span').firstChild.textContent : 'AI');
      var p = document.createElement('p'); p.textContent = text;
      item.appendChild(n); item.appendChild(p);
      messages.appendChild(item);
      messages.scrollTop = messages.scrollHeight;
      return item;
    }

    function send(text) {
      if (chat.busy || !text.trim()) return;
      chat.busy = true; start.disabled = true;
      add('user', text);
      var thinking = add('assistant', 'Thinking...');
      thinking.classList.add('thinking');
      var past = chat.history.slice();
      chat.history.push({ role: 'user', content: text });
      fetch('/api/admin/brainstorm', {
        method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ grade: grade, subject: subject.value, message: text, messages: past })
      }).then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || 'Could not start the lesson.'); return d; }); })
        .then(function (d) { thinking.remove(); add('assistant', d.answer); chat.history.push({ role: 'assistant', content: d.answer }); })
        .catch(function (err) { thinking.remove(); chat.history.pop(); add('assistant', err.message); })
        .then(function () { chat.busy = false; start.disabled = false; question.value = ''; });
    }

    start.addEventListener('click', function () {
      var t = topic.value.trim();
      chat.history = [];
      send(t ? 'Teach me ' + t + ' for ' + grade + '.' : 'Teach me a useful introductory topic in ' + subject.value + ' for ' + grade + '.');
    });
    form.addEventListener('submit', function (e) { e.preventDefault(); send(question.value); });
  }

  /* ---- boot ---- */
  var first = nameFromHash();
  if (first === 'dashboard') { apply('dashboard'); }
  else { load(first); }
  setInterval(function () { if (!document.hidden) refreshBadges(); }, 30000);
})();
