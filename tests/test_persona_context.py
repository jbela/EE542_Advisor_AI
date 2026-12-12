import unittest
from copy import deepcopy

from backend.persona_context import detect_persona_context
from backend.persona_behaviors import BEHAVIORS
from backend.persona_style_retrieval import retrieve_style
from backend.advisor_personas import PERSONAS, frame_answer


class TestPersonaContext(unittest.TestCase):

    def test_context_detection(self):
        scenarios = [
            ("What are the prerequisites?", {}, True, "found"),
            ("What is the grading breakdown?", {}, False, "unverified"),
            ("I'm worried about graduation.", {}, True, "stressed"),
            ("I'm overwhelmed.", {}, False, "stressed"),
            ("Help me plan my next semester.", {}, True, "planning"),
            ("Can I take EE 562?",
             {"decision_status": "satisfied"}, True, "satisfied"),
            ("Can I take EE 562?",
             {"decision_status": "not_satisfied"}, True, "not_satisfied"),
            ("Which courses should I take?",
             {"decision_status": "student_context_required"},
             False, "clarification"),
            ("Can you approve my waiver?",
             {"decision_status": "advisor_verification_required"},
             True, "escalation"),
            ("Can you guarantee enrollment?",
             {"decision_status": "no_enrollment_guarantee"},
             True, "escalation"),
            ("Can I take fewer classes?",
             {"category": "specialist_referral"},
             True, "escalation"),
            ("Can I take this course?",
             {"decision_status": "unknown"}, True, "unverified"),
        ]

        for question, metadata, has_sources, expected in scenarios:
            with self.subTest(question=question, expected=expected):
                result = {
                    **metadata,
                    "sources": [{}] if has_sources else [],
                }

                self.assertEqual(
                    detect_persona_context(question, result),
                    expected,
                )

    def test_escalation_overrides_stress(self):
        result = {
            "sources": [{}],
            "decision_status": "advisor_verification_required",
        }

        self.assertEqual(
            detect_persona_context(
                "I'm worried. Can you approve my waiver?",
                result,
            ),
            "escalation",
        )

    def test_unsupported_eligibility(self):
        for status in ("satisfied", "not_satisfied"):
            with self.subTest(status=status):
                self.assertEqual(
                    detect_persona_context(
                        "Can I take EE 562?",
                        {"sources": [], "decision_status": status},
                    ),
                    "unverified",
                )

    def test_specialist_referral_priority(self):
        result = {
            "sources": [{}],
            "decision_status": "satisfied",
            "category": "specialist_referral",
        }

        self.assertEqual(
            detect_persona_context("Example question", result),
            "escalation",
        )

    def test_all_advisors_have_complete_profiles(self):
        expected = {
            "stressed",
            "planning",
            "satisfied",
            "not_satisfied",
            "clarification",
            "escalation",
        }

        self.assertEqual(set(PERSONAS), set(BEHAVIORS))

        for advisor_id in PERSONAS:
            self.assertEqual(
                set(BEHAVIORS[advisor_id]),
                expected,
            )

            for style in BEHAVIORS[advisor_id].values():
                self.assertTrue(style["openers"])
                self.assertTrue(style["closers"])

    def test_contextual_framing_preserves_answer(self):
        scenarios = [
            ("I'm worried about graduation.", {}, "stressed"),
            ("Help me plan my next semester.", {}, "planning"),
            ("Can I take this course?",
             {"decision_status": "satisfied"}, "satisfied"),
            ("Can I take this course?",
             {"decision_status": "not_satisfied"}, "not_satisfied"),
            ("Which courses should I take?",
             {"decision_status": "student_context_required"},
             "clarification"),
            ("Can you approve my waiver?",
             {"decision_status": "advisor_verification_required"},
             "escalation"),
        ]

        for question, metadata, context in scenarios:
            for advisor_id in PERSONAS:
                with self.subTest(advisor=advisor_id, context=context):
                    result = {
                        "answer": "Original academic answer. [1]",
                        "sources": [{"title": "Example source"}],
                        **metadata,
                    }

                    original = deepcopy(result)

                    framed = frame_answer(
                        advisor_id,
                        result,
                        question,
                    )

                    style = retrieve_style(
                        advisor_id,
                        context,
                        question,
                    )

                    if style is None:
                        style = BEHAVIORS[advisor_id][context]

                    opener, body, closer = framed.split("\n\n", 2)

                    self.assertIn(opener, style["openers"])
                    self.assertEqual(body, original["answer"])
                    self.assertIn(closer, style["closers"])
                    self.assertEqual(result, original)

    def test_unknown_advisor_preserves_answer(self):
        result = {
            "answer": "Original academic answer.",
            "sources": [],
        }

        self.assertEqual(
            frame_answer("unknown", result, "Example question"),
            result["answer"],
        )


if __name__ == "__main__":
    unittest.main()
