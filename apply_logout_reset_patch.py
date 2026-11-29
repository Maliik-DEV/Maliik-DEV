"""Logging out sends a normal learner back to the start of setup (class -> subjects -> nickname).
Admins, co-admins and school admins are not affected. Progress and stats are kept.

Run from your project folder:   python apply_logout_reset_patch.py   (safe to run twice)
"""
import os, sys, shutil

ROOT = os.getcwd()
APP = os.path.join(ROOT, 'app.py')
if not os.path.exists(APP):
    sys.exit('Run this from your project folder (the one with app.py).')
raw = open(APP, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
src = raw.replace('\r\n', '\n')

if 'def reset_learner_setup' in src:
    print('Already patched - nothing to do.')
else:
    old = "@app.route('/logout')\n@login_required\ndef logout():\n    logout_user()\n    return redirect(url_for('login'))\n"
    if src.count(old) != 1:
        sys.exit(f"Could not find the logout route (found {src.count(old)}). Nothing was changed.")
    new = '''def reset_learner_setup(user):
    """Send a learner back to the first setup step. Keeps the nickname (pre-filled) and all progress."""
    user.onboarding_completed = False
    user.student_track = None
    user.elementary_grade = None
    user.campus_course = None
    user.campus_year = None
    user.favorite_subject = None
    user.challenging_subject = None
    user.challenging_subjects_json = None
    user.study_schedule_json = None
    user.daily_goal_minutes = None
    user.starting_topic = None


@app.route('/logout')
@login_required
def logout():
    # Normal learners redo setup (class, subjects, nickname) on their next login.
    # Admins, co-admins and school admins keep their account as it is.
    if not (has_unlimited_access(current_user) or getattr(current_user, 'account_type', None) == 'school_admin'):
        try:
            reset_learner_setup(current_user)
            db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception('Could not reset learner setup on logout')
    logout_user()
    return redirect(url_for('login'))
'''
    src = src.replace(old, new)
    shutil.copy2(APP, APP + '.bak_logout')
    open(APP, 'wb').write((src.replace('\n', '\r\n') if crlf else src).encode('utf-8'))
    print('app.py patched (backup app.py.bak_logout)')

here = os.path.dirname(os.path.abspath(__file__))
t = os.path.join(here, 'tests', 'test_logout_reset.py')
if os.path.exists(t):
    d = os.path.join(ROOT, 'tests', 'test_logout_reset.py')
    os.makedirs(os.path.dirname(d), exist_ok=True)
    if os.path.abspath(t) != os.path.abspath(d):
        shutil.copy2(t, d)
        print('added tests/test_logout_reset.py')
print('Done. Now run:  python -m pytest -q')
