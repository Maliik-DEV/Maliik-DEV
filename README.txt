INDIVIDUAL LEARNER SITE UPDATE

Run AFTER the individual setup patch.

1. Extract this zip into your project folder (next to app.py).
2. python apply_learner_site_patch.py     -> "patched app.py / index.html / app.js"
3. python -m pytest -q                    -> 50 passed
4. python app.py, sign up as Individual and look around.
5. git add -A ; git commit -m "Lean learner site" ; git push

Backups are kept as *.bak_site. Admins, co-admins and school admins keep their tools.
