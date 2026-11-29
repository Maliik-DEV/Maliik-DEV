"""Applies all four learner updates in the right order and checks each one landed.

Run from your project folder (the one with app.py):   python apply_all.py
Safe to run again. Backups are kept next to each changed file.
"""
import os, subprocess, sys

ROOT = os.getcwd()
HERE = os.path.dirname(os.path.abspath(__file__))
if not os.path.exists(os.path.join(ROOT, 'app.py')):
    sys.exit('Run this from your project folder (the one with app.py).')

STEPS = [
    ('1/4 Setup flow (class > subjects > nickname)', 'apply_individual_patch.py'),
    ('2/4 Lean learner site', 'apply_learner_site_patch.py'),
    ('3/4 Logout restarts setup', 'apply_logout_reset_patch.py'),
    ('4/4 No Campus default', 'apply_track_fix_patch.py'),
]
for label, script in STEPS:
    print(f'\n== {label}')
    r = subprocess.run([sys.executable, os.path.join(HERE, script)], cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f'\nStopped at "{label}". Fix the message above (or paste it to me) and run again.')

def has(path, text):
    p = os.path.join(ROOT, path)
    return os.path.exists(p) and text in open(p, encoding='utf-8', errors='ignore').read()

checks = [
    ('setup steps in app.py', has('app.py', 'ONBOARDING_ALL_STEPS')),
    ('learner mode in app.py', has('app.py', 'learner_mode')),
    ('logout reset in app.py', has('app.py', 'def reset_learner_setup')),
    ('no campus default in app.py', has('app.py', 'chosen in the class step of setup')),
    ('new setup page', has(os.path.join('templates', 'onboarding.html'), 'Which class are you in?')),
    ('lean learner home', has(os.path.join('templates', 'index.html'), 'learner-strip')),
    ('my subjects in app.js', has(os.path.join('static', 'js', 'app.js'), 'MY_SUBJECT_NAMES')),
    ('signup ignores old campus choice', has(os.path.join('templates', 'auth.html'), 'var savedTrack = null')),
]
print('\n== Check')
ok = True
for name, passed in checks:
    print(('  OK      ' if passed else '  MISSING ') + name)
    ok = ok and passed
print('\nAll four updates are in. Now run:  python -m pytest -q' if ok else '\nSomething is MISSING above. Paste this whole output to me.')
