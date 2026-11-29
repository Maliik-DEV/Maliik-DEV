LOGOUT RESETS LEARNER SETUP

1. Extract into your project folder (next to app.py).
2. python apply_logout_reset_patch.py     -> "app.py patched"
3. python -m pytest -q                    -> 53 passed (if you applied the other two patches)
4. python app.py : finish setup, log out, log in -> you start at "Which class are you in?"
5. git add -A ; git commit -m "Reset learner setup on logout" ; git push

Admins, co-admins and school admins are not reset. Progress and stats are kept.
