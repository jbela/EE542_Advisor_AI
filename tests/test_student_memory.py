import unittest

from backend.student_memory import extract_student_memory


class TestStudentMemory(unittest.TestCase):

    def test_explicit_student_information(self):
        history = [
            {"role": "user", "content": "I'm a master's student."},
            {"role": "user", "content": "I'm interested in machine learning."},
            {"role": "user", "content": "I want to work in robotics."},
            {"role": "user", "content": "I prefer concise answers."},
        ]

        memory = extract_student_memory(history)

        self.assertEqual(memory["academic_level"], "graduate")
        self.assertEqual(memory["academic_interest"], "machine learning")
        self.assertEqual(memory["career_goal"], "robotics")
        self.assertEqual(memory["response_preference"], "concise")

    def test_undergraduate_level(self):
        memory = extract_student_memory(
            [],
            "I'm an undergraduate student.",
        )

        self.assertEqual(
            memory["academic_level"],
            "undergraduate",
        )

    def test_latest_preference_wins(self):
        memory = extract_student_memory(
            [
                {
                    "role": "user",
                    "content": "I prefer concise answers.",
                },
            ],
            "I prefer detailed answers.",
        )

        self.assertEqual(
            memory["response_preference"],
            "detailed",
        )

    def test_latest_interest_wins(self):
        memory = extract_student_memory(
            [
                {
                    "role": "user",
                    "content": "I'm interested in robotics.",
                },
            ],
            "I'm interested in computer vision.",
        )

        self.assertEqual(
            memory["academic_interest"],
            "computer vision",
        )

    def test_assistant_information_ignored(self):
        memory = extract_student_memory([
            {
                "role": "assistant",
                "content": "I'm a master's student.",
            },
        ])

        self.assertIsNone(memory["academic_level"])

    def test_hypothetical_information_ignored(self):
        questions = [
            "What if I'm a master's student?",
            "I'm not a graduate student.",
            "Pretend I'm a master's student.",
            "What courses teach machine learning?",
        ]

        for question in questions:
            with self.subTest(question=question):
                memory = extract_student_memory([], question)

                self.assertTrue(
                    all(value is None for value in memory.values())
                )

    def test_separate_conversations(self):
        first = extract_student_memory(
            [],
            "I'm interested in robotics.",
        )

        second = extract_student_memory([])

        self.assertEqual(first["academic_interest"], "robotics")
        self.assertIsNone(second["academic_interest"])

    def test_empty_history(self):
        memory = extract_student_memory([])

        self.assertTrue(
            all(value is None for value in memory.values())
        )


    def test_combined_student_profile(self):
        memory = extract_student_memory(
            [],
            "I'm a master's student interested in robotics.",
        )
        self.assertEqual(memory["academic_level"], "graduate")
        self.assertEqual(memory["academic_interest"], "robotics")

    def test_combined_profile_normalization(self):
        memory = extract_student_memory(
            [],
            "I'm a master's student interested in robotics now.",
        )
        self.assertEqual(memory["academic_interest"], "robotics")

    def test_shorter_answers_preference(self):
        memory = extract_student_memory(
            [],
            "I prefer shorter answers from now on.",
        )
        self.assertEqual(memory["response_preference"], "concise")

    def test_natural_interest_correction(self):
        history = [
            {
                "role": "user",
                "content": "I'm interested in robotics.",
            },
        ]
        memory = extract_student_memory(
            history,
            "Actually, I'm more interested in computer vision now.",
        )
        self.assertEqual(memory["academic_interest"], "computer vision")

    def test_selective_forgetting_combined_profile(self):
        history = [
            {
                "role": "user",
                "content": "I'm a master's student interested in robotics.",
            },
            {
                "role": "user",
                "content": "I prefer shorter answers from now on.",
            },
            {
                "role": "user",
                "content": "Forget my academic interests.",
            },
        ]
        memory = extract_student_memory(history)
        self.assertIsNone(memory["academic_interest"])
        self.assertEqual(memory["academic_level"], "graduate")
        self.assertEqual(memory["response_preference"], "concise")

    def test_assistant_biography_not_remembered(self):
        history = [
            {
                "role": "assistant",
                "content": "You completed EE 503 and interned at Amazon.",
            },
        ]
        memory = extract_student_memory(history)
        self.assertTrue(
            all(value is None for value in memory.values())
        )


if __name__ == "__main__":
    unittest.main()
