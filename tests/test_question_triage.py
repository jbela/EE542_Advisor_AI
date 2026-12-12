"""Questions are sorted into routine, advisor review, and specialist referral."""
import unittest
from unittest.mock import patch

from backend import main
from backend.question_triage import (
    ADVISOR_REVIEW, ROUTINE, SPECIALIST, classify_question, referral_text,
)


def roles(result):
    return [office["role"] for office in result["referrals"]]


class TestClassification(unittest.TestCase):
    def test_routine_course_facts(self):
        for q in ("What are the prerequisites for EE 562?",
                  "When does EE 562 meet in Spring 2027?",
                  "Which courses cover machine learning?",
                  "How much is the final project worth in EE 542?"):
            result = classify_question(q, "evidence_available")
            self.assertEqual(result["category"], ROUTINE, q)
            self.assertEqual(result["referrals"], [], q)

    def test_advisor_review_topics(self):
        for q in ("Can I waive EE 503?",
                  "Can EE 441 substitute for EE 510 in my MS degree?",
                  "Will EE 599 count toward my degree requirements?",
                  "How do I get D-clearance for EE 562?",
                  "Can I take more than 18 units next semester?"):
            self.assertEqual(classify_question(q)["category"], ADVISOR_REVIEW, q)

    def test_specialist_topics(self):
        cases = {
            "I'm on an F-1 visa. Can I work off campus?": "international",
            "How do I apply for CPT?": "international",
            "I need accommodations for extra time on exams.": "accessibility",
            "Is there a scholarship for ECE students?": "financial_aid",
            "I'm feeling overwhelmed and anxious about finals.": "wellbeing",
            "How do I get an official transcript?": "registration",
            "I missed the midterm in EE 510. Can I get a make-up exam?": "instructor",
        }
        for q, role in cases.items():
            result = classify_question(q)
            self.assertEqual(result["category"], SPECIALIST, q)
            self.assertEqual(roles(result)[0], role, q)

    def test_specialist_and_advisor_together(self):
        result = classify_question("As an F-1 student, can I get a waiver for EE 503?")
        self.assertEqual(result["category"], SPECIALIST)
        self.assertIn("international", roles(result))
        self.assertIn("advising_graduate", roles(result))

    def test_evidence_decisions_escalate(self):
        self.assertEqual(
            classify_question("Which courses should I take next semester?",
                              "student_context_required")["category"], ADVISOR_REVIEW)
        self.assertEqual(
            classify_question("Tell me about EE 999", "course_not_found")["category"],
            ADVISOR_REVIEW)

    def test_advising_level(self):
        self.assertEqual(roles(classify_question("Can I waive EE 503?")), ["advising_graduate"])
        self.assertEqual(roles(classify_question("Can I waive EE 202?")),
                         ["advising_undergraduate"])
        self.assertEqual(roles(classify_question("As an undergraduate, can I petition?")),
                         ["advising_undergraduate"])
        self.assertEqual(len(classify_question("Can I file a petition?")["referrals"]), 2)

    def test_semester_names_are_not_course_levels(self):
        self.assertEqual(roles(classify_question("Can I file a petition in Fall 2026?")),
                         ["advising_graduate", "advising_undergraduate"])

    def test_referrals_only_use_configured_links(self):
        result = classify_question("I need accommodations and a scholarship.")
        for office in result["referrals"]:
            self.assertTrue(office["url"] is None or office["url"].startswith("https://"))


class TestReferralText(unittest.TestCase):
    def test_routine_has_no_note(self):
        self.assertIsNone(referral_text(classify_question("What is EE 562?"), "EE 562 is..."))

    def test_note_links_office(self):
        note = referral_text(classify_question("How do I apply for CPT?"), "Some answer.")
        self.assertIn("[USC Office of International Services (OIS)](https://ois.usc.edu/)", note)

    def test_office_already_named_is_skipped(self):
        triage = classify_question("How do I apply for CPT?")
        self.assertIsNone(referral_text(triage, "Contact OIS to apply."))


class TestAskResponse(unittest.IsolatedAsyncioTestCase):
    async def test_waiver_question_gets_category_and_referral(self):
        with patch.object(main, "get_context", return_value=[]), \
             patch.object(main.httpx, "AsyncClient") as client:
            result = await main.ask(main.Question(question="Can I waive EE 503?"))
        client.assert_not_called()
        self.assertEqual(result["category"], ADVISOR_REVIEW)
        self.assertEqual(result["referrals"][0]["role"], "advising_graduate")
        self.assertIn("Ask an advisor to confirm", result["answer"])
        self.assertEqual(result["answer_source"], "rule")

    async def test_routine_answer_is_unchanged(self):
        docs = [{"institution_id": "usc", "id": "x", "title": "EE 562 - Random Processes", "text": "Course: EE 562",
                 "url": "https://classes.usc.edu/term/20271/course/EE562",
                 "category": "course", "retrieval_method": "exact", "course_code": "EE 562",
                 "term_code": "20271", "requested_term": "20271", "historical": False,
                 "prerequisites_structured": None}]
        with patch.object(main, "get_context", return_value=docs):
            result = await main.ask(main.Question(
                question="What are the prerequisites for EE 562?"))
        self.assertEqual(result["category"], ROUTINE)
        self.assertNotIn("Ask an advisor", result["answer"])


if __name__ == "__main__":
    unittest.main()
