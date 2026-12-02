"""Test institution validation in deterministic course lookups."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rag import course_lookup


class TestCourseInstitution(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)

        self.patcher = patch.object(
            course_lookup,
            "COURSES_DIR",
            self.directory,
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def save_course(self, institution_id="usc"):
        document = {
            "institution_id": institution_id,
            "term_code": "20263",
            "courses": [
                {
                    "course_code": "EE 510",
                    "title": "Test Course",
                    "prerequisites": [],
                }
            ],
        }

        path = self.directory / "ee_20263.json"

        path.write_text(
            json.dumps(document),
            encoding="utf-8",
        )

    def test_valid_institution(self):
        self.save_course("usc")

        result = course_lookup.lookup_course(
            "EE 510",
            "20263",
            institution_id="usc",
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["institution_id"], "usc")

    def test_mismatched_institution_rejected(self):
        self.save_course("other_university")

        with self.assertRaises(ValueError):
            course_lookup.lookup_course(
                "EE 510",
                "20263",
                institution_id="usc",
            )

    def test_missing_institution_rejected(self):
        self.save_course(None)

        with self.assertRaises(ValueError):
            course_lookup.lookup_course(
                "EE 510",
                "20263",
                institution_id="usc",
            )

    def test_missing_semester_returns_none(self):
        result = course_lookup.lookup_course(
            "EE 510",
            "20271",
            institution_id="usc",
        )

        self.assertIsNone(result)

    def test_history_does_not_use_future_term(self):
        self.save_course("usc")

        result = course_lookup.lookup_course_history(
            "EE 510",
            "20261",
            institution_id="usc",
        )

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
