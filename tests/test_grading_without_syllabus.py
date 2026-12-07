"""Grading questions for a course without a syllabus never borrow another course."""
import unittest
from unittest.mock import patch

from rag import advisor_retrieval
from rag.advisor_retrieval import GRADING_POLICY_PATTERN, retrieve_for_advisor


class TestGradingWithoutSyllabus(unittest.TestCase):
    def test_missing_syllabus_is_reported(self):
        with patch.object(advisor_retrieval, "find_syllabus_term", return_value=None), \
             patch("rag.syllabus_lookup.syllabus_availability",
                   return_value={"available_terms": []}):
            results = retrieve_for_advisor(
                "What is the grading policy for EE 562 in Spring 2027?", term_code="20271")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["retrieval_method"], "syllabus_unavailable")
        self.assertEqual(results[0]["course_code"], "EE 562")
        self.assertEqual(results[0]["requested_term"], "20271")

    def test_default_term_is_used_without_a_named_semester(self):
        with patch.object(advisor_retrieval, "find_syllabus_term", return_value=None), \
             patch("rag.syllabus_lookup.syllabus_availability",
                   return_value={"available_terms": ["20263"]}):
            results = retrieve_for_advisor("How is EE 562 graded?", term_code="20271")
        self.assertEqual(results[0]["retrieval_method"], "syllabus_unavailable")
        self.assertEqual(results[0]["available_terms"], ["20263"])

    def test_pattern_scope(self):
        for q in ("What is the grading policy for EE 562?", "How much is the final worth in EE 510?",
                  "What is the late policy in EE 542?", "How is EE 562 graded?"):
            self.assertTrue(GRADING_POLICY_PATTERN.search(q), q)
        for q in ("Is EE 562 worth taking?", "What are the prerequisites for EE 562?",
                  "Which courses cover machine learning?"):
            self.assertFalse(GRADING_POLICY_PATTERN.search(q), q)


if __name__ == "__main__":
    unittest.main()
