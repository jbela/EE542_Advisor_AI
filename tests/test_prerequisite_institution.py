import unittest

from copy import deepcopy
from unittest.mock import patch

from backend.prerequisite_service import (
    assess_prerequisite_scenario,
)


class TestPrerequisiteInstitution(unittest.TestCase):

    def setUp(self):
        self.question = (
            "I've completed EE 503 and EE 441. "
            "Can I take EE 562?"
        )

        self.doc = {
            "institution_id": "usc",
            "course_code": "EE 562",
            "term_code": "20271",
            "requested_term": "20271",
            "historical": False,
            "retrieval_method": "exact",
            "prerequisites_structured": {
                "operator": "AND",
                "groups": [
                    {
                        "operator": "SINGLE",
                        "courses": ["EE 503"],
                    },
                    {
                        "operator": "OR",
                        "courses": ["EE 441", "EE 510"],
                        "required_courses": 1,
                    },
                ],
            },
            "prerequisite_verification": {
                "institution_id": "usc",
                "status": "verified",
            },
        }

        resolver = patch(
            "backend.prerequisite_service.resolve_institution_id",
            side_effect=lambda value=None: value or "usc",
        )

        resolver.start()
        self.addCleanup(resolver.stop)

    def assess(self, docs=None, institution="usc"):
        return assess_prerequisite_scenario(
            self.question,
            [self.doc] if docs is None else docs,
            institution_id=institution,
        )

    def test_matching_institution(self):
        self.assertEqual(
            self.assess()["decision_status"],
            "satisfied",
        )

    def test_wrong_course_institution(self):
        self.doc["institution_id"] = "other"

        self.assertEqual(
            self.assess()["decision_status"],
            "unknown",
        )

    def test_wrong_verification_institution(self):
        self.doc["prerequisite_verification"][
            "institution_id"
        ] = "other"

        self.assertEqual(
            self.assess()["decision_status"],
            "unknown",
        )

    def test_missing_course_institution(self):
        self.doc.pop("institution_id")

        self.assertEqual(
            self.assess()["decision_status"],
            "unknown",
        )

    def test_missing_verification_institution(self):
        self.doc["prerequisite_verification"].pop(
            "institution_id"
        )

        self.assertEqual(
            self.assess()["decision_status"],
            "unknown",
        )

    def test_other_institution_valid_rule(self):
        self.doc["institution_id"] = "other"
        self.doc["prerequisite_verification"][
            "institution_id"
        ] = "other"

        self.assertEqual(
            self.assess(institution="other")["decision_status"],
            "satisfied",
        )

    def test_mixed_institution_evidence(self):
        other = deepcopy(self.doc)

        other["institution_id"] = "other"
        other["prerequisite_verification"][
            "institution_id"
        ] = "other"

        result = self.assess(
            docs=[other, self.doc]
        )

        self.assertEqual(
            result["decision_status"],
            "satisfied",
        )

        self.assertIn("[2]", result["answer"])

    def test_only_foreign_evidence(self):
        self.assertEqual(
            self.assess(institution="other")["decision_status"],
            "unknown",
        )

    def test_ambiguous_same_institution(self):
        self.assertEqual(
            self.assess(
                docs=[self.doc, deepcopy(self.doc)]
            )["decision_status"],
            "unknown",
        )

    def test_historical_evidence(self):
        self.doc["historical"] = True

        self.assertEqual(
            self.assess()["decision_status"],
            "unknown",
        )

    def test_unverified_evidence(self):
        self.doc["prerequisite_verification"][
            "status"
        ] = "unverified"

        self.assertEqual(
            self.assess()["decision_status"],
            "unknown",
        )


if __name__ == "__main__":
    unittest.main()
