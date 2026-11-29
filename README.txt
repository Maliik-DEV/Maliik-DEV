INDIVIDUAL LEARNER SETUP  (class -> subjects -> nickname -> app)

1. Extract this zip INTO your project folder (next to app.py).
2. In PowerShell, from the project folder:
     python apply_individual_patch.py
   It says "app.py patched" (and a backup app.py.bak_individual is kept).
3. python -m pytest -q      -> should say 50 passed
4. python app.py, sign up as Individual and walk through the 3 steps.
5. git add -A ; git commit -m "Individual learner setup" ; git push

Files: apply_individual_patch.py, templates/onboarding.html, tests/test_individual_onboarding.py
