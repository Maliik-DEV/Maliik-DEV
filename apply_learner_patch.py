"""Run once from your project folder:  python apply_learner_patch.py
 - Signup: Individual / Join a school / Register a school (school search + join request)
 - Payments hidden behind one switch (PAYMENTS_ENABLED, off by default)
Edits app.py and templates/index.html. Safe to run twice."""
import pathlib, sys

def sub(text, old, new, label, count=1, optional=False):
    n = text.count(old)
    if n == 0 and optional:
        print(f"  skipped '{label}' (already done in your version)")
        return text
    if n != count:
        sys.exit(f"Could not apply '{label}' (found {n} match(es), expected {count}). Nothing was changed.")
    return text.replace(old, new)

app = pathlib.Path('app.py'); s = app.read_text(encoding='utf-8')
if 'PAYMENTS_ENABLED' in s:
    print('app.py already patched.')
else:
    # 1. the payments switch + template flag
    s = sub(s, "@app.context_processor\ndef inject_csrf_token():\n    return {'csrf_token': csrf_token}\n",
"""@app.context_processor
def inject_csrf_token():
    return {'csrf_token': csrf_token}


# Payments are paused while the platform is being updated. Set PAYMENTS_ENABLED=1
# in the environment to bring the trial limit, Upgrade button and M-Pesa page back.
PAYMENTS_ENABLED = os.environ.get('PAYMENTS_ENABLED', '0').strip().lower() in ('1', 'true', 'yes', 'on')


@app.context_processor
def inject_payments_flag():
    return {'payments_enabled': PAYMENTS_ENABLED}
""", 'payments flag')

    # 2. nobody is locked out while payments are off
    s = sub(s, "    def subscription_expired(self):\n        if self.account_type == 'school_admin':",
            "    def subscription_expired(self):\n        if not PAYMENTS_ENABLED:\n            return False\n        if self.account_type == 'school_admin':", 'subscription_expired', optional=True)

    # 3. public school search used by the signup page
    s = sub(s, "@app.route('/signup', methods=['GET', 'POST'])\ndef signup():",
"""@app.route('/api/public/schools')
@limiter.limit("40 per minute")
def api_public_school_search():
    \"\"\"Approved schools only; used by the 'Join a school' option on the signup page.\"\"\"
    q = (request.args.get('q') or '').strip()[:60]
    if len(q) < 2:
        return jsonify({'schools': []})
    like = '%' + q.replace('\\\\', '\\\\\\\\').replace('%', '\\\\%').replace('_', '\\\\_') + '%'
    rows = (
        School.query
        .filter(
            School.status == 'approved',
            or_(School.name.ilike(like, escape='\\\\'), School.county.ilike(like, escape='\\\\'), School.town.ilike(like, escape='\\\\')),
        )
        .order_by(func.lower(School.name)).limit(8).all()
    )
    return jsonify({'schools': [
        {'id': r.id, 'name': r.name, 'county': r.county, 'town': r.town or ''} for r in rows
    ]})


@app.route('/signup', methods=['GET', 'POST'])
def signup():""", 'school search route')

    # 4. signup accepts "join_school"
    s = sub(s, "        if account_type not in ('individual', 'school'):\n            flash('Choose whether you are registering as an individual or a school.', 'danger')",
            "        if account_type not in ('individual', 'join_school', 'school'):\n            flash('Choose whether you are joining as an individual, joining a school, or registering a school.', 'danger')", 'account types')
    s = sub(s, "        school_application = None\n        if account_type == 'school':",
"""        join_school = None
        if account_type == 'join_school':
            try:
                join_school_id = int(request.form.get('join_school_id') or 0)
            except ValueError:
                join_school_id = 0
            join_school = School.query.filter_by(id=join_school_id, status='approved').first()
            if not join_school:
                flash('Pick your school from the search results, or choose Individual.', 'danger')
                return redirect(url_for('signup', kind='join'))
            account_type = 'individual'  # a learner account; the school admin approves the membership

        school_application = None
        if account_type == 'school':""", 'join validation')
    s = sub(s, "        db.session.add(new_user)\n        db.session.flush()\n",
"""        db.session.add(new_user)
        db.session.flush()

        if join_school:
            db.session.add(SchoolMembership(school_id=join_school.id, user_id=new_user.id, status='pending'))
""", 'create membership')
    s = sub(s, "        flash(\"Your account is ready. Let's set up your learning path.\", 'success')",
"""        if join_school:
            flash(f"Your request to join {join_school.name} was sent to the school admin. Let's set up your learning path.", 'success')
        else:
            flash("Your account is ready. Let's set up your learning path.", 'success')""", 'welcome flash')

    # 5. payments off: no M-Pesa page, no reminder emails
    s = sub(s, "def pay_mpesa():\n    if request.method == 'POST':",
"""def pay_mpesa():
    if not PAYMENTS_ENABLED:
        flash('Payments are paused for now. Everything is open to you while we update Mentis.', 'warning')
        return redirect(url_for('home'))
    if request.method == 'POST':""", 'pay_mpesa guard', optional=True)
    s = sub(s, "    now = datetime.now()\n    window_end = now + timedelta(hours=hours_ahead)\n",
"""    if not PAYMENTS_ENABLED:
        return {"emails_sent": 0, "whatsapp_sent": 0, "sms_sent": 0}
    now = datetime.now()
    window_end = now + timedelta(hours=hours_ahead)
""", 'reminders guard', optional=True)

    # 6. approving a join request records the learner's school
    s = sub(s, "    membership.status = 'approved' if action == 'approve' else 'rejected'\n    membership.reviewed_at = datetime.now()\n    membership.reviewed_by_id = current_user.id\n    db.session.commit()\n    return jsonify({\"message\": f\"Join request {membership.status}.\"})",
"""    membership.status = 'approved' if action == 'approve' else 'rejected'
    membership.reviewed_at = datetime.now()
    membership.reviewed_by_id = current_user.id
    if action == 'approve':
        learner = db.session.get(User, membership.user_id)
        if learner is not None and learner.account_type == 'individual':
            learner.school_id = school.id
    db.session.commit()
    return jsonify({"message": f"Join request {membership.status}."})""", 'approve sets school_id')
    app.write_text(s, encoding='utf-8')
    print('app.py patched.')

idx = pathlib.Path('templates/index.html'); t = idx.read_text(encoding='utf-8')
if 'payments_enabled' in t and 'Learner</span>' in t:
    print('index.html already patched.')
else:
    t = sub(t, "{% if not is_admin_user and not subscription_expired %}\n      <button type=\"button\" class=\"upgrade-nav-btn\"",
            "{% if payments_enabled and not is_admin_user and not subscription_expired %}\n      <button type=\"button\" class=\"upgrade-nav-btn\"", 'upgrade button', optional=True)
    t = sub(t, "      {% elif user.is_premium %}",
"""      {% elif not payments_enabled %}
        <span class="status-tag" style="background: var(--chalk); color: var(--paper); padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; text-transform: uppercase;">Learner</span>
      {% elif user.is_premium %}""", 'status tag', optional=True)
    t = sub(t, "  <!-- ============ PRICING MODAL (opened via the Upgrade button) ============ -->",
            "  <!-- ============ PRICING MODAL (opened via the Upgrade button) ============ -->\n  {% if payments_enabled %}", 'modal open', optional=True)
    t = sub(t, "          window.location.href = '/pay-mpesa?tier=' + encodeURIComponent(tier);\n        });\n      }\n    })();\n  </script>\n\n  {% endif %}",
            "          window.location.href = '/pay-mpesa?tier=' + encodeURIComponent(tier);\n        });\n      }\n    })();\n  </script>\n  {% endif %}\n\n  {% endif %}", 'modal close', optional=True)
    t = sub(t, '''      {% else %}
        <span class="status-tag" style="background: var(--gold); color: var(--chalk); padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; text-transform: uppercase;">Free Trial</span>
      {% endif %}''', '''      {% elif payments_enabled %}
        <span class="status-tag" style="background: var(--gold); color: var(--chalk); padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; text-transform: uppercase;">Free Trial</span>
      {% else %}
        <span class="status-tag" style="background: var(--chalk); color: var(--paper); padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; text-transform: uppercase;">Learner</span>
      {% endif %}''', 'learner tag', optional=True)
    idx.write_text(t, encoding='utf-8')
    print('index.html patched.')
