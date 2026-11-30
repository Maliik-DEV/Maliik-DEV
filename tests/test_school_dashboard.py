import unittest
from datetime import datetime

from app import summarize_school


class SchoolSummaryTests(unittest.TestCase):
    def test_summary(self):
        now = datetime(2026, 11, 30, 12, 0)
        learners = [
            {"id": 1, "name": "Zuri", "grade": "Grade 8", "scores": [("Math", 80), ("English", 60)], "week_minutes": 90,
             "last_active": datetime(2026, 11, 30, 8), "streak": 3},
            {"id": 2, "name": "amina", "grade": "Grade 7", "scores": [("Math", 30)], "week_minutes": 0,
             "last_active": datetime(2026, 11, 25, 8), "streak": 0},
            {"id": 3, "name": "Baraka", "grade": "Grade 8", "scores": [], "week_minutes": 0, "last_active": None, "streak": 0},
        ]
        s = summarize_school(learners, now)
        self.assertEqual([r["name"] for r in s["learners"]], ["amina", "Baraka", "Zuri"])
        by = {r["name"]: r for r in s["learners"]}
        self.assertEqual(by["Zuri"]["average"], 70)
        self.assertEqual(by["Zuri"]["activity"], "active")
        self.assertEqual(by["amina"]["activity"], "quiet")
        self.assertIsNone(by["Baraka"]["average"])
        self.assertEqual(by["Baraka"]["activity"], "inactive")
        self.assertEqual(s["tiles"]["learners"], 3)
        self.assertEqual(s["tiles"]["average"], 50)
        self.assertEqual(s["subjects"][0]["subject"], "Math")
        self.assertEqual(s["needsHelp"], ["amina"])

    def test_empty(self):
        s = summarize_school([], datetime(2026, 11, 30))
        self.assertEqual(s["tiles"]["learners"], 0)
        self.assertIsNone(s["tiles"]["average"])


class PortalRouteTests(unittest.TestCase):
    def test_routes_exist_and_are_guarded(self):
        from app import app as flask_app
        client = flask_app.test_client()
        for url in ('/school', '/api/school-dashboard', '/api/school-dashboard/learner/1'):
            self.assertIn(client.get(url).status_code, (302, 401), url)
        for url in ('/api/school-dashboard/profile', '/api/school-dashboard/learner/1/remove'):
            self.assertIn(client.post(url, json={}).status_code, (302, 401), url)
