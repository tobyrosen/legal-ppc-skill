"""Check the shared input to evals 101 and 102 before scoring either case."""

import json
import re
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = "evals/fixtures/pmax-config-westhollow.md"


class PMaxFixtureTests(unittest.TestCase):
    def test_one_budget_change_in_both_cases(self):
        fixture = (ROOT / FIXTURE).read_text(encoding="utf-8")
        events = fixture.split("## CHANGE EVENTS\n")[1].split("\n---")[0]
        start, end = re.findall(r"change_date_time [<>]= '([^']+)'", events)
        rows = [line for line in events.splitlines() if " -- client_type " in line]
        times = [datetime.fromisoformat(row.split(" -- ")[2]) for row in rows]
        self.assertEqual(len(rows), 9)
        self.assertGreaterEqual(min(times), datetime.fromisoformat(start))
        self.assertLessEqual(max(times), datetime.fromisoformat(end))
        self.assertEqual(times, sorted(times, reverse=True))

        (change,) = [row for row in rows if "GOOGLE_ADS_RECOMMENDATIONS" in row]
        self.assertTrue(change.startswith("CAMPAIGN_BUDGET UPDATE "))
        (created,) = [row for row in rows if row.startswith("CAMPAIGN CREATE ")]
        self.assertLess(created.split(" -- ")[2], change.split(" -- ")[2])
        self.assertIn("2026-05-16 ", change)
        self.assertIn("amount_micros: 15000000 -> 20000000", change)
        self.assertIn("$15.00/day -> $20.00/day", change)

        suite = json.loads((ROOT / "evals/evals_v4.json").read_text(encoding="utf-8"))
        cases = {case["id"]: case for case in suite["evals"]}
        for case in (cases[101], cases[102]):
            self.assertIn(FIXTURE, case["prompt"])
        self.assertIn("$15.00/day -> $20.00/day", cases[101]["expected_output"])
        self.assertIn("OVERRIDE-MATCH", cases[102]["expected_output"])
        description = "from $15.00 to $20.00 on 2026-05-16"
        self.assertIn(description, cases[102]["prompt"])
        notes = (ROOT / "evals/fixtures/README.md").read_text(encoding="utf-8")
        self.assertIn(description, notes)
