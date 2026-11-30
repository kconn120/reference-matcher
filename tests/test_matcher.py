import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matcher  # noqa: E402

TODAY = date(2026, 11, 28)
REQUEST = {
    "industry": "healthcare",
    "employee_band": "1001-5000",
    "region": "east",
    "products": ["core", "analytics"],
    "concern": "migration",
    "format": "call",
}


class MatcherTests(unittest.TestCase):
    def setUp(self):
        self.config = matcher.load_config()
        self.advocates = matcher.load_advocates()
        self.picks, self.backup, self.excluded = matcher.match(
            REQUEST, self.advocates, self.config, TODAY, top=3
        )

    def ids(self, rows):
        return [r["advocate"]["advocate_id"] for r in rows]

    def test_at_limit_is_excluded(self):
        # A003 has used 2 of 2 asks this quarter
        self.assertIn("A003", self.ids(self.excluded))

    def test_red_health_is_excluded(self):
        self.assertIn("A016", self.ids(self.excluded))

    def test_open_escalation_is_excluded(self):
        self.assertIn("A010", self.ids(self.excluded))

    def test_format_not_offered_is_excluded(self):
        # A020 only does email and quotes
        self.assertIn("A020", self.ids(self.excluded))

    def test_best_fit_ranks_first(self):
        # A001: healthcare, same size, east, migration, both products
        self.assertEqual(self.ids(self.picks)[0], "A001")

    def test_returns_requested_count(self):
        self.assertEqual(len(self.picks), 3)

    def test_recent_ask_is_penalized(self):
        adv = next(a for a in self.advocates if a["advocate_id"] == "A014")
        _, why = matcher.score(adv, REQUEST, self.config, TODAY)
        self.assertTrue(any("cooldown" in w for w in why))


if __name__ == "__main__":
    unittest.main()
