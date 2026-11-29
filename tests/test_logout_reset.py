import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import app as flask_app, logout


def make_user(**kw):
    base = dict(
        onboarding_completed=True, display_name="Amina", student_track="highschool",
        campus_course=None, campus_year=None, elementary_grade="Grade 8",
        favorite_subject="Mathematics", challenging_subject="English", challenging_subjects_json="[]",
        study_schedule_json=json.dumps({"version": 2}), daily_goal_minutes=60,
        starting_topic="topic_1", account_type="individual",
    )
    base.update(kw)
    return SimpleNamespace(**base)


def run_logout(user, unlimited=False):
    with flask_app.test_request_context("/logout"), \
         patch("app.current_user", user), \
         patch("app.has_unlimited_access", return_value=unlimited), \
         patch("app.logout_user") as out, \
         patch("app.db.session.commit"):
        response = logout.__wrapped__()
        return response, out


class LogoutResetTests(unittest.TestCase):
    def test_learner_setup_is_reset_on_logout(self):
        user = make_user()
        response, out = run_logout(user)
        out.assert_called_once()
        self.assertTrue(response.location.endswith("/login"))
        self.assertFalse(user.onboarding_completed)
        self.assertIsNone(user.elementary_grade)
        self.assertIsNone(user.student_track)
        self.assertIsNone(user.study_schedule_json)
        self.assertEqual(user.display_name, "Amina")  # nickname stays, pre-filled next time

    def test_admin_is_not_reset(self):
        user = make_user()
        run_logout(user, unlimited=True)
        self.assertTrue(user.onboarding_completed)
        self.assertEqual(user.elementary_grade, "Grade 8")

    def test_school_admin_is_not_reset(self):
        user = make_user(account_type="school_admin")
        run_logout(user)
        self.assertTrue(user.onboarding_completed)


if __name__ == "__main__":
    unittest.main()
