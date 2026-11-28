ADMIN UPDATE: one page, panels in the middle
1) Copy these into your project (keep the same folders):
     admin_site.py
     templates/admin/shell.html
     templates/admin/panels/   (whole folder)
     static/css/admin.css
     static/js/admin_shell.js
2) From the project folder run:  python apply_admin_patch.py
3) Restart the app. Open /admin.
Optional cleanup: templates/admin/dashboard.html, templates/site_base.html and static/css/sites.css are no longer used.
Product name: edit BRAND at the top of admin_site.py (or set BRAND_NAME in the environment).
