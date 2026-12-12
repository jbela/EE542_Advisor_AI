"""Corequisites are checked by rules, counting same-term enrollment."""
import unittest

from backend.answer_quality import answer_exact_corequisites, answer_exact_prerequisites
from backend.prerequisite_service import assess_prerequisite_scenario, combine_statuses
from backend.student_question import completion_statuses, target_course
from rag.prerequisite_evaluator import evaluate_corequisites

SINGLE = {"operator": "SINGLE", "courses": ["EE 503"]}
EITHER = {"operator": "OR", "courses": ["EE 503", "EE 510"], "required_courses": 1}


def record(coreqs, prereqs=None, verified=False, historical=False):
    return {
        "institution_id": "usc",
        "id": "20271_EE 535", "title": "EE 535 - Example", "text": "Course: EE 535",
        "url": "https://classes.usc.edu/term/20271/course/EE535",
        "category": "course", "retrieval_method": "exact", "course_code": "EE 535",
        "term_code": "20261" if historical else "20271", "requested_term": "20271",
        "historical": historical, "corequisites_structured": coreqs,
        "prerequisites_structured": prereqs,
        "prerequisite_verification": {
            "status": "verified",
            "institution_id": "usc",
        } if verified else None,
    }


class TestEvaluateCorequisites(unittest.TestCase):
    def test_same_term_enrollment_meets_corequisite(self):
        self.assertEqual(evaluate_corequisites(SINGLE, set(), {"EE 503"}), "satisfied")

    def test_completed_course_meets_corequisite(self):
        self.assertEqual(evaluate_corequisites(SINGLE, {"EE503"}), "satisfied")

    def test_not_taken_and_not_concurrent_is_not_met(self):
        self.assertEqual(evaluate_corequisites(SINGLE, set(), set(), {"EE 503"}), "not_satisfied")

    def test_unmentioned_course_is_unknown(self):
        self.assertEqual(evaluate_corequisites(SINGLE, {"EE 450"}), "unknown")

    def test_or_rule(self):
        self.assertEqual(evaluate_corequisites(EITHER, set(), {"EE 510"}), "satisfied")

    def test_unverified_or_missing_rules_are_unknown(self):
        self.assertEqual(evaluate_corequisites({"operator": "UNVERIFIED"}, {"EE 503"}), "unknown")
        self.assertEqual(evaluate_corequisites(None, {"EE 503"}), "unknown")
        self.assertEqual(evaluate_corequisites([], {"EE 503"}), "none_listed")

    def test_taking_now_overrides_not_completed(self):
        self.assertEqual(
            evaluate_corequisites(SINGLE, set(), {"EE 503"}, {"EE 503"}), "satisfied")

    def test_invalid_codes_are_unknown(self):
        self.assertEqual(evaluate_corequisites(SINGLE, {"not a course"}), "unknown")


class TestQuestionParsing(unittest.TestCase):
    def test_concurrent_enrollment(self):
        statuses = completion_statuses(
            "I'm currently taking EE 503 this semester. Can I take EE 535?")
        self.assertEqual(statuses["concurrent"], {"EE 503"})
        self.assertEqual(statuses["completed"], set())

    def test_planned_same_term_enrollment(self):
        statuses = completion_statuses(
            "I will take EE 503 concurrently. Can I take EE 535?")
        self.assertEqual(statuses["concurrent"], {"EE 503"})

    def test_completed_and_concurrent(self):
        statuses = completion_statuses(
            "I have completed EE 441 and I'm taking EE 503 this term. Can I take EE 535?")
        self.assertEqual(statuses["completed"], {"EE 441"})
        self.assertEqual(statuses["concurrent"], {"EE 503"})

    def test_concurrent_course_is_not_the_target(self):
        self.assertEqual(
            target_course("I'm taking EE 503 right now. Can I take EE 535?"), "EE 535")

    def test_status_claim_semester_is_not_the_question_semester(self):
        from backend.student_question import without_status_claims
        from rag.advisor_retrieval import extract_semester
        question = "I'm currently taking EE 503 this semester. Can I take EE 535?"
        self.assertIsNone(extract_semester(without_status_claims(question)))
        self.assertEqual(extract_semester(without_status_claims(
            "I'm taking EE 503 this semester. Can I take EE 535 in Spring 2027?")), "20271")

    def test_plain_completion_has_no_concurrent_key(self):
        self.assertNotIn("concurrent", completion_statuses(
            "I have completed EE 503. Can I take EE 562?"))


class TestCorequisiteAnswers(unittest.TestCase):
    def test_scenario_includes_corequisite_result(self):
        result = assess_prerequisite_scenario(
            "I'm taking EE 503 this semester. Can I take EE 535?", [record(SINGLE)])
        self.assertIn("you meet the listed corequisites for EE 535", result["answer"])
        # No verified prerequisite rule, so the overall decision stays unknown.
        self.assertEqual(result["decision_status"], "unknown")

    def test_both_checks_must_pass(self):
        prereqs = {"operator": "SINGLE", "courses": ["EE 441"]}
        result = assess_prerequisite_scenario(
            "I have completed EE 441 and I'm taking EE 503 this term. Can I take EE 535?",
            [record(SINGLE, prereqs, verified=True)])
        self.assertEqual(result["decision_status"], "satisfied")

    def test_missing_corequisite_fails(self):
        prereqs = {"operator": "SINGLE", "courses": ["EE 441"]}
        result = assess_prerequisite_scenario(
            "I have completed EE 441 but I haven't taken EE 503. Can I take EE 535?",
            [record(SINGLE, prereqs, verified=True)])
        self.assertEqual(result["decision_status"], "not_satisfied")
        self.assertIn("same term", result["answer"])

    def test_no_corequisites_leaves_prerequisite_answer_unchanged(self):
        prereqs = {"operator": "SINGLE", "courses": ["EE 441"]}
        result = assess_prerequisite_scenario(
            "I have completed EE 441. Can I take EE 535?",
            [record(None, prereqs, verified=True)])
        self.assertNotIn("corequisite", result["answer"].lower())
        self.assertEqual(result["decision_status"], "satisfied")

    def test_historical_record_is_not_used_for_decision(self):
        result = assess_prerequisite_scenario(
            "I'm taking EE 503 this semester. Can I take EE 535?",
            [record(SINGLE, historical=True)])
        self.assertNotIn("you meet", result["answer"])

    def test_direct_corequisite_question(self):
        answer = answer_exact_corequisites("What are the corequisites for EE 535?",
                                           [record(SINGLE)])
        self.assertIn("EE 503", answer)
        self.assertIn("[1]", answer)

    def test_direct_question_without_listed_corequisites(self):
        answer = answer_exact_corequisites("Does EE 535 have any corequisites?",
                                           [record(None)])
        self.assertIn("does not establish that none are required", answer)

    def test_prerequisite_answer_mentions_corequisites(self):
        answer = answer_exact_prerequisites("What are the prerequisites for EE 535?",
                                            [record(SINGLE)])
        self.assertIn("Corequisites listed for EE 535", answer)

    def test_combine_statuses(self):
        self.assertEqual(combine_statuses("satisfied", "none_listed"), "satisfied")
        self.assertEqual(combine_statuses("unknown", "not_satisfied"), "not_satisfied")
        self.assertEqual(combine_statuses("satisfied", "unknown"), "unknown")


if __name__ == "__main__":
    unittest.main()
