"""The full-scope question set is well formed and its triage is consistent.

The end-to-end run (rag/evaluate_end_to_end.py) needs the index and Ollama;
these checks run offline.
"""
import json
import unittest
from pathlib import Path

from backend.question_triage import classify_question
from rag.evaluate_end_to_end import check, summarize

PATH = Path(__file__).with_name("full_scope_questions.json")
ITEMS = json.loads(PATH.read_text(encoding="utf-8"))
KNOWN = {"category", "decision_status", "answer_source", "contains_all", "contains_any",
         "not_contains", "sources", "referral"}
# Categories that depend on the evidence decision, not only on the wording.
EVIDENCE_DEPENDENT = {"avail-02", "adv-04", "adv-05", "unk-01", "unk-02"}


class TestQuestionSet(unittest.TestCase):
    def test_schema(self):
        ids = [item["id"] for item in ITEMS]
        self.assertEqual(len(ids), len(set(ids)))
        for item in ITEMS:
            self.assertTrue(item["question"].strip(), item["id"])
            self.assertTrue(set(item["expect"]) <= KNOWN, item["id"])

    def test_covers_every_question_type(self):
        intents = {item["intent"] for item in ITEMS}
        for needed in ("exact course facts", "schedule", "corequisites", "personal prerequisites",
                       "availability", "history", "comparison", "course discovery", "syllabus",
                       "grading comparison", "policy", "OIS rule", "waiver", "specialist"):
            self.assertIn(needed, intents)
        categories = {item["expect"].get("category") for item in ITEMS}
        self.assertTrue({"routine", "advisor_review", "specialist_referral"} <= categories)

    def test_triage_matches_expected_category(self):
        for item in ITEMS:
            expected = item["expect"].get("category")
            if expected is None or item["id"] in EVIDENCE_DEPENDENT:
                continue
            decision = item["expect"].get("decision_status")
            result = classify_question(item["question"], decision)
            self.assertEqual(result["category"], expected, item["id"])


class TestScoring(unittest.TestCase):
    def test_check_and_summary(self):
        item = {"id": "x", "intent": "t", "question": "q",
                "expect": {"category": "routine", "contains_any": ["EE 503"], "sources": True}}
        good = {"answer": "Needs EE 503. [1]", "sources": [{}], "category": "routine"}
        bad = {"answer": "Needs nothing. [3]", "sources": [{}], "category": "routine"}
        self.assertTrue(all(check(item, good).values()))
        result = check(item, bad)
        self.assertFalse(result["contains_any"])
        self.assertFalse(result["citations_valid"])
        rows = [{"intent": "t", "passed": True, "checks": check(item, good), "seconds": 1.0,
                 "error": None, "answer_source": "rule", "category": "routine"}]
        self.assertEqual(summarize(rows)["pass_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
