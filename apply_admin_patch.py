"""Run once from your project folder:  python apply_admin_patch.py
Passes the extra models/helpers the new admin site needs. Safe to run twice."""
import pathlib, sys

p = pathlib.Path('app.py')
s = p.read_text(encoding='utf-8')
if "'SchoolMembership': SchoolMembership" in s:
    print('app.py already patched - nothing to do.')
    sys.exit(0)

old_models = "'CertificateApplication': CertificateApplication, 'TeamPresence': TeamPresence,\n    },"
new_models = ("'CertificateApplication': CertificateApplication, 'TeamPresence': TeamPresence,\n"
              "        'SchoolMembership': SchoolMembership, 'TopicProgress': TopicProgress, 'UserStats': UserStats,\n    },")
old_helpers = "'call_groq': call_groq,\n        'limiter': limiter,\n    },"
new_helpers = ("'call_groq': call_groq,\n        'limiter': limiter,\n"
               "        'certificate_csrf_token': certificate_csrf_token,\n        'has_unlimited_access': has_unlimited_access,\n    },")
for old, new in ((old_models, new_models), (old_helpers, new_helpers)):
    if s.count(old) != 1:
        sys.exit('Could not find the register_admin_site(...) block in app.py. Add these by hand:\n'
                 "  models: 'SchoolMembership', 'TopicProgress', 'UserStats'\n"
                 "  helpers: 'certificate_csrf_token', 'has_unlimited_access'")
    s = s.replace(old, new)
p.write_text(s, encoding='utf-8')
print('app.py patched.')
