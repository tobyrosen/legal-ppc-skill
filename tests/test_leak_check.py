"""Exercise the public checker without putting raw test values in the tree."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

CHECKER_PATH = Path(__file__).resolve().parents[1] / "scripts/ci-generic-leak-check.py"
spec = spec_from_file_location("ci_generic_leak_check", CHECKER_PATH)
if spec is None or spec.loader is None:
    raise ImportError(f"Cannot load {CHECKER_PATH}")
checker = module_from_spec(spec)
spec.loader.exec_module(checker)


class LeakCheckTests(unittest.TestCase):
    def scan(self, text):
        output = io.StringIO()
        with tempfile.TemporaryDirectory(dir=checker.REPO_ROOT) as directory:
            root = Path(directory)
            sample = root / "sample.txt"
            sample.write_text(text, encoding="utf-8")
            with (
                patch.object(checker, "REPO_ROOT", root),
                patch.object(checker, "tracked_files", return_value=[sample]),
                redirect_stdout(output),
            ):
                status = checker.main()
        return status, output.getvalue()

    def test_epoch_and_date_shaped_ids_are_reported(self):
        for number in (1_700_123_456, 2_026_051_609, 8_604_321_097):
            with self.subTest(number=number):
                status, output = self.scan(f"header\ncustomer_id: {number}\n{number}")
                self.assertEqual(status, 1)
                for line in (2, 3):
                    self.assertIn(
                        f"sample.txt:{line}: 10-digit customer-ID-shaped", output
                    )
                self.assertNotIn(str(number), output)

    def test_timestamp_exemption_applies_only_to_its_value(self):
        number = 1_700_123_456
        status, output = self.scan(
            f'{{"timestamp": {number}, "customer_id": "{number}"}}'
        )
        self.assertEqual(status, 1)
        self.assertIn("1 finding(s)", output)
        self.assertNotIn(str(number), output)

    def test_timestamp_fields_and_placeholders_pass(self):
        number = 1_700_123_456
        status, output = self.scan(
            f'timestamp={number}\n{{"ts": "{number}"}}\n1111111111 operator@example.com'
        )
        self.assertEqual(status, 0)
        self.assertIn("CLEAN", output)

    def test_contact_details_are_redacted(self):
        phone = "202-" + "555-0137"
        email = "sample" + "@example.invalid"
        status, output = self.scan(f"{phone}\n{email}")
        self.assertEqual(status, 1)
        self.assertIn("sample.txt:1: phone-shaped", output)
        self.assertIn("sample.txt:2: email address", output)
        self.assertNotIn(phone, output)
        self.assertNotIn(email, output)
