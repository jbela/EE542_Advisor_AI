"""The course benchmark is well formed and its generated checks match the records."""
import json
import unittest
from pathlib import Path

from rag.evaluate_courses import LABELED, golden_questions, requirement_codes, summarize

KNOWN_EXPECT = {"category", "decision_status", "answer_source", "contains_all", "contains_any",
                "not_contains", "sources", "referral"}


class TestLabeledSet(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(LABELED).read_text(encoding="utf-8"))

    def test_schema(self):
        ids = [q["id"] for q in self.data["questions"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertRegex(self.data["reference_date"], r"^\d{4}-\d{2}-\d{2}$")
        for q in self.data["questions"]:
            self.assertTrue(set(q["expect"]) <= KNOWN_EXPECT, q["id"])
            self.assertTrue(set(q.get("parse", {})) <= {"courses", "terms"}, q["id"])
            for term in q.get("parse", {}).get("terms", []):
                self.assertRegex(term, r"^\d{4}[123]$", q["id"])

    def test_groups_cover_course_question_types(self):
        groups = {q["group"] for q in self.data["questions"]}
        for needed in ("course codes", "semesters", "record fields", "course titles",
                       "multiple courses", "eligibility", "catalog queries", "discovery",
                       "offering history", "unknown or missing"):
            self.assertIn(needed, groups)


class TestGolden(unittest.TestCase):
    def test_requirement_codes(self):
        rule = {"operator": "AND", "groups": [
            {"operator": "SINGLE", "courses": ["EE 503"]},
            {"operator": "OR", "courses": ["EE 441", "EE 510"]}]}
        self.assertEqual(requirement_codes(rule), ["EE 503", "EE 441", "EE 510"])
        self.assertEqual(requirement_codes(None), [])

    def test_generated_questions_use_record_values(self):
        items = {i["id"]: i for i in golden_questions("20271")}
        self.assertIn("Random Processes in Engineering",
                      items["title:EE 562"]["expect"]["contains_all"])
        self.assertIn("30991", items["schedule:EE 562"]["expect"]["contains_all"])
        self.assertIn("Mitra", items["instructor:EE 562"]["expect"]["contains_any"])
        for item in items.values():
            self.assertEqual(item["expect"]["answer_source"], "rule")

    def test_summary(self):
        rows = [{"group": "g", "parse_ok": True, "answer_ok": False},
                {"group": "g", "parse_ok": True, "answer_ok": True}]
        summary = summarize(rows)
        self.assertEqual(summary["answer_accuracy"], 0.5)
        self.assertEqual(summary["fully_correct"], 1)


if __name__ == "__main__":
    unittest.main()
