r"""Dashboard 'Daily study plan': ask how much time a learner can study each day, split it equally
across the subjects they take, and let them start a countdown per subject with today's progress.

Run from your project folder AFTER the other learner updates:   python apply_study_plan_patch.py
Safe to run twice. Nothing is written unless every step matches.
"""
import os, sys, shutil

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

if 'def study_plan_confirmed' in app and 'dailyPlanCard' in html and 'renderDailyPlan' in js:
    print('Already patched - nothing to do.')
    sys.exit(0)

def sub(text, old, new, label):
    if text.count(old) != 1:
        sys.exit(f"Could not apply '{label}' (found {text.count(old)} match(es), expected 1). "
                 f"Did you run apply_all.py first? Nothing was changed.")
    return text.replace(old, new)

# ------------------------------------------------------------------ app.py
if 'def study_plan_confirmed' not in app:
    app = sub(app,
        "def save_study_schedule(user, form):\n",
        '''def study_plan_confirmed(user):
    """True once the learner has chosen their own daily study time."""
    try:
        saved = json.loads(user.study_schedule_json or '{}')
    except (TypeError, json.JSONDecodeError):
        return False
    return isinstance(saved, dict) and bool(saved.get('planned'))


def save_study_schedule(user, form):
''', 'plan helper')
    app = sub(app,
        "        'subjects': selected,\n        'daily_hours': daily_hours,\n    })\n    user.daily_goal_minutes = int(daily_hours * 60)\n",
        "        'subjects': selected,\n        'daily_hours': daily_hours,\n        'planned': True,\n    })\n    user.daily_goal_minutes = int(daily_hours * 60)\n",
        'timetable page marks plan chosen')
    app = sub(app,
        "def current_promotion_level(user):\n",
        '''@app.route('/api/study-plan', methods=['POST'])
@login_required
def api_study_plan():
    """Save how long the learner can study each day; it is shared equally across their subjects."""
    data = request.get_json(silent=True) or {}
    try:
        daily_hours = float(data.get('dailyHours'))
    except (TypeError, ValueError):
        return jsonify({"error": "Choose how long you can study each day."}), 400
    if daily_hours < 0.5 or daily_hours > 12 or daily_hours * 2 != int(daily_hours * 2):
        return jsonify({"error": "Choose between 30 minutes and 12 hours, in half-hour steps."}), 400
    if not onboarding_subject_choices(current_user):
        return jsonify({"error": "Choose your class and subjects first."}), 400

    schedule = study_schedule_for_user(current_user)
    current_user.study_schedule_json = json.dumps({
        'version': 2,
        'mode': schedule['mode'],
        'subjects': schedule['subjects'],
        'daily_hours': daily_hours,
        'planned': True,
    })
    current_user.daily_goal_minutes = int(daily_hours * 60)
    db.session.commit()
    plan = study_timetable_for_user(current_user)
    return jsonify({
        "dailyHours": plan['daily_hours'],
        "totalSubjects": plan['total_subjects'],
        "subjects": plan['subjects'],
    })


def current_promotion_level(user):
''', 'plan api')
    app = sub(app,
        "            learner_mode=learner_mode,\n            my_school=my_school,\n",
        "            learner_mode=learner_mode,\n            my_school=my_school,\n            plan_confirmed=study_plan_confirmed(current_user),\n",
        'home: plan flag')

# ------------------------------------------------------------------ index.html
CARD = '''
    <section class="plan-card" id="dailyPlanCard" aria-labelledby="planTitle">
      <style>
        .plan-card { background:var(--paper); border:1px solid var(--line); border-radius:18px; padding:20px; margin:0 0 18px; }
        .plan-head { display:flex; justify-content:space-between; gap:12px; align-items:flex-start; }
        .plan-eyebrow { font-size:11px; font-weight:700; letter-spacing:.08em; color:var(--muted); }
        .plan-card h3 { margin:4px 0 4px; font-family:'Fraunces',serif; font-size:21px; color:var(--chalk); }
        .plan-card p { margin:0; color:var(--muted); font-size:13.5px; line-height:1.5; }
        .plan-link { background:none; border:0; padding:0; font:700 13px inherit; color:var(--chalk); text-decoration:underline; cursor:pointer; white-space:nowrap; }
        .plan-chips { display:flex; flex-wrap:wrap; gap:8px; margin:16px 0 4px; }
        .plan-chip, .plan-other, .plan-start { width:auto; flex:0 0 auto; }
        .plan-chip { border:1px solid var(--line); background:var(--bg); color:var(--ink); border-radius:999px; padding:9px 15px; font:600 14px inherit; cursor:pointer; }
        .plan-chip[aria-pressed="true"] { background:var(--chalk); color:#fff; border-color:var(--chalk); }
        .plan-other { border:1px solid var(--line); background:var(--bg); color:var(--ink); border-radius:999px; padding:9px 12px; font:600 14px inherit; }
        .plan-other.on { border-color:var(--chalk); box-shadow:inset 0 0 0 1px var(--chalk); }
        .plan-split { margin:14px 0 0; padding:12px 14px; border-radius:12px; background:var(--bg); border:1px dashed var(--line); font-size:14px; color:var(--ink); }
        .plan-split strong { color:var(--chalk); }
        .plan-split-list { display:flex; flex-wrap:wrap; gap:6px; margin-top:8px; }
        .plan-split-list span { font-size:12.5px; background:var(--paper); border:1px solid var(--line); border-radius:999px; padding:4px 10px; }
        .plan-save { margin-top:14px; width:100%; border:0; border-radius:12px; min-height:48px; background:var(--chalk); color:#fff; font:700 15px inherit; cursor:pointer; }
        .plan-save:disabled { opacity:.6; cursor:default; }
        .plan-error { color:#b3412b; font-size:13px; margin-top:8px; }
        .plan-total { display:flex; justify-content:space-between; gap:10px; margin:16px 0 8px; font-size:14px; }
        .plan-bar { height:8px; border-radius:6px; background:var(--line); overflow:hidden; }
        .plan-bar > span { display:block; height:100%; width:0; background:#79a83a; border-radius:inherit; transition:width .4s; }
        .plan-subject { display:grid; grid-template-columns:1fr auto; gap:6px 12px; align-items:center; padding:12px 0; border-top:1px solid var(--line); }
        .plan-subject:first-child { border-top:0; }
        .plan-subject strong { font-size:14.5px; color:var(--ink); }
        .plan-subject small { display:block; color:var(--muted); font-size:12.5px; margin-top:2px; }
        .plan-subject .plan-bar { grid-column:1 / -1; height:6px; }
        .plan-start { border:1px solid var(--chalk); background:transparent; color:var(--chalk); border-radius:999px; padding:8px 16px; font:700 13px inherit; cursor:pointer; }
        .plan-start.done { background:rgba(92,141,54,.14); border-color:rgba(92,141,54,.4); color:var(--ink); }
        .plan-nudge { cursor:pointer; background:var(--chalk) !important; color:#fff !important; border-color:var(--chalk) !important; font-family:inherit; }
      </style>
      <div class="plan-head">
        <div>
          <span class="plan-eyebrow">DAILY STUDY PLAN</span>
          <h3 id="planTitle">How much time can you study each day?</h3>
          <p id="planSub"></p>
        </div>
        <button type="button" class="plan-link" id="planChange" hidden>Change</button>
      </div>
      <div id="planPicker">
        <div class="plan-chips" id="planChips" role="group" aria-label="Daily study time"></div>
        <div class="plan-split" id="planSplit" aria-live="polite"></div>
        <div class="plan-error" id="planError" role="alert" hidden></div>
        <button type="button" class="plan-save" id="planSave">Save my plan</button>
      </div>
      <div id="planSchedule" hidden>
        <div class="plan-total"><strong id="planTotal"></strong><span id="planStudied"></span></div>
        <div class="plan-bar" aria-hidden="true"><span id="planOverallBar"></span></div>
        <div id="planSubjects"></div>
      </div>
    </section>
'''
if 'dailyPlanCard' not in html:
    html = sub(html,
        '      <div class="dashboard-hero-mark" aria-hidden="true"><span>✦</span><small>Keep going</small></div>\n    </header>\n',
        '      <div class="dashboard-hero-mark" aria-hidden="true"><span>✦</span><small>Keep going</small></div>\n    </header>\n' + CARD,
        'dashboard plan card')
    html = sub(html,
        '     data-payments-enabled="{{ payments_enabled|default(false)|tojson|forceescape }}"\n',
        '     data-payments-enabled="{{ payments_enabled|default(false)|tojson|forceescape }}"\n'
        '     data-plan-confirmed="{{ plan_confirmed|default(false)|tojson|forceescape }}"\n',
        'appConfig plan flag')
    html = sub(html,
        "<span class=\"learner-chip\">⏱ {{ '%g'|format(timetable.daily_hours) }} {{ 'hour' if timetable.daily_hours == 1 else 'hours' }} a day</span>\n",
        "{% if plan_confirmed %}<span class=\"learner-chip\">⏱ {{ '%g'|format(timetable.daily_hours) }} {{ 'hour' if timetable.daily_hours == 1 else 'hours' }} a day</span>\n"
        "        {% else %}<button type=\"button\" class=\"learner-chip plan-nudge\" data-open-screen=\"dashboardScreen\">⏱ Set your daily study time →</button>{% endif %}\n",
        'welcome strip nudge')

# ------------------------------------------------------------------ app.js
PLAN_JS = '''  /* ---------------- Daily study plan card (Dashboard) ---------------- */
  const PLAN_CONFIRMED = (typeof appConfig !== 'undefined') && JSON.parse(appConfig.dataset.planConfirmed || 'false') === true;
  const PLAN_CHOICES = [0.5, 1, 1.5, 2, 3, 4];
  let planPicking = !PLAN_CONFIRMED;
  let planHours = Number(STUDY_TIMETABLE.daily_hours) || 1;
  let planLastStudy = null;

  function planHoursLabel(hours) {
    if (hours < 1) return `${Math.round(hours * 60)} min`;
    return `${hours % 1 ? hours.toFixed(1) : hours} ${hours === 1 ? 'hr' : 'hrs'}`;
  }
  function planMinutes(value) {
    const rounded = Math.round(value * 10) / 10;
    return `${rounded % 1 ? rounded.toFixed(1) : rounded} min`;
  }

  function renderDailyPlan(study) {
    const card = document.getElementById('dailyPlanCard');
    if (!card) return;
    if (study) planLastStudy = study;
    const names = STUDY_TIMETABLE.subjects.map(item => item.name);
    const count = names.length || 1;
    const picker = document.getElementById('planPicker');
    const schedule = document.getElementById('planSchedule');
    const change = document.getElementById('planChange');
    const title = document.getElementById('planTitle');
    const sub = document.getElementById('planSub');
    picker.hidden = !planPicking;
    schedule.hidden = planPicking;
    change.hidden = planPicking || !PLAN_CONFIRMED;

    if (planPicking) {
      title.textContent = 'How much time can you study each day?';
      sub.textContent = `We will share your time equally across your ${count} ${count === 1 ? 'subject' : 'subjects'}.`;
      const chips = document.getElementById('planChips');
      const isPreset = PLAN_CHOICES.includes(planHours);
      chips.innerHTML = PLAN_CHOICES.map(h =>
        `<button type="button" class="plan-chip" data-hours="${h}" aria-pressed="${h === planHours}">${planHoursLabel(h)}</button>`
      ).join('') + `<select class="plan-other${isPreset ? '' : ' on'}" id="planOther" aria-label="Other amount of time">
          <option value="">Other…</option>
          ${Array.from({ length: 24 }, (_, i) => (i + 1) / 2).map(h =>
            `<option value="${h}" ${!isPreset && h === planHours ? 'selected' : ''}>${planHoursLabel(h)}</option>`).join('')}
        </select>`;
      chips.querySelectorAll('.plan-chip').forEach(btn => btn.addEventListener('click', () => {
        planHours = Number(btn.dataset.hours);
        renderDailyPlan();
      }));
      document.getElementById('planOther').addEventListener('change', event => {
        if (event.target.value) { planHours = Number(event.target.value); renderDailyPlan(); }
      });
      const each = planHours * 60 / count;
      document.getElementById('planSplit').innerHTML =
        `<strong>${planHoursLabel(planHours)}</strong> ÷ ${count} ${count === 1 ? 'subject' : 'subjects'} = <strong>${planMinutes(each)} each</strong>` +
        `<div class="plan-split-list">${names.map(n => `<span>${escapeHtml(n)} · ${planMinutes(each)}</span>`).join('')}</div>`;
    } else {
      title.textContent = 'Your study plan for today';
      sub.textContent = 'Tap Start on a subject to run its countdown. Time you finish is saved here.';
      const total = Number(STUDY_TIMETABLE.daily_hours) || planHours;
      const goalSeconds = Math.round(total * 3600);
      const bySubject = {};
      let studiedSeconds = 0;
      ((planLastStudy && planLastStudy.subjects) || []).forEach(item => { bySubject[item.subject] = item.seconds; studiedSeconds += item.seconds; });
      document.getElementById('planTotal').textContent = `${planHoursLabel(total)} a day · ${count} ${count === 1 ? 'subject' : 'subjects'}`;
      document.getElementById('planStudied').textContent = `${formatStudyDuration(studiedSeconds)} done today`;
      document.getElementById('planOverallBar').style.width = `${Math.min(100, Math.round(studiedSeconds / goalSeconds * 100))}%`;
      document.getElementById('planSubjects').innerHTML = STUDY_TIMETABLE.subjects.map(item => {
        const allocated = Math.round(Number.parseFloat(item.minutes) * 60);
        const done = bySubject[item.name] || 0;
        const pct = allocated ? Math.min(100, Math.round(done / allocated * 100)) : 0;
        return `<div class="plan-subject">
            <div><strong>${escapeHtml(item.name)}</strong><small>${escapeHtml(item.minutes)} today · ${formatStudyDuration(done)} done</small></div>
            <button type="button" class="plan-start${pct >= 100 ? ' done' : ''}" data-subject="${escapeHtml(item.name)}">${pct >= 100 ? 'Done ✓ Again' : 'Start'}</button>
            <div class="plan-bar" aria-hidden="true"><span style="width:${pct}%"></span></div>
          </div>`;
      }).join('');
      document.querySelectorAll('#planSubjects .plan-start').forEach(btn => btn.addEventListener('click', () => {
        showScreen('homeScreen');
        openSubjectChat(btn.dataset.subject);
      }));
    }
  }

  const planSaveBtn = document.getElementById('planSave');
  if (planSaveBtn) {
    planSaveBtn.addEventListener('click', async () => {
      const error = document.getElementById('planError');
      error.hidden = true;
      planSaveBtn.disabled = true;
      planSaveBtn.textContent = 'Saving…';
      try {
        const response = await fetch('/api/study-plan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ dailyHours: planHours }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not save your plan.');
        try { sessionStorage.setItem('reopenDashboard', '1'); } catch (_) {}
        location.reload();
      } catch (err) {
        error.textContent = err.message;
        error.hidden = false;
        planSaveBtn.disabled = false;
        planSaveBtn.textContent = 'Save my plan';
      }
    });
    document.getElementById('planChange').addEventListener('click', () => {
      planPicking = true;
      planHours = Number(STUDY_TIMETABLE.daily_hours) || 1;
      renderDailyPlan();
    });
  }
  document.querySelectorAll('[data-open-screen]').forEach(btn => btn.addEventListener('click', () => showScreen(btn.dataset.openScreen)));
  renderDailyPlan(null);
  window.addEventListener('load', () => {
    try {
      if (sessionStorage.getItem('reopenDashboard') === '1') {
        sessionStorage.removeItem('reopenDashboard');
        showScreen('dashboardScreen');
      }
    } catch (_) {}
  });

'''
if 'renderDailyPlan' not in js:
    js = sub(js, "  function escapeHtml(str) {\n", PLAN_JS + "  function escapeHtml(str) {\n", 'plan js')
    js = sub(js,
        "  function renderStudySummary(study) {\n    if (!study) return;\n",
        "  function renderStudySummary(study) {\n    renderDailyPlan(study);\n    if (!study) return;\n",
        'hook study summary')

def save(p, text, crlf):
    path = os.path.join(ROOT, p)
    shutil.copy2(path, path + '.bak_plan')
    open(path, 'wb').write((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))
    print('patched', p, '(backup .bak_plan)')

save(FILES['app'], app, app_crlf)
save(FILES['html'], html, html_crlf)
save(FILES['js'], js, js_crlf)

here = os.path.dirname(os.path.abspath(__file__))
t = os.path.join(here, 'tests', 'test_study_plan.py')
if os.path.exists(t):
    d = os.path.join(ROOT, 'tests', 'test_study_plan.py')
    os.makedirs(os.path.dirname(d), exist_ok=True)
    if os.path.abspath(t) != os.path.abspath(d):
        shutil.copy2(t, d)
        print('added tests/test_study_plan.py')
print('Done. Now run:  python -m pytest -q   then  python app.py')
