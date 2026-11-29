NO MORE CAMPUS DEFAULT

1. Extract into your project folder (next to app.py).
2. python apply_track_fix_patch.py     -> patched app.py, auth.html, onboarding.html
3. python -m pytest -q                 -> 53 passed
4. python app.py, sign up as Individual -> class page has nothing pre-selected
5. git add -A ; git commit -m "No campus default" ; git push
