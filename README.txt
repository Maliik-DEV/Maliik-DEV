LEARNER SIGNUP UPDATE
1) Copy into your project (same folders):  templates/auth.html   admin_site.py
2) From the project folder run:  python apply_learner_patch.py
3) Restart. Open /signup.

Payments are OFF by default. To bring them back later, set the environment variable PAYMENTS_ENABLED=1 on Render.
(admin_site.py here is the latest version of the admin update, so use it even if you already installed that one.)
