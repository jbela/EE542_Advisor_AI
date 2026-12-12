"""USC requisite groups convert to rules exactly as classes.usc.edu shows them."""
import json
import unittest
from pathlib import Path

from backend.prerequisite_service import assess_prerequisite_scenario, format_rule
from ingestion.requisite_rules import render_usc, rule_from_usc
from rag.prerequisite_evaluator import evaluate_group

ROOT = Path(__file__).resolve().parents[1]


def option(code, *ands):
    return {"courseSpace": code, "ands": [{"courseSpace": a} for a in ands]}


def group(k, *options):
    return {"requiredCourses": k, "courseOptions": list(options)}


class TestConversion(unittest.TestCase):
    def test_single_and_choice(self):
        raw = [group(1, option("EE 503")), group(1, option("EE 441"), option("EE 510"))]
        self.assertEqual(render_usc(raw), "EE 503 and 1 from (EE 441 or EE 510)")
        self.assertEqual(rule_from_usc(raw), {"operator": "AND", "groups": [
            {"operator": "SINGLE", "courses": ["EE 503"]},
            {"operator": "OR", "courses": ["EE 441", "EE 510"], "required_courses": 1}]})

    def test_all_required_group(self):
        raw = [group(2, option("EE 201"), option("EE 202"))]
        self.assertEqual(render_usc(raw), "(EE 201 and EE 202)")
        self.assertEqual(rule_from_usc(raw), {"operator": "AND", "courses": ["EE 201", "EE 202"]})

    def test_option_with_ands(self):
        raw = [group(1, option("EE 101", "EE 102"), option("EE 103"))]
        self.assertEqual(render_usc(raw), "1 from ((EE 101 and EE 102) or EE 103)")
        rule = rule_from_usc(raw)
        self.assertEqual(format_rule(rule), "one of ((EE 101 and EE 102) or EE 103)")
        self.assertEqual(evaluate_group(rule, {"EE 101", "EE 102"}), "satisfied")
        self.assertEqual(evaluate_group(rule, {"EE 101"}, {"EE 102", "EE 103"}), "not_satisfied")

    def test_empty_and_malformed(self):
        self.assertEqual(rule_from_usc(None), [])
        self.assertEqual(rule_from_usc([]), [])
        self.assertIsNone(rule_from_usc([group(3, option("EE 101"))]))
        self.assertIsNone(rule_from_usc([group(1, {"courseSpace": "not a code"})]))

    def test_hand_verified_rules_agree(self):
        """The converter reproduces the two rules checked by hand on the site."""
        courses = json.loads((ROOT / "data/courses/ee_20271.json").read_text(encoding="utf-8"))
        raw = {c["course_code"]: c["prerequisites"] for c in courses["courses"]}
        self.assertEqual(render_usc(raw["EE 562"]), "EE 503 and 1 from (EE 441 or EE 510)")
        self.assertEqual(render_usc(raw["EE 597"]), "EE 450 and EE 503")
        self.assertEqual(rule_from_usc(raw["EE 597"]),
                         {"operator": "AND", "courses": ["EE 450", "EE 503"]})


def record(prereqs, restrictions=None):
    return {"institution_id": "usc", "course_code": "EE 501", "title": "EE 501 - Example", "url": "https://classes.usc.edu/",
            "retrieval_method": "exact", "term_code": "20271", "requested_term": "20271",
            "historical": False, "prerequisites_structured": prereqs,
            "corequisites_structured": None, "restrictions": restrictions,
            "prerequisite_verification": {"status": "verified", "institution_id": "usc"}}


class TestEligibility(unittest.TestCase):
    def test_none_listed(self):
        result = assess_prerequisite_scenario("I have completed EE 141. Can I take EE 501?",
                                              [record([])])
        self.assertEqual(result["decision_status"], "satisfied")
        self.assertIn("shows no prerequisites", result["answer"])
        self.assertIn("does not guarantee registration", result["answer"])

    def test_restrictions_are_reported(self):
        result = assess_prerequisite_scenario(
            "I have completed EE 141. Can I take EE 501?",
            [record([], [{"groupDescription": "Graduate students", "restriction": "Inclusive"}])])
        self.assertIn("open only to Graduate students", result["answer"])


if __name__ == "__main__":
    unittest.main()
