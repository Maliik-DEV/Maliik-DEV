r"""Creates a DEMO school with fake learners so you can see the school dashboard.

    python seed_demo_school.py            create (or refresh) the demo
    python seed_demo_school.py --remove   delete the demo again

Then open the app in a private/incognito window and log in as:
    email:    demo.school@example.test
    password: DemoSchool#2026
Run it on your LOCAL database only. Your normal (admin) login is untouched.
"""
import sys
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
import app as a

DOMAIN = '@example.test'
ADMIN_EMAIL = 'demo.school' + DOMAIN
PASSWORD = 'DemoSchool#2026'
SCHOOL_NAME = 'Demo Academy'

LEARNERS = [  # name, grade, [(subject, out of 5), ...], days since last active (None = never)
    ('Amina', 'Grade 8', [('Mathematics', 5), ('English', 4), ('Mathematics', 4)], 0),
    ('Brian', 'Grade 7', [('Mathematics', 1), ('Science and Technology', 2)], 5),
    ('Cheri', 'Grade 8', [('English', 4), ('Kiswahili', 3)], 1),
    ('David', 'Grade 9', [('Mathematics', 3), ('Social Studies', 2), ('English', 3)], 2),
    ('Esther', 'Grade 7', [], None),
    ('Farid', 'Grade 9', [('Mathematics', 2), ('Mathematics', 1)], 9),
    ('Grace', 'Grade 8', [('Kiswahili', 5), ('English', 5)], 0),
]
PENDING = [('Hassan', 'Grade 6'), ('Imani', 'Grade 7')]


def remove():
    users = a.User.query.filter(a.User.email.like('%' + DOMAIN)).all()
    ids = [u.id for u in users]
    if ids:
        a.PracticeResult.query.filter(a.PracticeResult.user_id.in_(ids)).delete(synchronize_session=False)
        a.StudySession.query.filter(a.StudySession.user_id.in_(ids)).delete(synchronize_session=False)
        a.SchoolMembership.query.filter(a.SchoolMembership.user_id.in_(ids)).delete(synchronize_session=False)
        school_ids = [x.id for x in a.School.query.filter(a.School.admin_user_id.in_(ids)).all()]
        if school_ids:
            a.SchoolClass.query.filter(a.SchoolClass.school_id.in_(school_ids)).delete(synchronize_session=False)
        a.School.query.filter(a.School.admin_user_id.in_(ids)).delete(synchronize_session=False)
        a.UserStats.query.filter(a.UserStats.user_id.in_(ids)).delete(synchronize_session=False)
        for u in users:
            a.db.session.delete(u)
    a.db.session.commit()
    return len(ids)


def make_user(email, name, grade, account_type='individual'):
    u = a.User(email=email, password_hash=generate_password_hash(PASSWORD), email_verified=True,
               account_type=account_type, display_name=name, elementary_grade=grade, onboarding_completed=True)
    a.db.session.add(u)
    a.db.session.commit()
    return u


def create():
    admin = make_user(ADMIN_EMAIL, 'Principal', 'Grade 8', 'school_admin')
    school = a.School(name=SCHOOL_NAME, county='Nairobi', town='Westlands', official_email=ADMIN_EMAIL,
                      admin_user_id=admin.id, status='approved')
    a.db.session.add(school)
    a.db.session.commit()
    classes = {g: a.SchoolClass(school_id=school.id, grade=g, stream=st) for g, st in (('Grade 7', 'A'), ('Grade 8', 'A'), ('Grade 8', 'B'), ('Grade 9', None))}
    for school_class in classes.values():
        a.db.session.add(school_class)
    a.db.session.commit()
    now = datetime.now()
    for index, (name, grade, scores, days) in enumerate(LEARNERS):
        u = make_user(f'demo.learner{index}{DOMAIN}', name, grade)
        u.school_id = school.id
        class_id = classes[grade].id if grade in classes and index != 2 else None
        a.db.session.add(a.SchoolMembership(school_id=school.id, user_id=u.id, status='approved', class_id=class_id))
        for n, (subject, right) in enumerate(scores):
            a.db.session.add(a.PracticeResult(user_id=u.id, subject=subject, score=right, total=5,
                                              created_at=now - timedelta(days=(days or 0) + n),
                                              token_key=f'demo-{index}-{n}'))
        if days is not None:
            for n in range(min(4, 1 + len(scores))):
                when = now - timedelta(days=days + n)
                if (now - when).days <= 6:
                    a.db.session.add(a.StudySession(user_id=u.id, subject='Mathematics', level='junior_school',
                                                    grade_form=grade, duration_seconds=1500 + 600 * n, created_at=when))
    for index, (name, grade) in enumerate(PENDING):
        u = make_user(f'demo.pending{index}{DOMAIN}', name, grade)
        a.db.session.add(a.SchoolMembership(school_id=school.id, user_id=u.id, status='pending'))
    a.db.session.commit()


with a.app.app_context():
    a.db.create_all()
    removed = remove()
    if '--remove' in sys.argv:
        print(f'Removed the demo ({removed} demo accounts).')
    else:
        create()
        print('Demo school ready.\nOpen the app in a private/incognito window and log in:')
        print(f'  email:    {ADMIN_EMAIL}\n  password: {PASSWORD}')
