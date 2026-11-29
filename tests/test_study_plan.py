import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import app as flask_app, api_study_plan, study_plan_confirmed


def learner(**kw):
    base = dict(
        student_track="highschool", elementary_grade="Grade 8", campus_course=None, campus_year=None,
        favorite_subject=None, challenging_subject=None, challenging_subjects_json=None,
        daily_goal_minutes=None,
        study_schedule_json=json.dumps({"version": 2, "mode": "selected", "subjects": ["Mathematics", "English", "Kiswahili"], "daily_hours": 1}),
    )
    base.update(kw)
    return SimpleNamespace(**base)


def call(user, payload):
    with flask_app.test_request_context("/api/study-plan", method="POST", json=payload), \
         patch("app.current_user", user), patch("app.db.session.commit"):
        response = api_study_plan.__wrapped__()
        if isinstance(response, tuple):
            return response[0].get_json(), response[1]
        return response.get_json(), 200


class StudyPlanTests(unittest.TestCase):
    def test_splits_daily_time_equally_across_subjects(self):
        user = learner()
        body, status = call(user, {"dailyHours": 1.5})
        self.assertEqual(status, 200)
        self.assertEqual(body["dailyHours"], 1.5)
        self.assertEqual(body["totalSubjects"], 3)
        self.assertEqual([s["minutes"] for s in body["subjects"]], ["30 min", "30 min", "30 min"])
        self.assertEqual(user.daily_goal_minutes, 90)

    def test_plan_is_marked_as_chosen_and_keeps_subjects(self):
        user = learner()
        self.assertFalse(study_plan_confirmed(user))
        call(user, {"dailyHours": 2})
        self.assertTrue(study_plan_confirmed(user))
        saved = json.loads(user.study_schedule_json)
        self.assertEqual(saved["mode"], "selected")
        self.assertEqual(saved["subjects"], ["Mathematics", "English", "Kiswahili"])

    def test_bad_values_are_rejected(self):
        for bad in (0, 0.25, 13, "abc", None, 1.3):
            body, status = call(learner(), {"dailyHours": bad})
            self.assertEqual(status, 400, bad)


if __name__ == "__main__":
    unittest.main()
