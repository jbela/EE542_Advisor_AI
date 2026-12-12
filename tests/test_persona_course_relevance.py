import unittest

from backend.quality_improvements import (
    course_terms,
    course_discovery_answer,
    topic_match_score,
)


class TestPersonaCourseRelevance(unittest.TestCase):

    def make_doc(self, code, title, description):
        return {
            "course_code": code,
            "title": title,
            "url": "https://example.edu/course/" + code.replace(" ", ""),
            "retrieval_method": "semantic_bge",
            "text": "Description: " + description,
        }

    def test_academic_level_not_topic(self):
        self.assertEqual(
            course_terms(
                "Which graduate EE courses teach computer vision?"
            ),
            {"computer", "vision"},
        )

    def test_generic_computer_match_rejected(self):
        question = "Which graduate EE courses teach computer vision?"

        self.assertEqual(
            topic_match_score(
                question,
                "Electrical and computer engineering research.",
                course_terms(question),
            ),
            0,
        )

    def test_image_processing_relevant(self):
        question = "Which graduate EE courses teach computer vision?"

        self.assertGreater(
            topic_match_score(
                question,
                "Image enhancement and edge detection.",
                course_terms(question),
            ),
            0,
        )

    def test_computer_vision_recommendations(self):
        docs = [
            self.make_doc(
                "EE 698",
                "Doctoral Seminar Series",
                "Electrical and computer engineering research.",
            ),
            self.make_doc(
                "EE 569",
                "Introduction to Digital Image Processing",
                "Image enhancement, edge detection and texture analysis.",
            ),
            self.make_doc(
                "EE 541",
                "Deep Learning",
                "Deep learning frameworks for training multilayer "
                "perceptrons, convolutional and recurrent neural networks.",
            ),
        ]

        answer = course_discovery_answer(
            "Which graduate EE courses teach computer vision?",
            docs,
        )

        self.assertIn("EE 569", answer)
        self.assertIn("EE 541", answer)
        self.assertNotIn("EE 698", answer)

        self.assertLess(
            answer.index("EE 569"),
            answer.index("EE 541"),
        )

    def test_machine_learning_recommendations(self):
        docs = [
            self.make_doc(
                "EE 508",
                "Hardware Foundations of Machine Learning",
                "Introduction to ML accelerators.",
            ),
            self.make_doc(
                "EE 559",
                "Machine Learning I",
                "Supervised classification and learning algorithms.",
            ),
            self.make_doc(
                "EE 541",
                "Deep Learning",
                "Deep learning frameworks.",
            ),
            self.make_doc(
                "EE 698",
                "Doctoral Seminar",
                "Graduate research in computer engineering.",
            ),
        ]

        answer = course_discovery_answer(
            "Which graduate EE courses teach machine learning?",
            docs,
        )

        for code in ("EE 508", "EE 559", "EE 541"):
            self.assertIn(code, answer)

        self.assertNotIn("EE 698", answer)

    def test_other_topics_preserve_existing_matching(self):
        question = "Which courses teach networking?"

        self.assertGreater(
            topic_match_score(
                question,
                "Computer networking and communication protocols.",
                course_terms(question),
            ),
            0,
        )

    def test_no_relevant_courses(self):
        docs = [
            self.make_doc(
                "EE 698",
                "Doctoral Seminar",
                "Electrical and computer engineering research.",
            )
        ]

        self.assertIsNone(
            course_discovery_answer(
                "Which courses teach computer vision?",
                docs,
            )
        )


if __name__ == "__main__":
    unittest.main()
