import unittest

from backend.institution_evidence import (
    validate_institution_evidence,
)


class TestInstitutionEvidence(unittest.TestCase):

    def test_matching_institution(self):
        docs = [{"institution_id": "usc"}]

        self.assertEqual(
            validate_institution_evidence(docs, "usc"),
            docs,
        )

    def test_empty_evidence(self):
        self.assertEqual(
            validate_institution_evidence([], "usc"),
            [],
        )

    def test_other_institution(self):
        with self.assertRaises(ValueError):
            validate_institution_evidence(
                [{"institution_id": "other"}],
                "usc",
            )

    def test_missing_institution(self):
        with self.assertRaises(ValueError):
            validate_institution_evidence([{}], "usc")

    def test_mixed_institutions(self):
        with self.assertRaises(ValueError):
            validate_institution_evidence(
                [
                    {"institution_id": "usc"},
                    {"institution_id": "other"},
                ],
                "usc",
            )

    def test_nested_catalog_matches(self):
        docs = [{
            "institution_id": "usc",
            "catalog_record": {
                "institution_id": "usc",
            },
        }]

        self.assertEqual(
            validate_institution_evidence(docs, "usc"),
            docs,
        )

    def test_nested_catalog_mismatch(self):
        docs = [{
            "institution_id": "usc",
            "catalog_record": {
                "institution_id": "other",
            },
        }]

        with self.assertRaises(ValueError):
            validate_institution_evidence(docs, "usc")

    def test_nested_catalog_missing_institution(self):
        docs = [{
            "institution_id": "usc",
            "catalog_record": {},
        }]

        with self.assertRaises(ValueError):
            validate_institution_evidence(docs, "usc")

    def test_verified_prerequisite_matches(self):
        docs = [{
            "institution_id": "usc",
            "prerequisite_verification": {
                "institution_id": "usc",
                "status": "verified",
            },
        }]

        self.assertEqual(
            validate_institution_evidence(docs, "usc"),
            docs,
        )

    def test_verified_prerequisite_mismatch(self):
        docs = [{
            "institution_id": "usc",
            "prerequisite_verification": {
                "institution_id": "other",
                "status": "verified",
            },
        }]

        with self.assertRaises(ValueError):
            validate_institution_evidence(docs, "usc")

    def test_verified_prerequisite_missing_institution(self):
        docs = [{
            "institution_id": "usc",
            "prerequisite_verification": {
                "status": "verified",
            },
        }]

        with self.assertRaises(ValueError):
            validate_institution_evidence(docs, "usc")

    def test_catalog_course_mismatch(self):
        docs = [{
            "institution_id": "usc",
            "courses": [{
                "institution_id": "other",
                "course_code": "EE 562",
            }],
        }]

        with self.assertRaises(ValueError):
            validate_institution_evidence(docs, "usc")

    def test_other_institution_valid(self):
        docs = [{"institution_id": "other"}]

        self.assertEqual(
            validate_institution_evidence(docs, "other"),
            docs,
        )


if __name__ == "__main__":
    unittest.main()
