import unittest
from copy import deepcopy

from backend.advisor_personas import frame_academic_answer
from backend.personality_config import (
    load_personality_config,
    validate_config,
    list_personalities,
)


class TestAcademicPersonalityV2(unittest.TestCase):

    def setUp(self):
        self.answer = (
            "EE 562 requires EE 503 and either EE 441 "
            "or EE 510. [1]"
        )

        self.result = {
            "answer": self.answer,
            "sources": [{"title": "Course catalogue"}],
            "decision_status": "evidence_available",
            "category": "routine",
        }

    def test_original_answer_preserved(self):
        for advisor in list_personalities():
            answer = frame_academic_answer(
                advisor,
                self.result,
                "What are the prerequisites?",
            )

            self.assertIn(self.answer, answer)
            self.assertEqual(answer.count(self.answer), 1)

    def test_result_not_mutated(self):
        original = deepcopy(self.result)

        for advisor in list_personalities():
            frame_academic_answer(
                advisor,
                self.result,
                "What are the prerequisites?",
            )

        self.assertEqual(self.result, original)

    def test_arjun_direct_answer(self):
        answer = frame_academic_answer(
            "arjun-patel",
            self.result,
            "What are the prerequisites?",
        )

        self.assertEqual(answer, self.answer)

    def test_daniel_routine_answer(self):
        answer = frame_academic_answer(
            "daniel-brooks",
            self.result,
            "What are the prerequisites?",
        )

        self.assertEqual(answer, self.answer)

    def test_jennie_contextual_introduction(self):
        answer = frame_academic_answer(
            "jennie-park",
            self.result,
            "What are the prerequisites?",
        )

        self.assertNotEqual(answer, self.answer)
        self.assertTrue(answer.endswith(self.answer))

    def test_distinct_planning_presentations(self):
        answers = [
            frame_academic_answer(
                advisor,
                self.result,
                "Which courses should I take?",
            )
            for advisor in list_personalities()
        ]

        self.assertEqual(len(set(answers)), 3)

    def test_concise_preference(self):
        for advisor in list_personalities():
            answer = frame_academic_answer(
                advisor,
                self.result,
                "Which courses should I take?",
                memory={"response_preference": "concise"},
            )

            self.assertEqual(answer, self.answer)

    def test_unknown_advisor(self):
        self.assertEqual(
            frame_academic_answer(
                "unknown",
                self.result,
                "Example question",
            ),
            self.answer,
        )

    def test_no_advisor(self):
        self.assertEqual(
            frame_academic_answer(
                None,
                self.result,
                "Example question",
            ),
            self.answer,
        )

    def test_unverified_answer_unchanged(self):
        result = dict(
            self.result,
            sources=[],
            decision_status="evidence_unavailable",
        )

        for advisor in list_personalities():
            self.assertEqual(
                frame_academic_answer(
                    advisor,
                    result,
                    "I'm worried about this requirement.",
                ),
                self.answer,
            )

    def test_specialist_referral_unchanged(self):
        result = dict(
            self.result,
            category="specialist_referral",
        )

        for advisor in list_personalities():
            self.assertEqual(
                frame_academic_answer(
                    advisor,
                    result,
                    "Can I change my visa status?",
                ),
                self.answer,
            )

    def test_repeated_framing_suppressed(self):
        question = "What are the prerequisites?"

        first = frame_academic_answer(
            "jennie-park",
            self.result,
            question,
        )

        second = frame_academic_answer(
            "jennie-park",
            self.result,
            question,
            history=[
                {"role": "assistant", "content": first}
            ],
        )

        self.assertNotEqual(first, second)

        third = frame_academic_answer(
            "jennie-park",
            self.result,
            question,
            history=[
                {"role": "assistant", "content": first},
                {"role": "assistant", "content": second},
            ],
        )

        self.assertEqual(third, self.answer)

    def test_invalid_position_rejected(self):
        config = load_personality_config()

        config["profiles"]["daniel-brooks"][
            "academic_presentation"
        ]["found"]["position"] = "invalid"

        with self.assertRaises(ValueError):
            validate_config(config)

    def test_missing_phrases_rejected(self):
        config = load_personality_config()

        config["profiles"]["jennie-park"][
            "academic_presentation"
        ]["found"]["phrases"] = []

        with self.assertRaises(ValueError):
            validate_config(config)


if __name__ == "__main__":
    unittest.main()
