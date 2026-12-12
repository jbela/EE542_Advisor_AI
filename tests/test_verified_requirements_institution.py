import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from ingestion import verified_requirements as vr


class TestVerifiedRequirementsInstitution(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.directory = Path(temp.name)

        directory_patch = patch.object(
            vr,
            "VERIFIED_DIR",
            self.directory,
        )

        directory_patch.start()
        self.addCleanup(directory_patch.stop)

        resolver_patch = patch.object(
            vr,
            "resolve_institution_id",
            side_effect=lambda value=None: value or "usc",
        )

        resolver_patch.start()
        self.addCleanup(resolver_patch.stop)

        self.data = {
            "institution_id": "usc",
            "term_code": "20271",
            "courses": {
                "EE 562": {
                    "prerequisites_display": {
                        "operator": "SINGLE",
                        "courses": ["EE 503"],
                    },
                    "verification_status": "verified",
                    "verification_source": "official_course_listing",
                    "source_url": "https://example.edu/EE562",
                    "source_text": "Prerequisites: EE 503",
                }
            },
        }

        self.course = {
            "institution_id": "usc",
            "course_code": "EE 562",
            "term_code": "20271",
            "prerequisites_display": {
                "operator": "SINGLE",
                "courses": ["EE 450"],
            },
        }

        self.write_data()

    def write_data(self):
        path = self.directory / "ee_20271.json"

        path.write_text(
            json.dumps(self.data),
            encoding="utf-8",
        )

    def test_matching_institution(self):
        result = vr.apply_verified_requirements(
            self.course,
            "20271",
            institution_id="usc",
        )

        self.assertEqual(
            result["prerequisites_display"]["courses"],
            ["EE 503"],
        )

        self.assertEqual(
            result["prerequisite_verification"]["institution_id"],
            "usc",
        )

    def test_other_institution_not_overridden(self):
        course = {
            **self.course,
            "institution_id": "other",
        }

        result = vr.apply_verified_requirements(
            course,
            "20271",
            institution_id="other",
        )

        self.assertEqual(result, course)
        self.assertNotIn("prerequisite_verification", result)

    def test_course_institution_mismatch(self):
        with self.assertRaises(ValueError):
            vr.apply_verified_requirements(
                self.course,
                "20271",
                institution_id="other",
            )

    def test_missing_course_institution(self):
        self.course.pop("institution_id")

        with self.assertRaises(ValueError):
            vr.apply_verified_requirements(
                self.course,
                "20271",
            )

    def test_missing_verified_institution(self):
        self.data.pop("institution_id")
        self.write_data()

        with self.assertRaises(ValueError):
            vr.apply_verified_requirements(
                self.course,
                "20271",
            )

    def test_verified_term_mismatch(self):
        self.data["term_code"] = "20263"
        self.write_data()

        with self.assertRaises(ValueError):
            vr.apply_verified_requirements(
                self.course,
                "20271",
            )

    def test_course_term_mismatch(self):
        self.course["term_code"] = "20263"

        with self.assertRaises(ValueError):
            vr.apply_verified_requirements(
                self.course,
                "20271",
            )

    def test_missing_verification_file(self):
        (self.directory / "ee_20271.json").unlink()

        result = vr.apply_verified_requirements(
            self.course,
            "20271",
        )

        self.assertEqual(result, self.course)

    def test_different_course_not_overridden(self):
        self.course["course_code"] = "EE 597"

        result = vr.apply_verified_requirements(
            self.course,
            "20271",
        )

        self.assertEqual(result, self.course)

    def test_original_course_not_modified(self):
        vr.apply_verified_requirements(
            self.course,
            "20271",
        )

        self.assertEqual(
            self.course["prerequisites_display"]["courses"],
            ["EE 450"],
        )

        self.assertNotIn(
            "prerequisite_verification",
            self.course,
        )


if __name__ == "__main__":
    unittest.main()
