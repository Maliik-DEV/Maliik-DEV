"""Stop defaulting new learners to Campus.

The old landing page remembered a 'campus' choice in the browser and signup sent it to the server,
so new learners arrived at the class step with Campus already selected. The class step now decides.

Run from your project folder:   python apply_track_fix_patch.py   (safe to run twice)
"""
import os, re, sys, shutil

ROOT = os.getcwd()
FILES = {'app': 'app.py', 'auth': os.path.join('templates', 'auth.html'), 'onb': os.path.join('templates', 'onboarding.html')}
for p in FILES.values():
    if not os.path.exists(os.path.join(ROOT, p)):
        sys.exit(f'Run this from your project folder (missing {p}).')

def load(p):
    raw = open(os.path.join(ROOT, p), 'rb').read().decode('utf-8')
    return raw.replace('\r\n', '\n'), '\r\n' in raw

def sub(text, old, new, label):
    if text.count(old) != 1:
        sys.exit(f"Could not apply '{label}' (found {text.count(old)} match(es), expected 1). Nothing was changed.")
    return text.replace(old, new)

app, app_crlf = load(FILES['app'])
auth, auth_crlf = load(FILES['auth'])
onb, onb_crlf = load(FILES['onb'])
changed = []

# 1. signup never presets a track; the class step decides
OLD = "            student_track=student_track if account_type == 'individual' else None,\n"
if OLD in app:
    app = sub(app, OLD, "            student_track=None,  # chosen in the class step of setup\n", 'signup track')
    changed.append('app')

# 2. level step: only fall back to the saved track for the admin path editor
OLD = "going_campus = choice == 'campus' or (not choice and current_user.student_track == 'campus')"
if OLD in app:
    app = sub(app, OLD,
              "going_campus = choice == 'campus' or (not choice and admin_path_editor and current_user.student_track == 'campus')",
              'level campus rule')
    if 'app' not in changed: changed.append('app')

# 3. signup page ignores the remembered browser choice (it made the page say 'Start Acing Your Units')
OLD = "var savedTrack = localStorage.getItem('clavi_student_type');"
if OLD in auth:
    auth = sub(auth, OLD, "var savedTrack = null; // class is chosen in setup now", 'auth savedTrack')
    changed.append('auth')

# 4. class page: Campus is pre-selected only if the learner really chose it before
OLD = "{% if user.student_track == 'campus' %}checked{% endif %} required><span>Campus student</span>"
if OLD in onb:
    onb = sub(onb, OLD,
              "{% if user.student_track == 'campus' and (user.campus_course or admin_path_editor) %}checked{% endif %} required><span>Campus student</span>",
              'campus pill')
    changed.append('onb')

if not changed:
    print('Already patched - nothing to do.')
    sys.exit(0)

def save(p, text, crlf):
    path = os.path.join(ROOT, p)
    shutil.copy2(path, path + '.bak_track')
    open(path, 'wb').write((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))
    print('patched', p)

if 'app' in changed: save(FILES['app'], app, app_crlf)
if 'auth' in changed: save(FILES['auth'], auth, auth_crlf)
if 'onb' in changed: save(FILES['onb'], onb, onb_crlf)
print('Done. Now run:  python -m pytest -q')
