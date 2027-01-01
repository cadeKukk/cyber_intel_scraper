"""Saving the same records twice updates them. Run: python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.database import Database  # noqa: E402

FIRST, SECOND = datetime(2026, 1, 1), datetime(2026, 1, 2)


class SaveTwiceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = Database(os.path.join(self.dir.name, "test.db"))
        self.addCleanup(self.db.engine.dispose)

    def save(self, content_type, *items, source="Test", when=FIRST):
        rows = [dict(item, source=source, scrape_date=when) for item in items]
        self.assertTrue(self.db.save(rows, content_type))

    def test_threat_actor_is_updated(self):
        self.save("threat_actor", {"name": "APT0", "aliases": ["A"], "description": "old"})
        self.save("threat_actor", {"name": "APT0", "aliases": ["A", "B"], "description": "new"}, when=SECOND)
        [actor] = self.db.get_threat_actors()
        self.assertEqual((actor["description"], actor["aliases"]), ("new", ["A", "B"]))
        self.assertEqual(actor["scrape_date"], SECOND.isoformat())

    def test_same_cve_from_two_sources_stays_separate(self):
        cve = {"cve_id": "CVE-2026-0001", "source_url": "https://example.com/kev"}
        for source in ("US-CERT", "CISA & DHS", "US-CERT"):
            self.save("vulnerability", cve, source=source)
        self.assertEqual(len(self.db.get_vulnerabilities()), 2)

    def test_notes_without_a_cve_stay_separate(self):
        notes = [{"cve_id": "", "source_url": f"https://example.com/vu/{n}"} for n in (1, 2)]
        self.save("vulnerability", *notes)
        self.save("vulnerability", *notes)
        self.assertEqual(len(self.db.get_vulnerabilities()), 2)

    def test_alerts_sharing_a_date_based_id_stay_separate(self):
        alerts = [{"alert_id": "X-20260101", "title": t, "url": f"https://example.com/{t}"} for t in "ab"]
        self.save("alert", *alerts)
        self.save("alert", *alerts)
        self.assertEqual(len(self.db.get_alerts()), 2)


if __name__ == "__main__":
    unittest.main()
