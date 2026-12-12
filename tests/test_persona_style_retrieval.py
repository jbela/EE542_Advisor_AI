import unittest
from copy import deepcopy
from unittest.mock import patch

from backend.advisor_personas import PERSONAS, frame_answer
from backend.persona_style_retrieval import (
    retrieve_style,
    load_style_examples,
)


class TestPersonaStyleRetrieval(unittest.TestCase):

    def setUp(self):
        self.question = "I'm worried about graduation."

        self.result = {
            "answer": "Review your remaining degree requirements. [1]",
            "sources": [{"title": "Example source"}],
            "decision_status": "evidence_available",
        }

    def test_dataset_coverage(self):
        examples = load_style_examples()

        self.assertEqual(len(examples), 12)

        for advisor_id in PERSONAS:
            self.assertEqual(
                sum(
                    example["advisor_id"] == advisor_id
                    for example in examples
                ),
                4,
            )

    def test_topic_specific_retrieval(self):
        scenarios = [
            ("stressed", "I'm worried about graduation."),
            ("stressed", "I'm worried about failing my final exam."),
            ("planning", "Help me choose courses for next semester."),
            ("escalation", "Can you approve my prerequisite waiver?"),
        ]

        for advisor_id in PERSONAS:
            for context, question in scenarios:
                with self.subTest(
                    advisor=advisor_id,
                    context=context,
                    question=question,
                ):
                    self.assertIsNotNone(
                        retrieve_style(advisor_id, context, question)
                    )

    def test_advisor_isolation(self):
        styles = [
            retrieve_style(
                advisor_id,
                "stressed",
                self.question,
            )["openers"][0]
            for advisor_id in PERSONAS
        ]

        self.assertEqual(len(set(styles)), 3)

        self.assertIsNone(
            retrieve_style("unknown", "stressed", self.question)
        )

    def test_context_isolation(self):
        self.assertIsNone(
            retrieve_style(
                "jennie-park",
                "found",
                self.question,
            )
        )

    def test_irrelevant_topic_fallback(self):
        self.assertIsNone(
            retrieve_style(
                "jennie-park",
                "stressed",
                "I'm worried.",
            )
        )

    def test_repetition_avoidance(self):
        for advisor_id in PERSONAS:
            style = retrieve_style(
                advisor_id,
                "stressed",
                self.question,
            )

            self.assertIsNone(
                retrieve_style(
                    advisor_id,
                    "stressed",
                    self.question,
                    recent_answers=[style["openers"][0]],
                )
            )

    def test_integrated_framing(self):
        for advisor_id in PERSONAS:
            style = retrieve_style(
                advisor_id,
                "stressed",
                self.question,
            )

            framed = frame_answer(
                advisor_id,
                self.result,
                self.question,
            )

            expected = "\n\n".join([
                style["openers"][0],
                self.result["answer"],
                style["closers"][0],
            ])

            self.assertEqual(framed, expected)

    def test_integrated_repetition_fallback(self):
        for advisor_id in PERSONAS:
            first = frame_answer(
                advisor_id,
                self.result,
                self.question,
            )

            second = frame_answer(
                advisor_id,
                self.result,
                self.question,
                history=[
                    {"role": "assistant", "content": first}
                ],
            )

            self.assertNotEqual(first, second)
            self.assertIn(self.result["answer"], second)

    def test_academic_result_preserved(self):
        original = deepcopy(self.result)

        for advisor_id in PERSONAS:
            frame_answer(
                advisor_id,
                self.result,
                self.question,
            )

        self.assertEqual(self.result, original)

    def test_concise_preference_preserved(self):
        for advisor_id in PERSONAS:
            answer = frame_answer(
                advisor_id,
                self.result,
                self.question,
                memory={"response_preference": "concise"},
            )

            self.assertTrue(
                answer.endswith(self.result["answer"])
            )

    def test_missing_dataset_fallback(self):
        with patch(
            "backend.persona_style_retrieval.load_style_examples",
            side_effect=FileNotFoundError,
        ):
            answer = frame_answer(
                "jennie-park",
                self.result,
                self.question,
            )

            self.assertIn(self.result["answer"], answer)

    def test_malformed_dataset_fallback(self):
        for examples in ({}, None, [None, {}, "invalid"]):
            with self.subTest(examples=examples):
                with patch(
                    "backend.persona_style_retrieval.load_style_examples",
                    return_value=examples,
                ):
                    self.assertIsNone(
                        retrieve_style(
                            "jennie-park",
                            "stressed",
                            self.question,
                        )
                    )


if __name__ == "__main__":
    unittest.main()
