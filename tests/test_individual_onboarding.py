import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import app as flask_app, onboarding, ELEMENTARY_SUBJECTS


def learner(**kw):
    base = dict(
        onboarding_completed=False, display_name=None, student_track=None,
        campus_course=None, campus_year=None, elementary_grade=None,
        favorite_subject=None, challenging_subject=None, challenging_subjects_json=None,
        study_schedule_json=None, daily_goal_minutes=None, starting_topic=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def post(step, user, data):
    with flask_app.test_request_context(f"/onboarding/{step}", method="POST", data=data), \
         patch("app.current_user", user), \
         patch("app.is_full_admin", return_value=False), \
         patch("app.is_co_admin", return_value=False), \
         patch("app.db.session.commit"):
        return onboarding.__wrapped__(step)


class IndividualOnboardingTests(unittest.TestCase):
    def test_grade_then_subjects_then_nickname_enters_the_app(self):
        user = learner()
        r = post("level", user, {"elementary_grade": "Grade 8"})
        self.assertTrue(r.location.endswith("/onboarding/subjects"))
        self.assertEqual((user.student_track, user.elementary_grade), ("highschool", "Grade 8"))

        r = post("subjects", user, {"subjects": ["Mathematics", "English"]})
        self.assertTrue(r.location.endswith("/onboarding/name"))
        saved = json.loads(user.study_schedule_json)
        self.assertEqual(saved["version"], 2)
        self.assertEqual(saved["mode"], "selected")
        self.assertEqual(saved["subjects"], ["Mathematics", "English"])

        r = post("name", user, {"display_name": "Amina"})
        self.assertTrue(r.location.endswith("/"))
        self.assertTrue(user.onboarding_completed)
        self.assertEqual(user.display_name, "Amina")

    def test_all_subjects_ticked_saves_mode_all(self):
        user = learner(student_track="highschool", elementary_grade="Grade 11")
        post("subjects", user, {"subjects": ELEMENTARY_SUBJECTS["Senior School"]})
        self.assertEqual(json.loads(user.study_schedule_json)["mode"], "all")

    def test_campus_needs_course_and_year(self):
        user = learner()
        r = post("level", user, {"elementary_grade": "campus"})
        self.assertTrue(r.location.endswith("/onboarding/level"))
        self.assertIsNone(user.student_track)
        r = post("level", user, {"elementary_grade": "campus", "campus_course": "Law", "campus_year": "Year 2"})
        self.assertTrue(r.location.endswith("/onboarding/subjects"))
        self.assertEqual((user.student_track, user.campus_course, user.campus_year), ("campus", "Law", "Year 2"))

    def test_invalid_grade_and_empty_subjects_are_rejected(self):
        user = learner()
        self.assertTrue(post("level", user, {"elementary_grade": "Grade 99"}).location.endswith("/onboarding/level"))
        user = learner(student_track="highschool", elementary_grade="Grade 8")
        self.assertTrue(post("subjects", user, {}).location.endswith("/onboarding/subjects"))
        self.assertTrue(post("subjects", user, {"subjects": ["Underwater Basket Weaving"]}).location.endswith("/onboarding/subjects"))
        self.assertIsNone(user.study_schedule_json)

    def test_empty_nickname_is_rejected(self):
        user = learner(student_track="highschool", elementary_grade="Grade 8",
                       study_schedule_json=json.dumps({"version": 2, "mode": "all", "subjects": ["Mathematics"], "daily_hours": 1}))
        r = post("name", user, {"display_name": "   "})
        self.assertTrue(r.location.endswith("/onboarding/name"))
        self.assertFalse(user.onboarding_completed)

    def test_steps_cannot_be_skipped(self):
        user = learner()
        with flask_app.test_request_context("/onboarding/name"), \
             patch("app.current_user", user), patch("app.is_full_admin", return_value=False):
            self.assertTrue(onboarding.__wrapped__("name").location.endswith("/onboarding/level"))
        user = learner(student_track="highschool", elementary_grade="Grade 8")
        with flask_app.test_request_context("/onboarding/name"), \
             patch("app.current_user", user), patch("app.is_full_admin", return_value=False):
            self.assertTrue(onboarding.__wrapped__("name").location.endswith("/onboarding/subjects"))

    def test_changing_class_resets_subjects(self):
        user = learner(student_track="highschool", elementary_grade="Grade 8",
                       study_schedule_json=json.dumps({"version": 2, "mode": "all", "subjects": ["Mathematics"], "daily_hours": 1}))
        post("level", user, {"elementary_grade": "Grade 11"})
        self.assertIsNone(user.study_schedule_json)


if __name__ == "__main__":
    unittest.main()
