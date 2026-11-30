import unittest
from datetime import datetime, date
from unittest.mock import patch

from app import (app as flask_app, validate_quick_practice, grade_quick_practice,
                 summarize_performance, practice_serializer, api_quick_practice_submit)


def q(i, c="A"):
    return {"question": f"Q{i}", "options": {"A": "a", "B": "b", "C": "c", "D": "d"},
            "correct_option": c, "explanation": "because"}


class PracticeTests(unittest.TestCase):
    def test_validate_needs_five(self):
        self.assertEqual(len(validate_quick_practice({"questions": [q(i) for i in range(5)]})), 5)
        with self.assertRaises(ValueError):
            validate_quick_practice({"questions": [q(1)]})

    def test_validate_rejects_bad_option(self):
        bad = q(1); bad["correct_option"] = "E"
        with self.assertRaises(ValueError):
            validate_quick_practice({"questions": [bad] + [q(i) for i in range(4)]})

    def test_grading(self):
        self.assertEqual(grade_quick_practice(list("ABCDA"), list("ABCDB")), (4, 5))
        self.assertEqual(grade_quick_practice(list("AB"), ["A", None]), (1, 2))
        with self.assertRaises(ValueError):
            grade_quick_practice(list("AB"), ["A"])

    def test_submit_rejects_other_users_token(self):
        token = practice_serializer.dumps({"u": 1, "s": "Math", "k": list("AAAAA")})
        with flask_app.test_request_context("/api/quick-practice/submit", method="POST",
                                            json={"token": token, "answers": list("AAAAA")}), \
             patch("app.current_user", type("U", (), {"id": 2, "is_authenticated": True})()):
            resp = api_quick_practice_submit.__wrapped__()
            self.assertEqual(resp[1], 403)

    def test_submit_rejects_bad_token(self):
        with flask_app.test_request_context("/api/quick-practice/submit", method="POST",
                                            json={"token": "junk", "answers": list("AAAAA")}), \
             patch("app.current_user", type("U", (), {"id": 1, "is_authenticated": True})()):
            self.assertEqual(api_quick_practice_submit.__wrapped__()[1], 400)


class SummaryTests(unittest.TestCase):
    def test_summary(self):
        today = date(2026, 11, 29)
        items = [
            {"subject": "Math", "percent": 80, "date": datetime(2026, 11, 27), "kind": "Practice"},
            {"subject": "Math", "percent": 60, "date": datetime(2026, 11, 28), "kind": "Practice"},
            {"subject": "English", "percent": 40, "date": datetime(2026, 11, 28), "kind": "Exam paper"},
            {"subject": "Bad", "percent": None, "date": datetime(2026, 11, 28), "kind": "Exam paper"},
        ]
        s = summarize_performance(items, {today: 1800}, 30, today)
        self.assertEqual(s["assessments"], 3)
        self.assertEqual(s["average"], 60)
        self.assertEqual(s["subjects"][0]["subject"], "Math")
        self.assertEqual(s["subjects"][0]["average"], 70)
        self.assertEqual(len(s["studyDays"]), 7)
        self.assertEqual(s["studyDays"][-1]["minutes"], 30)
        self.assertEqual(s["goalDaysMet"], 1)
        kinds = [i["kind"] for i in s["insights"]]
        self.assertEqual(kinds, ["strong", "focus"])

    def test_empty(self):
        s = summarize_performance([], {}, None, date(2026, 11, 29))
        self.assertIsNone(s["average"])
        self.assertEqual(s["insights"], [])
