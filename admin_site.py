"""Admin site (owner admin + co-admins): one page, many panels.

The sidebar stays put. Clicking a section loads only that section into the
middle of the page (no new page, no "back" trip).

How it works
  /admin                 the shell (sidebar + topbar + the Dashboard panel)
  /admin/panel/<name>    an HTML fragment for one section, fetched by
                         static/js/admin_shell.js and dropped into the middle
  /admin#students        deep links use the URL hash, so Back/Forward work

The old stand-alone pages (/admin/users, /admin/schools, /admin/certificates,
/admin/analytics, /admin/mpesa-requests) now redirect to the matching panel.
Their POST actions (approve, reject, issue ...) are unchanged.

Everything here only reads data, except the AdminLesson table that records the
admin's own Brainstorming lessons so Performance can track them.
"""
import os
from datetime import datetime, timedelta

from flask import render_template, redirect, url_for, flash, request, jsonify, abort, get_flashed_messages
from flask_login import login_required, current_user
from sqlalchemy import func, or_

# Change the product name in ONE place (or set BRAND_NAME in the environment).
BRAND = os.environ.get('BRAND_NAME', 'Mentis')

# The admin learns on the 8-4-4 secondary system (Form 1-4), separate from the students' CBC grades.
FORMS = ['Form 1', 'Form 2', 'Form 3', 'Form 4']
BRAINSTORM_SUBJECTS = [
    'Mathematics', 'English', 'Kiswahili', 'Integrated Science', 'Biology', 'Chemistry',
    'Physics', 'Geography', 'History', 'CRE', 'IRE', 'Business Studies', 'Computer Studies',
]

# name -> (label, subtitle, owner_only)
SECTIONS = {
    'dashboard':    ('School Overview', 'Everything happening on {brand} today', False),
    'students':     ('Students', 'Everyone learning on {brand}', True),
    'attendance':   ('Attendance', 'Who showed up and studied', False),
    'academics':    ('Academics', 'Exam results and how learners are doing', False),
    'certificates': ('Certificates', 'Campus certificate applications', False),
    'finance':      ('Finance', 'M-Pesa requests and revenue', False),
    'teachers':     ('Teachers', 'Teachers and school administrators', True),
    'schools':      ('Schools', 'Track every school on {brand}', True),
    'performance':  ('My Performance', 'Your own learning progress', False),
    'brainstorm':   ('Brainstorming', 'Learn a topic with the AI, then guide your team', False),
    'team':         ('Team', 'Admins and co-admins', False),
    'reports':      ('Reports', 'Signups, revenue and referrals', True),
}

# old stand-alone GET pages -> panel they now open
LEGACY_PAGES = {
    'admin_users': 'students',
    'admin_school_applications': 'schools',
    'admin_certificates': 'certificates',
    'admin_analytics': 'reports',
    'admin_mpesa_requests': 'finance',
}

TIER_LABELS = {'day': 'Day Pass', 'month': 'Monthly'}


def register_admin_site(app, db, models, helpers):
    """models:  User, PaymentLog, StudySession, ExamResult, School,
                CertificateApplication, TeamPresence
                (optional) SchoolMembership, TopicProgress, UserStats
       helpers: is_full_admin, is_co_admin, get_admin_emails, CO_ADMIN_EMAILS,
                default_display_name, call_groq, limiter
                (optional) has_unlimited_access, certificate_csrf_token
    """
    User = models['User']
    PaymentLog = models['PaymentLog']
    StudySession = models['StudySession']
    ExamResult = models['ExamResult']
    School = models['School']
    CertificateApplication = models['CertificateApplication']
    TeamPresence = models['TeamPresence']
    SchoolMembership = models.get('SchoolMembership')
    TopicProgress = models.get('TopicProgress')
    UserStats = models.get('UserStats')
    is_full_admin = helpers['is_full_admin']
    is_co_admin = helpers['is_co_admin']
    get_admin_emails = helpers['get_admin_emails']
    CO_ADMIN_EMAILS = helpers['CO_ADMIN_EMAILS']
    default_display_name = helpers['default_display_name']
    call_groq = helpers.get('call_groq')
    limiter = helpers.get('limiter')
    certificate_csrf_token = helpers.get('certificate_csrf_token')

    def _limit(rule):
        return limiter.limit(rule) if limiter else (lambda f: f)

    # ---------------------------------------------------------------- models
    class AdminLesson(db.Model):
        """One Brainstorming lesson an admin started (for the Performance panel)."""
        __tablename__ = 'admin_lesson'
        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
        grade = db.Column(db.String(20), nullable=False)
        subject = db.Column(db.String(100), nullable=False)
        topic = db.Column(db.String(200), nullable=True)
        created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    # --------------------------------------------------------------- helpers
    def name_of(user):
        return user.display_name or default_display_name(user.email)

    def is_admin_user(user):
        return bool(user and user.is_authenticated and (is_full_admin(user) or is_co_admin(user)))

    def pct(a, b):
        return int(round(a / b * 100)) if b else 0

    def activity_grid(days=7, rows=7):
        """Study minutes per subject for each of the last `days` days."""
        today = datetime.now().date()
        start = today - timedelta(days=days - 1)
        start_dt = datetime.combine(start, datetime.min.time())
        day_col = func.date(StudySession.created_at)
        data = (
            db.session.query(
                StudySession.subject, day_col,
                func.coalesce(func.sum(StudySession.duration_seconds), 0),
                func.count(StudySession.id),
            )
            .filter(StudySession.created_at >= start_dt)
            .group_by(StudySession.subject, day_col)
            .all()
        )
        by_subject = {}
        for subject, day, seconds, sessions in data:
            entry = by_subject.setdefault(subject, {'minutes': {}, 'sessions': 0, 'total': 0})
            minutes = int(round((seconds or 0) / 60))
            entry['minutes'][str(day)] = minutes
            entry['sessions'] += sessions or 0
            entry['total'] += minutes
        top = sorted(by_subject.items(), key=lambda kv: kv[1]['total'], reverse=True)[:rows]
        day_list = [start + timedelta(days=i) for i in range(days)]
        peak = max([m for _, e in top for m in e['minutes'].values()] or [1])
        grid = []
        for subject, entry in top:
            cells = []
            for d in day_list:
                minutes = entry['minutes'].get(d.isoformat(), 0)
                level = 0 if minutes == 0 else (1 if minutes < peak * 0.34 else (2 if minutes < peak * 0.67 else 3))
                cells.append({'minutes': minutes, 'level': level})
            grid.append({'subject': subject, 'cells': cells, 'sessions': entry['sessions'], 'total': entry['total']})
        return [d.strftime('%a') for d in day_list], grid

    def daily_active(days=14):
        """Distinct learners who studied on each of the last `days` days."""
        today = datetime.now().date()
        start = today - timedelta(days=days - 1)
        day_col = func.date(StudySession.created_at)
        rows = (
            db.session.query(day_col, func.count(func.distinct(StudySession.user_id)))
            .filter(StudySession.created_at >= datetime.combine(start, datetime.min.time()))
            .group_by(day_col).all()
        )
        counts = {str(d): c for d, c in rows}
        out = []
        for i in range(days):
            d = start + timedelta(days=i)
            out.append({'label': d.strftime('%d %b'), 'short': d.strftime('%a')[0], 'count': counts.get(d.isoformat(), 0)})
        peak = max([o['count'] for o in out] or [1]) or 1
        for o in out:
            o['height'] = max(5, round(o['count'] / peak * 100)) if o['count'] else 5
        return out

    def exam_spread(user_id=None):
        base = ExamResult.query.filter(ExamResult.percent.isnot(None))
        if user_id:
            base = base.filter(ExamResult.user_id == user_id)
        total = base.count()
        buckets = [
            ('Excellent', '#1f7a4a', base.filter(ExamResult.percent >= 80).count()),
            ('Good', '#8cc07a', base.filter(ExamResult.percent >= 60, ExamResult.percent < 80).count()),
            ('Average', '#d9a62e', base.filter(ExamResult.percent >= 40, ExamResult.percent < 60).count()),
            ('Below average', '#c4543f', base.filter(ExamResult.percent < 40).count()),
        ]
        average = base.with_entities(func.avg(ExamResult.percent)).scalar() if total else None
        rows, start = [], 0.0
        for label, color, count in buckets:
            share = (count / total * 100) if total else 0
            rows.append({'label': label, 'color': color, 'count': count, 'share': round(share), 'from': start, 'to': start + share})
            start += share
        stops = ', '.join(f"{r['color']} {r['from']:.1f}% {r['to']:.1f}%" for r in rows if r['share'] > 0)
        return {'total': total, 'average': round(average) if average is not None else None, 'rows': rows, 'gradient': stops}

    def weekly_revenue(weeks=4):
        now = datetime.now()
        out = []
        for i in range(weeks - 1, -1, -1):
            end = now - timedelta(days=7 * i)
            begin = end - timedelta(days=7)
            amount = (
                db.session.query(func.coalesce(func.sum(PaymentLog.amount), 0))
                .filter(PaymentLog.approved_at.isnot(None), PaymentLog.approved_at >= begin, PaymentLog.approved_at < end)
                .scalar()
            )
            out.append({'label': 'Wk ' + str(weeks - i), 'amount': int(amount or 0)})
        peak = max([w['amount'] for w in out] or [1]) or 1
        for w in out:
            w['height'] = max(5, round(w['amount'] / peak * 100)) if w['amount'] else 5
        return out

    def team_members():
        managed = get_admin_emails() | CO_ADMIN_EMAILS
        users = User.query.filter(or_(User.is_admin.is_(True), func.lower(User.email).in_(managed))).all()
        now = datetime.now()
        rows = []
        for user in users:
            presence = db.session.get(TeamPresence, user.id)
            online = bool(presence and presence.last_seen and (now - presence.last_seen).total_seconds() <= 15)
            rows.append({
                'name': name_of(user),
                'email': user.email,
                'role': 'Admin' if is_full_admin(user) else 'Co-admin',
                'online': online,
                'me': user.id == current_user.id,
            })
        rows.sort(key=lambda r: (r['role'] != 'Admin', r['name'].lower()))
        return rows

    def staff_ids():
        managed = get_admin_emails() | CO_ADMIN_EMAILS
        return {u.id for u in User.query.filter(or_(User.is_admin.is_(True), func.lower(User.email).in_(managed))).all()}

    def counts_by_school():
        if not SchoolMembership:
            return {}
        rows = (
            db.session.query(SchoolMembership.school_id, func.count(SchoolMembership.id))
            .filter(SchoolMembership.status == 'approved')
            .group_by(SchoolMembership.school_id).all()
        )
        return {sid: c for sid, c in rows}

    # ---------------------------------------------------------------- panels
    # Each builder returns (template, context). `owner` is True for the full admin.
    def panel_dashboard(owner):
        now = datetime.now()
        today_start = datetime.combine(now.date(), datetime.min.time())
        month_start = today_start.replace(day=1)
        week_ago = now - timedelta(days=7)
        pending_mpesa = User.query.filter_by(mpesa_status='pending').count()
        pending_schools = School.query.filter_by(status='pending').count()
        pending_certs = CertificateApplication.query.filter_by(status='pending').count()
        active_today = (
            db.session.query(func.count(func.distinct(StudySession.user_id)))
            .filter(StudySession.created_at >= today_start).scalar()
        ) or 0
        live_schools = School.query.filter_by(status='approved').count()
        team = team_members()

        attention = []
        if pending_mpesa:
            attention.append({'title': f'{pending_mpesa} M-Pesa payment{"s" if pending_mpesa != 1 else ""} to review', 'sub': 'Approve or reject so learners get access', 'go': 'finance', 'tone': 'gold'})
        if pending_schools and owner:
            attention.append({'title': f'{pending_schools} school application{"s" if pending_schools != 1 else ""} waiting', 'sub': 'Principals are waiting for approval', 'go': 'schools', 'tone': 'green'})
        if pending_certs:
            attention.append({'title': f'{pending_certs} certificate request{"s" if pending_certs != 1 else ""}', 'sub': 'Review and issue certificates', 'go': 'certificates', 'tone': 'green'})

        stats = {
            'active_today': active_today,
            'pending_total': pending_mpesa + (pending_schools if owner else 0) + pending_certs,
            'live_schools': live_schools,
            'team_total': len(team),
            'team_online': sum(1 for m in team if m['online']),
            'pending_mpesa': pending_mpesa, 'pending_schools': pending_schools, 'pending_certs': pending_certs,
        }
        revenue_weeks = []
        if owner:
            stats['total_learners'] = User.query.count()
            stats['new_week'] = User.query.filter(User.created_at.isnot(None), User.created_at >= week_ago).count()
            stats['revenue_month'] = int(
                db.session.query(func.coalesce(func.sum(PaymentLog.amount), 0))
                .filter(PaymentLog.approved_at.isnot(None), PaymentLog.approved_at >= month_start).scalar() or 0
            )
            expiring = User.query.filter(
                User.is_premium.is_(True), User.expiry_date.isnot(None),
                User.expiry_date > now, User.expiry_date <= now + timedelta(days=3),
            ).count()
            if expiring:
                attention.append({'title': f'{expiring} subscription{"s" if expiring != 1 else ""} ending in 3 days', 'sub': 'Learners who may need a reminder', 'go': 'students', 'tone': 'gold'})
            revenue_weeks = weekly_revenue()
        days, grid = activity_grid()
        return 'admin/panels/dashboard.html', dict(
            stats=stats, attention=attention, days=days, grid=grid, exams=exam_spread(),
            revenue_weeks=revenue_weeks, team=team, me_name=name_of(current_user),
        )

    def panel_students(owner):
        now = datetime.now()
        week_ago = now - timedelta(days=7)
        staff = staff_ids()
        schools = {s.id: s.name for s in School.query.filter_by(status='approved').all()}
        school_of = {}
        if SchoolMembership:
            for m in SchoolMembership.query.filter_by(status='approved').all():
                school_of[m.user_id] = schools.get(m.school_id, '')
        users = User.query.order_by(User.created_at.desc().nullslast()).all()
        rows, paid, new_count, trial, expired = [], 0, 0, 0, 0
        for u in users:
            if u.id in staff:
                continue
            if u.is_premium and u.expiry_date and u.expiry_date > now:
                status, tone = 'Paid', 'paid'
                paid += 1
            elif u.expiry_date and u.expiry_date > now:
                status, tone = 'Free trial', 'trial'
                trial += 1
            else:
                status, tone = 'Expired', 'expired'
                expired += 1
            if u.created_at and u.created_at >= week_ago:
                new_count += 1
            level = u.elementary_grade or u.campus_year or ''
            track = {'campus': 'Campus', 'highschool': 'School'}.get((u.student_track or '').lower(), '')
            rows.append({
                'name': name_of(u), 'email': u.email, 'level': level, 'track': track,
                'school': school_of.get(u.id) or schools.get(u.school_id, ''), 'status': status, 'tone': tone,
                'joined': u.created_at.strftime('%d %b %Y') if u.created_at else '-',
                'until': u.expiry_date.strftime('%d %b %Y') if u.expiry_date else '-',
            })
        return 'admin/panels/students.html', dict(
            rows=rows, total=len(rows), paid=paid, trial=trial, expired=expired, new_count=new_count)

    def panel_attendance(owner):
        now = datetime.now()
        today_start = datetime.combine(now.date(), datetime.min.time())
        week_start = today_start - timedelta(days=6)
        days, grid = activity_grid(7, rows=10)
        active_today = (
            db.session.query(func.count(func.distinct(StudySession.user_id)))
            .filter(StudySession.created_at >= today_start).scalar()
        ) or 0
        active_week = (
            db.session.query(func.count(func.distinct(StudySession.user_id)))
            .filter(StudySession.created_at >= week_start).scalar()
        ) or 0
        minutes_week = int(round((
            db.session.query(func.coalesce(func.sum(StudySession.duration_seconds), 0))
            .filter(StudySession.created_at >= week_start).scalar() or 0) / 60))
        total_learners = max(User.query.count() - len(staff_ids()), 0)
        top_rows = (
            db.session.query(User, func.coalesce(func.sum(StudySession.duration_seconds), 0).label('secs'), func.count(StudySession.id))
            .join(StudySession, StudySession.user_id == User.id)
            .filter(StudySession.created_at >= week_start)
            .group_by(User.id).order_by(func.sum(StudySession.duration_seconds).desc()).limit(8).all()
        )
        top = [{'name': name_of(u), 'minutes': int(round((secs or 0) / 60)), 'sessions': n} for u, secs, n in top_rows]
        return 'admin/panels/attendance.html', dict(
            bars=daily_active(14), days=days, grid=grid, active_today=active_today, active_week=active_week,
            minutes_week=minutes_week, rate=pct(active_week, total_learners), total_learners=total_learners, top=top)

    def panel_academics(owner):
        spread = exam_spread()
        by_subject = (
            db.session.query(ExamResult.subject, func.avg(ExamResult.percent), func.count(ExamResult.id))
            .filter(ExamResult.percent.isnot(None), ExamResult.subject.isnot(None))
            .group_by(ExamResult.subject).order_by(func.avg(ExamResult.percent).desc()).all()
        )
        by_grade = (
            db.session.query(ExamResult.grade_form, func.avg(ExamResult.percent), func.count(ExamResult.id))
            .filter(ExamResult.percent.isnot(None), ExamResult.grade_form.isnot(None))
            .group_by(ExamResult.grade_form).order_by(func.avg(ExamResult.percent).desc()).all()
        )
        recent = (
            db.session.query(ExamResult, User)
            .outerjoin(User, User.id == ExamResult.user_id)
            .order_by(ExamResult.created_at.desc().nullslast()).limit(12).all()
        )
        return 'admin/panels/academics.html', dict(
            exams=spread,
            subjects=[{'name': s, 'avg': int(round(a or 0)), 'n': n} for s, a, n in by_subject],
            grades=[{'name': g, 'avg': int(round(a or 0)), 'n': n} for g, a, n in by_grade],
            recent=[{
                'who': (r.student_name or (name_of(u) if u else 'Learner')), 'subject': r.subject or '-',
                'grade': r.grade_form or r.level or '-', 'score': f'{r.score}/{r.total_marks}' if r.total_marks else '-',
                'percent': r.percent if r.percent is not None else 0,
                'when': r.created_at.strftime('%d %b') if r.created_at else '-',
            } for r, u in recent],
        )

    def panel_certificates(owner):
        applications = (
            CertificateApplication.query.filter_by(student_track='campus')
            .order_by(CertificateApplication.submitted_at.desc()).all()
        )
        users = {u.id: u for u in User.query.filter(User.id.in_([a.user_id for a in applications])).all()} if applications else {}
        return 'admin/panels/certificates.html', dict(
            applications=applications, users=users,
            cert_csrf=certificate_csrf_token() if certificate_csrf_token else '',
            pending=sum(1 for a in applications if a.status == 'pending'),
            issued=sum(1 for a in applications if a.status == 'issued'),
        )

    def panel_finance(owner):
        now = datetime.now()
        pending = User.query.filter_by(mpesa_status='pending').order_by(User.mpesa_submitted_at.desc()).all()
        ctx = dict(requests=pending, tiers=TIER_LABELS)
        if owner:
            month_start = datetime.combine(now.date(), datetime.min.time()).replace(day=1)
            total = int(db.session.query(func.coalesce(func.sum(PaymentLog.amount), 0)).scalar() or 0)
            month = int(db.session.query(func.coalesce(func.sum(PaymentLog.amount), 0))
                        .filter(PaymentLog.approved_at.isnot(None), PaymentLog.approved_at >= month_start).scalar() or 0)
            active_paid = User.query.filter(User.is_premium.is_(True), User.expiry_date.isnot(None), User.expiry_date > now).count()
            recent = PaymentLog.query.order_by(PaymentLog.approved_at.desc().nullslast()).limit(10).all()
            emails = {u.id: u.email for u in User.query.filter(User.id.in_([p.user_id for p in recent])).all()} if recent else {}
            ctx.update(total=total, month=month, active_paid=active_paid, weeks=weekly_revenue(),
                       recent=[{'who': emails.get(p.user_id, '-'), 'tier': TIER_LABELS.get(p.tier, p.tier or '-'),
                                'amount': p.amount or 0, 'when': p.approved_at.strftime('%d %b, %H:%M') if p.approved_at else '-'} for p in recent])
        return 'admin/panels/finance.html', ctx

    def panel_teachers(owner):
        principals = User.query.filter_by(account_type='school_admin').all()
        schools = {s.id: s for s in School.query.all()}
        rows = []
        for u in principals:
            s = schools.get(u.school_id)
            rows.append({'name': name_of(u), 'email': u.email, 'school': s.name if s else '-',
                         'county': s.county if s else '-', 'phone': (s.contact_phone if s else '') or u.phone_number or '-'})
        rows.sort(key=lambda r: r['school'].lower())
        return 'admin/panels/teachers.html', dict(rows=rows)

    def panel_schools(owner):
        members = counts_by_school()
        all_schools = School.query.order_by(School.requested_at.desc()).all()
        admins = {u.id: u for u in User.query.filter(User.id.in_([s.admin_user_id for s in all_schools])).all()} if all_schools else {}
        pending = (School.query.filter(School.status == 'pending', School.badge_data.isnot(None))
                   .order_by(School.requested_at.asc()).all())
        rows = []
        for s in all_schools:
            a = admins.get(s.admin_user_id)
            rows.append({
                'id': s.id, 'name': s.name, 'county': s.county, 'town': s.town or '',
                'type': (s.school_type or '').replace('_', ' ').title(), 'status': s.status,
                'admin': a.email if a else '-', 'members': members.get(s.id, 0),
                'since': s.requested_at.strftime('%d %b %Y') if s.requested_at else '-',
            })
        counties = sorted({r['county'] for r in rows if r['county']})
        return 'admin/panels/schools.html', dict(
            rows=rows, pending=pending, applicants=admins, counties=counties,
            total=len(rows), live=sum(1 for r in rows if r['status'] == 'approved'),
            waiting=len(pending), rejected=sum(1 for r in rows if r['status'] == 'rejected'),
            students=sum(members.values()))

    def panel_performance(owner):
        me = current_user.id
        now = datetime.now()
        today = now.date()
        start = today - timedelta(days=6)
        day_col = func.date(StudySession.created_at)
        mins = {str(d): int(round((s or 0) / 60)) for d, s in (
            db.session.query(day_col, func.coalesce(func.sum(StudySession.duration_seconds), 0))
            .filter(StudySession.user_id == me, StudySession.created_at >= datetime.combine(start, datetime.min.time()))
            .group_by(day_col).all())}
        week = []
        for i in range(7):
            d = start + timedelta(days=i)
            week.append({'label': d.strftime('%a'), 'minutes': mins.get(d.isoformat(), 0)})
        peak = max([w['minutes'] for w in week] or [1]) or 1
        for w in week:
            w['height'] = max(5, round(w['minutes'] / peak * 100)) if w['minutes'] else 5
        total_minutes = int(round((db.session.query(func.coalesce(func.sum(StudySession.duration_seconds), 0))
                                   .filter(StudySession.user_id == me).scalar() or 0) / 60))
        subjects = (
            db.session.query(StudySession.subject, func.coalesce(func.sum(StudySession.duration_seconds), 0))
            .filter(StudySession.user_id == me).group_by(StudySession.subject)
            .order_by(func.sum(StudySession.duration_seconds).desc()).limit(5).all()
        )
        top_subject_minutes = max([int(round((s or 0) / 60)) for _, s in subjects] or [1]) or 1
        lessons_total = AdminLesson.query.filter_by(user_id=me).count()
        lessons_week = AdminLesson.query.filter(AdminLesson.user_id == me, AdminLesson.created_at >= datetime.combine(start, datetime.min.time())).count()
        lesson_subjects = (
            db.session.query(AdminLesson.subject, func.count(AdminLesson.id))
            .filter(AdminLesson.user_id == me).group_by(AdminLesson.subject)
            .order_by(func.count(AdminLesson.id).desc()).limit(5).all()
        )
        recent_lessons = AdminLesson.query.filter_by(user_id=me).order_by(AdminLesson.created_at.desc()).limit(6).all()
        exams = exam_spread(me)
        topics_passed = topics_taught = 0
        if TopicProgress:
            topics_passed = TopicProgress.query.filter_by(user_id=me, passed=True).count()
            topics_taught = TopicProgress.query.filter_by(user_id=me, taught=True).count()
        streak = 0
        if UserStats:
            st = db.session.get(UserStats, me)
            streak = (st.streak or 0) if st else 0
        goal = current_user.daily_goal_minutes or 0
        today_minutes = mins.get(today.isoformat(), 0)
        return 'admin/panels/performance.html', dict(
            week=week, total_minutes=total_minutes, goal=goal, today_minutes=today_minutes, goal_pct=min(100, pct(today_minutes, goal)),
            subjects=[{'name': s, 'minutes': int(round((x or 0) / 60)), 'w': max(6, pct(int(round((x or 0) / 60)), top_subject_minutes))} for s, x in subjects],
            lessons_total=lessons_total, lessons_week=lessons_week,
            lesson_subjects=[{'name': s, 'count': c} for s, c in lesson_subjects],
            recent_lessons=[{'grade': l.grade, 'subject': l.subject, 'topic': l.topic or 'Introductory topic',
                             'when': l.created_at.strftime('%d %b, %H:%M')} for l in recent_lessons],
            exams=exams, topics_passed=topics_passed, topics_taught=topics_taught, streak=streak,
        )

    def panel_brainstorm(owner):
        return 'admin/panels/brainstorm.html', dict(forms=FORMS, subjects=BRAINSTORM_SUBJECTS)

    def panel_team(owner):
        return 'admin/panels/team.html', dict(team=team_members())

    def panel_reports(owner):
        now = datetime.now()
        week_ago = now - timedelta(days=7)
        month_ago = now - timedelta(days=30)
        payments = PaymentLog.query.order_by(PaymentLog.approved_at.desc().nullslast()).all()
        referral_counts = {}
        for u in User.query.filter(User.referred_by_id.isnot(None)).all():
            referral_counts[u.referred_by_id] = referral_counts.get(u.referred_by_id, 0) + 1
        top_referrers = []
        for rid, count in sorted(referral_counts.items(), key=lambda kv: kv[1], reverse=True)[:6]:
            r = db.session.get(User, rid)
            if r:
                top_referrers.append({'name': name_of(r), 'count': count})
        return 'admin/panels/reports.html', dict(
            total_users=User.query.count(),
            new_week=User.query.filter(User.created_at.isnot(None), User.created_at >= week_ago).count(),
            active_paid=User.query.filter(User.is_premium.is_(True), User.expiry_date.isnot(None), User.expiry_date > now).count(),
            revenue_total=sum(p.amount or 0 for p in payments),
            revenue_30=sum(p.amount or 0 for p in payments if p.approved_at and p.approved_at >= month_ago),
            top_referrers=top_referrers,
        )

    BUILDERS = {
        'dashboard': panel_dashboard, 'students': panel_students, 'attendance': panel_attendance,
        'academics': panel_academics, 'certificates': panel_certificates, 'finance': panel_finance,
        'teachers': panel_teachers, 'schools': panel_schools, 'performance': panel_performance,
        'brainstorm': panel_brainstorm, 'team': panel_team, 'reports': panel_reports,
    }

    def render_panel(name):
        owner = is_full_admin(current_user)
        label, sub, owner_only = SECTIONS[name]
        meta = dict(name=name, title=label, sub=sub.format(brand=BRAND))
        if owner_only and not owner:
            return render_template('admin/panels/locked.html', meta=meta, brand=BRAND, flashes=[]), 403
        template, ctx = BUILDERS[name](owner)
        flashes = get_flashed_messages(with_categories=True)
        return render_template(template, meta=meta, owner=owner, brand=BRAND, flashes=flashes, **ctx)

    # ---------------------------------------------------------------- routes
    @app.route('/admin')
    @login_required
    def admin_dashboard():
        if not is_admin_user(current_user):
            flash('Admin access required.', 'danger')
            return redirect(url_for('home'))
        owner = is_full_admin(current_user)
        pending = {
            'finance': User.query.filter_by(mpesa_status='pending').count(),
            'certificates': CertificateApplication.query.filter_by(status='pending').count(),
            'schools': School.query.filter_by(status='pending').count() if owner else 0,
        }
        first = render_panel('dashboard')
        return render_template(
            'admin/shell.html', owner=owner, brand=BRAND, sections=SECTIONS, pending=pending,
            me_name=name_of(current_user), me_role='Owner admin' if owner else 'Co-admin',
            first_panel=first, site_home=url_for('admin_dashboard'),
            today=datetime.now().strftime('%A, %d %B %Y'),
        )

    @app.route('/admin/panel/<name>')
    @login_required
    def admin_panel(name):
        if not is_admin_user(current_user):
            abort(403)
        if name not in SECTIONS:
            abort(404)
        html = render_panel(name)
        if isinstance(html, tuple):
            return html
        resp = app.response_class(html)
        resp.headers['Cache-Control'] = 'no-store'
        return resp

    @app.route('/admin/api/badges')
    @login_required
    def admin_badges():
        if not is_admin_user(current_user):
            abort(403)
        owner = is_full_admin(current_user)
        return jsonify({
            'finance': User.query.filter_by(mpesa_status='pending').count(),
            'certificates': CertificateApplication.query.filter_by(status='pending').count(),
            'schools': School.query.filter_by(status='pending').count() if owner else 0,
        })

    @app.before_request
    def _legacy_admin_pages_open_the_panel():
        # The old stand-alone pages are replaced by panels. POST actions are untouched.
        if request.method == 'GET' and request.endpoint in LEGACY_PAGES:
            if current_user.is_authenticated and is_admin_user(current_user):
                return redirect(url_for('admin_dashboard') + '#' + LEGACY_PAGES[request.endpoint])
        return None

    @app.route('/api/admin/brainstorm', methods=['POST'])
    @login_required
    @_limit("20 per minute")
    def admin_brainstorm():
        if not is_admin_user(current_user):
            return jsonify({'error': 'Admin access required.'}), 403

        data = request.get_json(silent=True) or {}
        grade = str(data.get('grade') or data.get('form') or '').strip()
        subject = str(data.get('subject') or '').strip()
        message = str(data.get('message') or '').strip()

        if grade not in FORMS:
            return jsonify({'error': 'Choose Form 1, 2, 3 or 4.'}), 400
        if not subject:
            return jsonify({'error': 'Choose a subject.'}), 400
        if not message:
            return jsonify({'error': 'Enter a question or topic.'}), 400
        if not call_groq:
            return jsonify({'error': 'The AI service is not available.'}), 503

        history = data.get('messages', [])
        if not isinstance(history, list):
            history = []

        system_prompt = (
            f"You are {BRAND}, an experienced Kenyan secondary-school teacher helping a school administrator learn and teach. "
            f"The class level is {grade} on the Kenyan 8-4-4 secondary system. The subject is {subject}. "
            "Explain concepts in a clear, practical, adult-to-adult way, while keeping all content accurate for "
            f"the {grade} Kenyan 8-4-4 secondary syllabus. Use worked examples, key definitions, teaching points, "
            "common learner misconceptions, and a short classroom activity. Teach in small steps and end with a "
            "question or prompt for the administrator. Do not claim to replace the official syllabus or textbook."
        )
        groq_messages = [{'role': 'system', 'content': system_prompt}]
        for item in history[-12:]:
            if not isinstance(item, dict):
                continue
            role = 'assistant' if item.get('role') == 'assistant' else 'user'
            content = str(item.get('content') or '').strip()
            if content:
                groq_messages.append({'role': role, 'content': content[:4000]})
        groq_messages.append({'role': 'user', 'content': message[:4000]})
        try:
            answer = call_groq(groq_messages, max_tokens=1800)
        except RuntimeError as exc:
            return jsonify({'error': str(exc)}), 502

        # Remember the lesson (only the first message of a chat) for the Performance panel.
        if not history:
            try:
                db.session.add(AdminLesson(user_id=current_user.id, grade=grade, subject=subject[:100], topic=message[:200]))
                db.session.commit()
            except Exception as exc:  # never block the lesson over bookkeeping
                db.session.rollback()
                app.logger.warning(f'Could not record admin lesson: {exc}')
        return jsonify({'answer': answer})
