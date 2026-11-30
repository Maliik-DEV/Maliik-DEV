(function () {
  'use strict';
  const view = document.getElementById('view');
  const titles = {
    overview: ['Overview', null], learners: ['Learners', 'Everyone enrolled at your school'],
    requests: ['Requests', 'Learners asking to join your school'], insights: ['Insights', 'How your school is performing'],
    invite: ['Invite learners', 'Bring your learners onto Mentis'], settings: ['Settings', 'Your school and your account'],
  };
  const todayText = document.getElementById('pageSub').textContent;
  let data = null, page = 'overview', loading = null;
  const sort = { key: 'name', dir: 1 }, filt = { q: '', grade: '', activity: '' };

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tone = p => p >= 70 ? 'good' : p >= 50 ? 'okc' : 'bad';
  const when = r => r.daysInactive === null ? 'Not yet' : r.daysInactive === 0 ? 'Today' : r.daysInactive === 1 ? 'Yesterday' : r.daysInactive + ' days ago';
  const mins = m => m >= 60 ? Math.floor(m / 60) + ' hr ' + (m % 60) + ' min' : m + ' min';

  function toast(text, bad) {
    const el = document.createElement('div'); el.className = 'toast' + (bad ? ' bad' : ''); el.textContent = text;
    document.getElementById('toasts').appendChild(el); setTimeout(() => el.remove(), 3500);
  }
  async function api(url, body) {
    const opts = body === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
    const response = await fetch(url, opts);
    const out = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(out.error || 'Something went wrong.');
    return out;
  }
  function bars(items, nameKey, valKey, sub) {
    return items.map(i => `<div class="brow"><div>${esc(i[nameKey])}${sub ? `<small>${esc(sub(i))}</small>` : ''}</div>
      <div class="bar"><span class="${tone(i[valKey] || 0)}" style="width:${i[valKey] || 0}%"></span></div><strong>${i[valKey] === null ? '–' : i[valKey] + '%'}</strong></div>`).join('');
  }
  function empty(title, text, btn) { return `<div class="empty"><b>${esc(title)}</b>${esc(text)}${btn || ''}</div>`; }

  /* ---------- sections ---------- */
  function overview() {
    const t = data.tiles, first = data.admin.name.split(' ')[0];
    const att = data.attention.length ? data.attention.map(r => `<div class="row"><div><span class="dot d-${r.activity}"></span><b>${esc(r.name)}</b><small>${esc(r.grade)} · ${r.average === null ? 'no scores yet' : 'average ' + r.average + '%'} · ${r.daysInactive === null ? 'never active' : 'last active ' + when(r).toLowerCase()}</small></div>
      <div class="acts"><button class="btn ghost sm" data-open="${r.id}">View</button></div></div>`).join('')
      : empty('All good', 'Nobody is struggling or inactive right now.');
    const peak = Math.max(1, ...data.daily.map(d => d.active));
    const chart = `<div class="chart">${data.daily.map(d => `<div class="col" title="${d.active} learners, ${d.minutes} min"><em>${d.active || ''}</em><i style="height:${Math.round(d.active / peak * 80)}%"></i></div>`).join('')}</div>
      <div class="axis">${data.daily.map(d => `<span>${d.label}</span>`).join('')}</div>`;
    const req = t.pending ? `<div class="card" style="margin-bottom:16px"><h3>Waiting for your approval <small>${t.pending}</small></h3>${data.pending.slice(0, 3).map(reqRow).join('')}
      ${t.pending > 3 ? '<p style="margin:10px 0 0"><a href="#requests">See all requests →</a></p>' : ''}</div>` : '';
    return `<section class="card hello"><h2>Welcome back, ${esc(first)}</h2>
      <p>${t.learners ? `${t.activeThisWeek} of ${t.learners} learners studied in the last 7 days.` : 'No learners yet. Share your invite link to bring them in.'}</p>
      <div class="btns"><a class="btn light" href="#invite">Invite learners</a><a class="btn outline-light" href="#learners">View learners</a></div></section>
      <div class="grid g4">
        <div class="card stat"><div class="k">Learners</div><div class="v">${t.learners}</div><div class="d">enrolled</div></div>
        <div class="card stat"><div class="k">Class average</div><div class="v">${t.average === null ? '–' : t.average + '%'}</div><div class="d">practice and exam scores</div></div>
        <div class="card stat"><div class="k">Active this week</div><div class="v">${t.activeThisWeek}</div><div class="d ${t.inactive ? 'warn' : ''}">${t.inactive} inactive</div></div>
        <div class="card stat"><div class="k">Study time (7 days)</div><div class="v">${mins(t.weekMinutes)}</div><div class="d">across all learners</div></div></div>
      ${req}
      <div class="grid g21"><div class="card"><h3>Needs attention <small>low scores or inactive</small></h3>${att}</div>
      <div class="card"><h3>Learners active each day</h3>${chart}</div></div>`;
  }
  function reqRow(r) {
    return `<div class="row"><div><b>${esc(r.displayName)}</b><small>${esc(r.grade)}</small></div>
      <div class="acts"><button class="btn sm" data-review="approve" data-m="${r.id}">Approve</button><button class="btn ghost sm" data-review="reject" data-m="${r.id}">Reject</button></div></div>`;
  }
  function filtered() {
    const q = filt.q.trim().toLowerCase();
    const rows = data.learners.filter(r => (!q || r.name.toLowerCase().includes(q)) && (!filt.grade || r.grade === filt.grade) && (!filt.activity || r.activity === filt.activity));
    rows.sort((a, b) => {
      let x = a[sort.key], y = b[sort.key];
      if (typeof x === 'string') { x = x.toLowerCase(); y = y.toLowerCase(); }
      if (x == null) x = -1; if (y == null) y = -1;
      return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
    });
    return rows;
  }
  function tableRows() {
    const rows = filtered();
    return rows.length ? rows.map(r => `<tr data-open="${r.id}"><td class="nm">${esc(r.name)}</td><td>${esc(r.grade)}</td>
      <td>${r.average === null ? '–' : `<b>${r.average}%</b>`}</td><td>${r.attempts}</td><td>${r.weekMinutes} min</td><td><span class="dot d-${r.activity}"></span>${when(r)}</td></tr>`).join('')
      : `<tr><td colspan="6" class="muted" style="text-align:center;padding:26px">No learners match.</td></tr>`;
  }
  function learners() {
    if (!data.learners.length) return `<div class="card">${empty('No learners yet', 'Share your invite link and approve the requests as they arrive.', '<p><a class="btn" href="#invite">Get invite link</a></p>')}</div>`;
    const grades = [...new Set(data.learners.map(r => r.grade))].sort();
    const th = (k, l) => `<th data-sort="${k}" class="${sort.key === k ? 'sorted' + (sort.dir === 1 ? ' asc' : '') : ''}">${l}</th>`;
    return `<div class="card"><div class="tools"><input id="fq" type="search" placeholder="Search by name" value="${esc(filt.q)}" aria-label="Search learners">
      <select id="fg" aria-label="Grade"><option value="">All grades</option>${grades.map(g => `<option ${filt.grade === g ? 'selected' : ''}>${esc(g)}</option>`).join('')}</select>
      <select id="fa" aria-label="Activity"><option value="">Any activity</option><option value="active" ${filt.activity === 'active' ? 'selected' : ''}>Active</option><option value="quiet" ${filt.activity === 'quiet' ? 'selected' : ''}>Quiet (3+ days)</option><option value="inactive" ${filt.activity === 'inactive' ? 'selected' : ''}>Inactive (7+ days)</option></select>
      <button class="btn ghost" id="csv">Download CSV</button></div>
      <div class="twrap"><table><thead><tr>${th('name', 'Name')}${th('grade', 'Grade')}${th('average', 'Average')}${th('attempts', 'Scores')}${th('weekMinutes', 'This week')}${th('daysInactive', 'Last active')}</tr></thead><tbody id="tb">${tableRows()}</tbody></table></div>
      <p class="legend"><span class="dot d-active"></span>active &nbsp; <span class="dot d-quiet"></span>quiet 3+ days &nbsp; <span class="dot d-inactive"></span>inactive 7+ days or never. Click a learner to see their details.</p></div>`;
  }
  function requests() {
    return `<div class="card"><h3>Join requests <small>${data.pending.length}</small></h3>${data.pending.length ? data.pending.map(reqRow).join('')
      + (data.pending.length > 1 ? '<p style="margin:14px 0 0"><button class="btn" id="approveAll">Approve all</button></p>' : '')
      : empty('No requests right now', 'When a learner picks your school at signup, they appear here for approval.')}</div>`;
  }
  function insights() {
    const subj = data.subjects.length ? bars(data.subjects.slice().reverse(), 'subject', 'average', i => i.attempts + (i.attempts === 1 ? ' score' : ' scores')) : empty('No scores yet', 'Subject results appear once learners finish practice rounds or exam papers.');
    const grades = data.grades.some(g => g.average !== null) ? bars(data.grades, 'grade', 'average', g => g.learners + (g.learners === 1 ? ' learner' : ' learners')) : empty('No scores yet', 'Grade averages will appear here.');
    const top = data.top.length ? data.top.map((r, n) => `<div class="row"><div><b>${n + 1}. ${esc(r.name)}</b><small>${esc(r.grade)}</small></div><span class="pill">${r.average}%</span></div>`).join('') : empty('Nobody yet', 'Top performers will show here.');
    const help = data.needsHelp.length ? data.needsHelp.map(n => `<div class="row"><div><b>${esc(n)}</b><small>Averaging under 50%</small></div></div>`).join('') : empty('Great news', 'No learner is averaging under 50%.');
    const weak = data.subjects.length && data.subjects[0].average < 70 ? `<p class="muted" style="margin:10px 0 0">Weakest subject: <b>${esc(data.subjects[0].subject)}</b> (${data.subjects[0].average}%). Consider a revision push.</p>` : '';
    const peak = Math.max(1, ...data.daily.map(d => d.minutes));
    return `<div class="grid g2"><div class="card"><h3>Average by subject</h3>${subj}${weak}</div><div class="card"><h3>Average by grade</h3>${grades}</div></div>
      <div class="card" style="margin-bottom:16px"><h3>Study time, last 7 days <small>${mins(data.tiles.weekMinutes)} in total</small></h3>
        <div class="chart">${data.daily.map(d => `<div class="col"><em>${d.minutes || ''}</em><i style="height:${Math.round(d.minutes / peak * 80)}%"></i></div>`).join('')}</div>
        <div class="axis">${data.daily.map(d => `<span>${d.label}</span>`).join('')}</div></div>
      <div class="grid g2"><div class="card"><h3>Top performers</h3>${top}</div><div class="card"><h3>Needs extra help</h3>${help}</div></div>`;
  }
  function invite() {
    const s = data.school;
    const text = `Join ${s.name} on Mentis. Free AI tutoring for your lessons, and your teachers can follow your progress.\nSign up here: ${s.joinLink}`;
    return `<div class="card" style="margin-bottom:16px"><h3>Your invite link</h3>
      <p class="muted" style="margin-top:-6px">It opens signup with ${esc(s.name)} already chosen. You approve each learner under Requests.</p>
      <div class="linkbox"><input id="lnk" readonly value="${esc(s.joinLink)}" aria-label="Invite link"><button class="btn" id="copy">Copy link</button></div></div>
      <div class="grid g2"><div class="card"><h3>Message to send</h3><div class="msgbox" id="msg">${esc(text)}</div>
        <p style="margin:14px 0 0;display:flex;gap:10px;flex-wrap:wrap"><button class="btn ghost" id="copyMsg">Copy message</button>
        <a class="btn" target="_blank" rel="noopener" href="https://wa.me/?text=${encodeURIComponent(text)}">Share on WhatsApp</a></p></div>
      <div class="card"><h3>How it works</h3><ol class="steps"><li>Learners open your link and create an account.</li><li>They choose their class and subjects.</li><li>You get a request here and approve them.</li><li>They appear in Learners, and you see their progress.</li></ol></div></div>`;
  }
  function settings() {
    const s = data.school;
    return `<form class="card" id="profileForm" style="margin-bottom:16px"><h3>School profile</h3>
      <dl class="kv" style="margin-bottom:18px"><dt>School name</dt><dd>${esc(s.name)}</dd><dt>County</dt><dd>${esc(s.county)}</dd>
      ${s.registrationNumber ? `<dt>Registration no.</dt><dd>${esc(s.registrationNumber)}</dd>` : ''}<dt>Status</dt><dd><span class="pill">Approved${s.approvedOn ? ' · ' + esc(s.approvedOn) : ''}</span></dd></dl>
      <p class="muted" style="margin-top:-6px">The name and county were verified by Mentis. Contact support to change them.</p>
      <div class="f2"><div class="field"><label for="pTown">Town</label><input id="pTown" maxlength="80" value="${esc(s.town)}"></div>
      <div class="field"><label for="pPhone">Contact phone</label><input id="pPhone" maxlength="30" value="${esc(s.phone)}"></div></div>
      <div class="field"><label for="pEmail">School email</label><input id="pEmail" type="email" maxlength="150" value="${esc(s.email)}"></div>
      <div class="field"><label for="pAddr">Address</label><input id="pAddr" maxlength="200" value="${esc(s.address)}"></div>
      <div class="field"><label for="pDesc">About the school</label><textarea id="pDesc" maxlength="500">${esc(s.description)}</textarea></div>
      <button class="btn" type="submit">Save changes</button></form>
      <form class="card" id="adminForm" style="margin-bottom:16px"><h3>Your account</h3>
      <div class="f2"><div class="field"><label for="aName">Your name</label><input id="aName" maxlength="40" value="${esc(data.admin.name)}"></div>
      <div class="field"><label>Login email</label><input class="ro" readonly value="${esc(data.admin.email)}"></div></div>
      <p style="display:flex;gap:10px;flex-wrap:wrap;margin:0"><button class="btn" type="submit">Save name</button><a class="btn ghost" href="/forgot-password">Change password</a><a class="btn danger" href="/logout">Log out</a></p></form>`;
  }

  /* ---------- learner drawer ---------- */
  async function openLearner(id) {
    const body = document.getElementById('drawerBody');
    body.innerHTML = '<p class="muted">Loading…</p>';
    document.getElementById('drawer').hidden = false; document.getElementById('drawerScrim').hidden = false;
    try {
      const d = await api('/api/school-dashboard/learner/' + id);
      const peak = Math.max(1, ...d.days.map(x => x.minutes));
      const last = d.lastActive ? new Date(d.lastActive).toLocaleDateString() : 'Not yet';
      body.innerHTML = `<h2>${esc(d.name)}</h2><p class="sub">${esc(d.grade)}${d.joined ? ' · joined ' + esc(d.joined) : ''}</p>
        <div class="mini"><div><b>${d.streak}</b><span>Day streak</span></div><div><b>${d.questionsAsked}</b><span>Questions asked</span></div><div><b style="font-size:15px;padding-top:4px">${esc(last)}</b><span>Last active</span></div></div>
        <h4>Study time, last 7 days</h4><div class="chart" style="height:110px">${d.days.map(x => `<div class="col"><em>${x.minutes || ''}</em><i style="height:${Math.round(x.minutes / peak * 78)}%"></i></div>`).join('')}</div><div class="axis">${d.days.map(x => `<span>${x.label}</span>`).join('')}</div>
        <h4>Average by subject</h4>${d.subjects.length ? bars(d.subjects, 'subject', 'average', i => i.attempts + ' attempts') : '<p class="muted">No scores yet.</p>'}
        <h4>Recent scores</h4>${d.recent.length ? d.recent.map(r => `<div class="row"><div>${esc(r.subject)}<small>${esc(r.kind)}${r.date ? ' · ' + new Date(r.date).toLocaleDateString() : ''}</small></div><span class="pill">${r.percent}%</span></div>`).join('') : '<p class="muted">Nothing yet.</p>'}
        <p style="margin-top:22px"><button class="btn danger sm" id="removeL" data-id="${d.id}">Remove from school</button></p>`;
      document.getElementById('removeL').addEventListener('click', async e => {
        if (!confirm('Remove ' + d.name + ' from your school? They keep their own account.')) return;
        try { await api('/api/school-dashboard/learner/' + d.id + '/remove', {}); closeDrawer(); toast('Learner removed.'); await load(); } catch (err) { toast(err.message, true); }
      });
    } catch (err) { body.innerHTML = `<p class="muted">${esc(err.message)}</p>`; }
  }
  function closeDrawer() { document.getElementById('drawer').hidden = true; document.getElementById('drawerScrim').hidden = true; }

  /* ---------- wiring ---------- */
  function csv() {
    const lines = [['Name', 'Grade', 'Average %', 'Scores', 'Minutes this week', 'Last active']];
    filtered().forEach(r => lines.push([r.name, r.grade, r.average === null ? '' : r.average, r.attempts, r.weekMinutes, when(r)]));
    const text = lines.map(l => l.map(c => '"' + String(c).replace(/"/g, '""') + '"').join(',')).join('\n');
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
    a.download = data.school.name.replace(/[^a-z0-9]+/gi, '-').toLowerCase() + '-learners.csv'; document.body.appendChild(a); a.click(); a.remove();
  }
  async function review(m, action) {
    await api(`/api/schools/${data.school.id}/members/${m}/review`, { action });
  }
  function bind() {
    view.querySelectorAll('[data-open]').forEach(el => el.addEventListener('click', e => { e.stopPropagation(); openLearner(el.dataset.open); }));
    view.querySelectorAll('[data-review]').forEach(btn => btn.addEventListener('click', async () => {
      btn.disabled = true;
      try { await review(btn.dataset.m, btn.dataset.review); toast(btn.dataset.review === 'approve' ? 'Learner approved.' : 'Request rejected.'); await load(); }
      catch (err) { toast(err.message, true); btn.disabled = false; }
    }));
    const all = document.getElementById('approveAll');
    if (all) all.addEventListener('click', async () => {
      all.disabled = true;
      try { for (const r of data.pending) await review(r.id, 'approve'); toast('All approved.'); await load(); } catch (err) { toast(err.message, true); all.disabled = false; }
    });
    const fq = document.getElementById('fq');
    if (fq) {
      const refresh = () => { document.getElementById('tb').innerHTML = tableRows(); view.querySelectorAll('#tb [data-open]').forEach(el => el.addEventListener('click', () => openLearner(el.dataset.open))); };
      fq.addEventListener('input', e => { filt.q = e.target.value; refresh(); });
      document.getElementById('fg').addEventListener('change', e => { filt.grade = e.target.value; refresh(); });
      document.getElementById('fa').addEventListener('change', e => { filt.activity = e.target.value; refresh(); });
      document.getElementById('csv').addEventListener('click', csv);
      view.querySelectorAll('th[data-sort]').forEach(th => th.addEventListener('click', () => {
        const k = th.dataset.sort; sort.dir = sort.key === k ? -sort.dir : (['name', 'grade', 'daysInactive'].includes(k) ? 1 : -1); sort.key = k; show();
      }));
    }
    const copy = (id, src) => { const b = document.getElementById(id); if (b) b.addEventListener('click', async () => {
      const text = document.getElementById(src).value || document.getElementById(src).textContent;
      try { await navigator.clipboard.writeText(text); toast('Copied.'); } catch (_) { toast('Press Ctrl+C to copy.', true); } }); };
    copy('copy', 'lnk'); copy('copyMsg', 'msg');
    const pf = document.getElementById('profileForm');
    if (pf) pf.addEventListener('submit', async e => {
      e.preventDefault();
      try { await api('/api/school-dashboard/profile', { town: pTown.value, phone: pPhone.value, email: pEmail.value, address: pAddr.value, description: pDesc.value }); toast('School profile saved.'); await load(); }
      catch (err) { toast(err.message, true); }
    });
    const af = document.getElementById('adminForm');
    if (af) af.addEventListener('submit', async e => {
      e.preventDefault(); const s = data.school;
      try { await api('/api/school-dashboard/profile', { town: s.town, phone: s.phone, email: s.email, address: s.address, description: s.description, adminName: aName.value }); toast('Saved.'); await load(); }
      catch (err) { toast(err.message, true); }
    });
  }
  const sections = { overview, learners, requests, insights, invite, settings };
  function show() {
    if (!data) return;
    const [title, sub] = titles[page];
    document.getElementById('pageTitle').textContent = title;
    document.getElementById('pageSub').textContent = sub || todayText;
    document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('on', a.dataset.go === page));
    const badge = document.getElementById('reqCount');
    badge.hidden = !data.pending.length; badge.textContent = data.pending.length;
    view.innerHTML = sections[page]();
    bind();
  }
  async function load() {
    const err = document.getElementById('loadError');
    try { data = await api('/api/school-dashboard'); err.hidden = true; document.getElementById('sideSchool').textContent = data.school.name; show(); }
    catch (e) { err.textContent = e.message + ' Refresh the page to try again.'; err.hidden = false; view.innerHTML = ''; }
  }
  function route() {
    const key = (location.hash || '#overview').slice(1);
    page = titles[key] ? key : 'overview';
    document.body.classList.remove('menu-open'); closeDrawer(); show(); window.scrollTo(0, 0);
  }
  document.addEventListener('click', e => {
    if (e.target.closest('[data-menu]')) document.body.classList.toggle('menu-open');
    else if (e.target.closest('[data-menu-close]')) document.body.classList.remove('menu-open');
  });
  document.getElementById('drawerClose').addEventListener('click', closeDrawer);
  document.getElementById('drawerScrim').addEventListener('click', closeDrawer);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeDrawer(); });
  window.addEventListener('hashchange', route);
  loading = load().then(() => { page = titles[(location.hash || '#overview').slice(1)] ? (location.hash || '#overview').slice(1) : 'overview'; show(); });
})();
