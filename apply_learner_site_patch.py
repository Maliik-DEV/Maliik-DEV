"""Individual learner site: remove admin/school/payment-era clutter, add a welcome strip,
'My subjects first', school-join status and a help card.

Run from your project folder:   python apply_learner_site_patch.py
Safe to run twice. Nothing is written unless every step matches.
"""
import os, re, sys, shutil

ROOT = os.getcwd()
FILES = {'app': 'app.py', 'html': os.path.join('templates', 'index.html'), 'js': os.path.join('static', 'js', 'app.js')}
for p in FILES.values():
    if not os.path.exists(os.path.join(ROOT, p)):
        sys.exit(f'Run this from your project folder (missing {p}).')

def load(p):
    raw = open(os.path.join(ROOT, p), 'rb').read().decode('utf-8')
    return raw.replace('\r\n', '\n'), '\r\n' in raw

app, app_crlf = load(FILES['app'])
html, html_crlf = load(FILES['html'])
js, js_crlf = load(FILES['js'])

if 'learner_mode' in app and 'learner-strip' in html and 'MY_SUBJECT_NAMES' in js and 'serverName' in js and 'PAYMENTS_ON' in js:
    print('Already patched - nothing to do.')
    sys.exit(0)

def sub(text, old, new, label):
    if text.count(old) != 1:
        sys.exit(f"Could not apply '{label}' (found {text.count(old)} match(es), expected 1). Nothing was changed.")
    return text.replace(old, new)

def resub(text, pattern, repl, label):
    found = re.findall(pattern, text, flags=re.S)
    if len(found) != 1:
        sys.exit(f"Could not apply '{label}' (found {len(found)} match(es), expected 1). Nothing was changed.")
    return re.sub(pattern, lambda m: repl(m) if callable(repl) else repl, text, count=1, flags=re.S)

def region(text, start, end, new_fn, label):
    i = text.find(start)
    if i == -1 or text.count(start) != 1:
        sys.exit(f"Could not locate start of '{label}'. Nothing was changed.")
    j = text.find(end, i + len(start))
    if j == -1:
        sys.exit(f"Could not locate end of '{label}'. Nothing was changed.")
    return text[:i] + new_fn(text[i:j]) + text[j:]

HIDE_LEARNER = '{% if learner_mode %} hidden style="display:none"{% endif %}'
HIDE_FREE = '{% if not payments_enabled %} hidden style="display:none"{% endif %}'

# ---------------------------------------------------------------- app.py
if 'learner_mode' not in app:
    app = sub(app,
        "        admin_directory = get_admin_directory()\n",
        "        # A plain learner (not an admin / co-admin / school admin) gets the lean student site.\n"
        "        learner_mode = not (has_unlimited_access(current_user)\n"
        "                            or getattr(current_user, 'account_type', None) == 'school_admin')\n"
        "        admin_directory = [] if learner_mode else get_admin_directory()\n"
        "        my_school = None\n"
        "        if learner_mode:\n"
        "            membership = (SchoolMembership.query.filter_by(user_id=current_user.id)\n"
        "                          .order_by(SchoolMembership.requested_at.desc()).first())\n"
        "            school_row = School.query.get(membership.school_id) if membership else None\n"
        "            if school_row:\n"
        "                my_school = {'name': school_row.name, 'status': membership.status}\n",
        'home: learner mode')
    app = sub(app,
        "            admin_directory=admin_directory,\n",
        "            admin_directory=admin_directory,\n            learner_mode=learner_mode,\n            my_school=my_school,\n",
        'home: template vars')

# ---------------------------------------------------------------- index.html
if 'learner-strip' not in html:
    # 1. Schools tab only for admins / school admins
    html = region(html, '    <button data-screen="schoolsScreen"', '    <button data-screen="dashboardScreen"',
                  lambda blk: '    {% if not learner_mode %}\n' + blk.rstrip('\n') + '\n    {% endif %}\n',
                  'schools nav')

    # 2. Welcome strip + styles, top of the home screen
    STRIP = '''    {% if learner_mode %}
    <style>
      .learner-strip { background:var(--paper); border:1px solid var(--line); border-radius:16px; padding:18px 20px; margin-bottom:16px; }
      .learner-strip h2 { margin:0 0 4px; font-family:'Fraunces',serif; font-size:22px; color:var(--chalk); }
      .learner-strip p { margin:0; color:var(--muted); font-size:13.5px; }
      .learner-chips { display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; }
      .learner-chip { background:var(--bg); border:1px solid var(--line); border-radius:999px; padding:6px 12px; font-size:12.5px; font-weight:600; color:var(--ink); }
      .learner-chip.pending { background:rgba(217,166,46,.14); border-color:rgba(217,166,46,.4); }
      .learner-chip.ok { background:rgba(92,141,54,.12); border-color:rgba(92,141,54,.35); }
      .subject-toggle-btn { margin-left:10px; background:none; border:0; padding:0; font:700 12.5px inherit; color:var(--chalk); text-decoration:underline; cursor:pointer; }
      .help-card { background:var(--paper); border:1px solid var(--line); border-radius:16px; padding:18px 20px; margin:18px 0; }
      .help-card h3 { margin:0 0 6px; font-size:16px; color:var(--chalk); }
      .help-card p { margin:0; color:var(--muted); font-size:13.5px; line-height:1.55; }
    </style>
    <section class="learner-strip" aria-label="Your study summary">
      <h2>Hi, {{ profile_name }} 👋</h2>
      <p>Pick a subject to start learning, or continue where you left off.</p>
      <div class="learner-chips">
        <span class="learner-chip">🎒 {% if student_track == 'campus' %}{{ user.campus_course }} · {{ user.campus_year }}{% else %}{{ learning_level }}{% endif %}</span>
        <span class="learner-chip">📚 {{ timetable.total_subjects }} {{ 'subject' if timetable.total_subjects == 1 else 'subjects' }}</span>
        <span class="learner-chip">⏱ {{ '%g'|format(timetable.daily_hours) }} {{ 'hour' if timetable.daily_hours == 1 else 'hours' }} a day</span>
        {% if my_school %}
          {% if my_school.status == 'approved' %}<span class="learner-chip ok">🏫 {{ my_school.name }}</span>
          {% elif my_school.status == 'pending' %}<span class="learner-chip pending">🏫 {{ my_school.name }} · request pending</span>
          {% else %}<span class="learner-chip">🏫 {{ my_school.name }} · not approved</span>{% endif %}
        {% endif %}
      </div>
    </section>
    {% endif %}

'''
    html = sub(html, '    <div id="streakReminderBanner"', STRIP + '    <div id="streakReminderBanner"', 'welcome strip')

    # 3. Admins & co-admins box -> help card for learners
    HELP = '''    {% if learner_mode %}
    <section class="help-card" aria-labelledby="helpCardTitle">
      <h3 id="helpCardTitle">Need help?</h3>
      <p>Tap the chat bubble at the bottom right. Our assistant answers first, and you can ask to talk to a Mentis team member.</p>
    </section>
    {% else %}
'''
    html = region(html, '    <section class="admin-directory"', '    <div id="subjectBarsWrap">',
                  lambda blk: HELP + blk.rstrip('\n') + '\n    {% endif %}\n\n', 'admin directory')

    # 4. Settings clutter
    html = resub(html,
        r'(<div class="settings-group")(>\s*<div class="settings-row">\s*<div>\s*<div class="settings-row-label">Studying at</div>)',
        lambda m: m.group(1) + HIDE_LEARNER + m.group(2), 'settings: studying at')
    html = resub(html,
        r'(<div class="settings-row settings-row-column")(>\s*<div>\s*<div class="settings-row-label">Default level</div>)',
        lambda m: m.group(1) + HIDE_LEARNER + m.group(2), 'settings: default level')
    html = resub(html,
        r'(<div class="settings-row" style="flex-direction: column; align-items: stretch; gap: 10px;)(">\s*<div>\s*<div class="settings-row-label">Phone number</div>)',
        lambda m: m.group(1) + '{% if not payments_enabled %} display:none;{% endif %}' + m.group(2), 'settings: phone')
    html = resub(html,
        r'(<div class="settings-group")(>\s*<div class="settings-row" style="flex-direction: column; align-items: stretch; gap: 10px;">\s*<div>\s*<div class="settings-row-label">Invite friends</div>)',
        lambda m: m.group(1) + HIDE_FREE + m.group(2), 'settings: invite friends')

    # 5. tell the JS it is in learner mode
    html = sub(html,
        '     data-study-timetable="{{ timetable|tojson|forceescape }}"\n',
        '     data-study-timetable="{{ timetable|tojson|forceescape }}"\n'
        '     data-learner-mode="{{ learner_mode|default(false)|tojson|forceescape }}"\n'
        '     data-payments-enabled="{{ payments_enabled|default(false)|tojson|forceescape }}"\n',
        'appConfig attr')

# ---------------------------------------------------------------- app.js
if 'MY_SUBJECT_NAMES' not in js:
    NEW_JS = '''  /* Learners see the subjects they picked in setup first; "Show all" reveals the rest of their class list. */
  const LEARNER_MODE = (typeof appConfig !== 'undefined') && JSON.parse(appConfig.dataset.learnerMode || 'false') === true;
  const MY_SUBJECT_NAMES = (typeof STUDY_TIMETABLE !== 'undefined' && STUDY_TIMETABLE && Array.isArray(STUDY_TIMETABLE.subjects))
    ? STUDY_TIMETABLE.subjects.map(item => item.name) : [];
  const PAYMENTS_ON = (typeof appConfig !== 'undefined') && JSON.parse(appConfig.dataset.paymentsEnabled || 'false') === true;
  let showAllSubjects = false;

  function getVisibleSubjects() {
    const all = SUBJECTS_BY_LEVEL[currentLevel] || [];
    if (!LEARNER_MODE || showAllSubjects) return all;
    const mine = all.filter(subject => MY_SUBJECT_NAMES.includes(subject));
    return mine.length ? mine : all;
  }

  function filterSubjectsForLevel() {
    const all = SUBJECTS_BY_LEVEL[currentLevel] || [];
    const allowed = new Set(getVisibleSubjects());
    document.querySelectorAll('.subject-card').forEach(card => {
      card.classList.toggle('level-hidden', !allowed.has(card.dataset.subject));
    });
    document.querySelector('.subjects').classList.toggle('campus-mode', currentLevel === 'campus');
    const filtered = LEARNER_MODE && !showAllSubjects && allowed.size < all.length;
    subjectsTitle.textContent = filtered ? 'My subjects' : `${levelDisplayName(currentLevel)} subjects`;
    subjectCount.textContent = `${allowed.size} ${allowed.size === 1 ? 'subject' : 'subjects'}`;
    if (LEARNER_MODE && (filtered || showAllSubjects) && MY_SUBJECT_NAMES.length) {
      const toggle = document.createElement('button');
      toggle.type = 'button';
      toggle.className = 'subject-toggle-btn';
      toggle.textContent = filtered ? `Show all ${all.length}` : 'Show only mine';
      toggle.addEventListener('click', () => { showAllSubjects = !showAllSubjects; filterSubjectsForLevel(); });
      subjectCount.appendChild(toggle);
    }
  }

'''
    js = region(js, '  function getVisibleSubjects() {', '  /* ---------------- Navigation ---------------- */',
                lambda blk: NEW_JS, 'subject filter')

# The old browser-side "Karibu, welcome!" pop-up asked again for level and name. Setup already
# collected both (and the account has a name), so never show it again.
if 'serverName' not in js:
    js = sub(js,
        "    const seen = localStorage.getItem('clavi_visited');\n    const savedName = localStorage.getItem('clavi_user_name');\n",
        "    const seen = localStorage.getItem('clavi_visited');\n"
        "    const serverName = (typeof ACCOUNT_NAME === 'string') ? ACCOUNT_NAME.trim() : '';\n"
        "    const savedName = localStorage.getItem('clavi_user_name') || serverName;\n",
        'welcome: server name')
    js = sub(js,
        "    } else {\n      localStorage.setItem('clavi_visited', 'true');\n      showWelcomeBackToast(savedName);\n    }\n  })();",
        "    } else {\n"
        "      if (!localStorage.getItem('clavi_user_name')) localStorage.setItem('clavi_user_name', savedName);\n"
        "      localStorage.setItem('clavi_visited', 'true');\n"
        "      if (seen) showWelcomeBackToast(serverName || savedName);\n"
        "    }\n  })();",
        'welcome: skip overlay')

# Tidy-ups: a garbled bolt icon on the Daily Challenge card, and the "bonus days" checklist item
# (bonus days only mean something once payments are on).
if '\u00e2\u0161\u00a1' in html:
    html = html.replace('\u00e2\u0161\u00a1', '\u26a1')
if 'PAYMENTS_ON ? [' not in js:
    js = sub(js,
        "      { label: 'Invite a friend for bonus days', done: invitedFriend },\n",
        "      ...(PAYMENTS_ON ? [{ label: 'Invite a friend for bonus days', done: invitedFriend }] : []),\n",
        'checklist: invite item')

# ---------------------------------------------------------------- write
def save(p, text, crlf):
    path = os.path.join(ROOT, p)
    shutil.copy2(path, path + '.bak_site')
    open(path, 'wb').write((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))
    print('patched', p, '(backup .bak_site)')

save(FILES['app'], app, app_crlf)
save(FILES['html'], html, html_crlf)
save(FILES['js'], js, js_crlf)
print('Done. Now run:  python -m pytest -q   then  python app.py')
