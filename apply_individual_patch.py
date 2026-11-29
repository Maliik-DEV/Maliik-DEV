"""Individual learner setup: class/grade -> subjects -> nickname -> enter the app.

Run from your project folder:   python apply_individual_patch.py
Safe to run twice. Changes app.py only if every step matches; otherwise nothing is written.
"""
import os, sys, shutil

ROOT = os.getcwd()
APP = os.path.join(ROOT, 'app.py')
if not os.path.exists(APP):
    sys.exit('Run this from your project folder (the one with app.py).')

raw = open(APP, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
src = raw.replace('\r\n', '\n')

if "ONBOARDING_ALL_STEPS" in src:
    print('app.py already patched - nothing to do.')
else:
    def sub(text, old, new, label):
        if text.count(old) != 1:
            sys.exit(f"Could not apply '{label}' (found {text.count(old)} match(es), expected 1). Nothing was changed.")
        return text.replace(old, new)

    def region(text, start, end, new, label):
        i = text.find(start)
        j = text.find(end, i + 1) if i != -1 else -1
        if i == -1 or j == -1 or text.count(start) != 1:
            sys.exit(f"Could not locate '{label}'. Nothing was changed.")
        return text[:i] + new + text[j:]

    # 1. step list
    src = sub(src,
        "ONBOARDING_STEPS = ('name', 'path', 'level', 'subjects', 'schedule', 'goals')",
        "ONBOARDING_STEPS = ('level', 'subjects', 'name')  # learner setup: class -> subjects -> nickname\n"
        "ONBOARDING_ALL_STEPS = ONBOARDING_STEPS + ('path',)  # 'path' is only used by the admin path editor",
        'steps')

    # 2. route head
    src = sub(src,
        "    if step not in ONBOARDING_STEPS:\n        return redirect(url_for('onboarding', step='name'))",
        "    if step not in ONBOARDING_ALL_STEPS:\n        return redirect(url_for('onboarding', step='level'))",
        'route head')

    # 3. prerequisites
    src = region(src,
        "    prerequisites = {\n        'name':",
        "    if admin_path_editor:\n        if step == 'level' and current_user.student_track not in",
        "    prerequisites = {\n"
        "        'level': bool(\n"
        "            (current_user.student_track == 'campus' and current_user.campus_course and current_user.campus_year)\n"
        "            or (current_user.student_track != 'campus' and current_user.elementary_grade)\n"
        "        ),\n"
        "        'subjects': has_current_study_schedule(current_user),\n"
        "    }\n",
        'prerequisites')
    src = sub(src,
        "        for required_step in ONBOARDING_STEPS[:ONBOARDING_STEPS.index(step)]:",
        "        for required_step in (ONBOARDING_STEPS[:ONBOARDING_STEPS.index(step)] if step in ONBOARDING_STEPS else ()):",
        'prereq loop')

    # 4. POST handlers + render
    NEW_BODY = '''    choices = onboarding_subject_choices(current_user)
    if request.method == 'POST':
        if step == 'path':
            track = request.form.get('student_track', '').strip().lower()
            if track not in ('elementary', 'campus'):
                flash('Choose Elementary or Campus to continue.', 'danger')
                return redirect(url_for('onboarding', step=step))
            if current_user.student_track and not is_full_admin(current_user):
                flash('Your learning path is already locked for this account.', 'danger')
                return redirect(url_for('onboarding', step='level'))
            selected_track = 'campus' if track == 'campus' else 'highschool'
            if current_user.student_track != selected_track:
                current_user.student_track = selected_track
                current_user.elementary_grade = None
                current_user.campus_course = None
                current_user.campus_year = None
                if admin_path_editor:
                    current_user.favorite_subject = None
                    current_user.challenging_subject = None
                    current_user.challenging_subjects_json = None
                    current_user.study_schedule_json = None
                    current_user.daily_goal_minutes = None
                    current_user.starting_topic = None

        elif step == 'level':
            # One question: which class are you in? (a Grade, or 'campus' for university/college)
            choice = request.form.get('elementary_grade', '').strip()
            going_campus = choice == 'campus' or (not choice and current_user.student_track == 'campus')
            before = (current_user.student_track, current_user.elementary_grade,
                      current_user.campus_course, current_user.campus_year)
            if going_campus:
                course = request.form.get('campus_course', '').strip()
                year = request.form.get('campus_year', '').strip()
                if course not in DAILY_CHALLENGE_SUBJECTS['campus'] or year not in CAMPUS_YEARS:
                    flash('Choose your campus course and year from the options.', 'danger')
                    return redirect(url_for('onboarding', step=step))
                if current_user.campus_course and current_user.onboarding_completed and not is_full_admin(current_user):
                    course, year = current_user.campus_course, current_user.campus_year
                current_user.student_track = 'campus'
                current_user.campus_course = course
                current_user.campus_year = year
                current_user.elementary_grade = None
            else:
                if not elementary_stage_for_grade(choice):
                    flash('Choose the class you are in to continue.', 'danger')
                    return redirect(url_for('onboarding', step=step))
                if (current_user.elementary_grade and current_user.onboarding_completed
                        and not (is_full_admin(current_user) or is_co_admin(current_user))):
                    choice = current_user.elementary_grade
                current_user.student_track = 'highschool'
                current_user.elementary_grade = choice
                current_user.campus_course = None
                current_user.campus_year = None
            after = (current_user.student_track, current_user.elementary_grade,
                     current_user.campus_course, current_user.campus_year)
            if admin_path_editor:
                choices = onboarding_subject_choices(current_user)
                if choices:
                    current_user.favorite_subject = choices[0]
                    current_user.challenging_subject = choices[0]
                    current_user.challenging_subjects_json = json.dumps([choices[0]])
                    schedule = default_study_schedule(current_user)
                    current_user.study_schedule_json = json.dumps(schedule)
                    current_user.daily_goal_minutes = int(schedule['daily_hours'] * 60)
                current_user.starting_topic = 'topic_1'
            elif before != after:
                # A different class means a different subject list: start the subject step fresh.
                current_user.study_schedule_json = None
                current_user.favorite_subject = None
                current_user.challenging_subject = None
                current_user.challenging_subjects_json = None

        elif step == 'subjects':
            choices = onboarding_subject_choices(current_user)
            picked = set(request.form.getlist('subjects'))
            if not picked or any(subject not in choices for subject in picked):
                flash('Tick at least one subject you take.', 'danger')
                return redirect(url_for('onboarding', step=step))
            ordered = [subject for subject in choices if subject in picked]
            hours = default_study_schedule(current_user)['daily_hours']
            current_user.study_schedule_json = json.dumps({
                'version': 2,
                'mode': 'all' if len(ordered) == len(choices) else 'selected',
                'subjects': ordered,
                'daily_hours': hours,
            })
            current_user.daily_goal_minutes = int(hours * 60)

        elif step == 'name':
            name = ''.join(
                character for character in request.form.get('display_name', '').strip()
                if character.isalnum() or character in ' -_'
            )[:40].strip()
            if not name:
                flash('Please enter a nickname.', 'danger')
                return redirect(url_for('onboarding', step=step))
            current_user.display_name = name
            current_user.starting_topic = current_user.starting_topic or 'topic_1'
            current_user.onboarding_completed = True

        db.session.commit()
        if step == 'name':
            return redirect(url_for('home'))
        if step == 'level' and admin_path_editor:
            return redirect(url_for('home'))
        if step == 'path':
            return redirect(url_for('onboarding', step='level'))
        return redirect(url_for('onboarding', step=ONBOARDING_STEPS[ONBOARDING_STEPS.index(step) + 1]))

    if step in ONBOARDING_STEPS:
        step_number, step_count = ONBOARDING_STEPS.index(step) + 1, len(ONBOARDING_STEPS)
    else:
        step_number, step_count = 1, 1
    if admin_path_editor:
        step_number, step_count = (1 if step == 'path' else 2), 2
    saved_schedule = study_schedule_for_user(current_user) if has_current_study_schedule(current_user) else None
    if saved_schedule:
        selected_subjects = saved_schedule['subjects']
    elif current_user.student_track == 'campus' and current_user.campus_course in choices:
        selected_subjects = [current_user.campus_course]
    else:
        selected_subjects = list(choices)
    return render_template(
        'onboarding.html',
        step=step,
        step_number=step_number,
        step_count=step_count,
        admin_path_editor=admin_path_editor,
        elementary_grades=ELEMENTARY_GRADES,
        campus_courses=DAILY_CHALLENGE_SUBJECTS['campus'],
        campus_years=CAMPUS_YEARS,
        subjects=choices,
        selected_subjects=selected_subjects,
        stage=elementary_stage_for_grade(current_user.elementary_grade),
        user=current_user,
    )


'''
    src = region(src,
        "    choices = onboarding_subject_choices(current_user)\n    if request.method == 'POST':\n        if step == 'name':",
        "@app.route('/study-timetable', methods=['GET', 'POST'])",
        NEW_BODY, 'onboarding body')

    # 5. everywhere that sent learners to step 'name' now starts at 'level'
    n = src.count("url_for('onboarding', step='name')")
    src = src.replace("url_for('onboarding', step='name')", "url_for('onboarding', step='level')")
    print(f'redirected {n} place(s) to the new first step')

    shutil.copy2(APP, APP + '.bak_individual')
    open(APP, 'wb').write((src.replace('\n', '\r\n') if crlf else src).encode('utf-8'))
    print('app.py patched (backup: app.py.bak_individual)')

# keep the older test in step with the new first step
T = os.path.join(ROOT, 'tests', 'test_curriculum_levels.py')
if os.path.exists(T):
    t_raw = open(T, 'rb').read().decode('utf-8')
    t_new = t_raw.replace('response.location.endswith("/onboarding/name")', 'response.location.endswith("/onboarding/level")')
    if t_new != t_raw:
        open(T, 'wb').write(t_new.encode('utf-8'))
        print('updated tests/test_curriculum_levels.py')

# templates/onboarding.html + tests
here = os.path.dirname(os.path.abspath(__file__))
for rel in ('templates/onboarding.html', 'tests/test_individual_onboarding.py'):
    s = os.path.join(here, rel)
    if os.path.exists(s):
        d = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if os.path.abspath(s) != os.path.abspath(d):
            if os.path.exists(d) and rel.endswith('.html'):
                shutil.copy2(d, d + '.bak_individual')
            shutil.copy2(s, d)
            print('updated', rel)
print('Done. Now run:  python -m pytest -q')
