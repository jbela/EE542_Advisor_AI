import unittest

from rag.course_relevance import topic_relevance


class TestCourseRelevance(unittest.TestCase):

    def test_machine_learning(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach machine learning?",
                "Machine Learning for Engineers",
                "Regression and classification using machine learning.",
            ),
            0,
        )

    def test_deep_learning_related_to_ml(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach machine learning?",
                "Deep Learning",
                "Training convolutional neural networks.",
            ),
            0,
        )

    def test_academic_level_not_topic(self):
        self.assertEqual(
            topic_relevance(
                "Which undergraduate courses teach machine learning?",
                "Undergraduate Thesis",
                "For the undergraduate degree.",
            ),
            0,
        )

    def test_wireless_networks(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach computer networks?",
                "Wireless Networks",
                "Introduction to wireless networking technologies.",
            ),
            0,
        )

    def test_network_processor(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach computer networks?",
                "Network Processor Design",
                "Design of a network processor in a network testbed.",
            ),
            0,
        )

    def test_neural_networks_not_computer_networks(self):
        self.assertEqual(
            topic_relevance(
                "Which courses teach computer networks?",
                "Deep Learning",
                "Training recurrent neural networks.",
            ),
            0,
        )

    def test_generic_engineering_not_networking(self):
        self.assertEqual(
            topic_relevance(
                "Which courses teach computer networks?",
                "Doctoral Seminar",
                "Electrical and computer engineering research.",
            ),
            0,
        )

    def test_signal_processing(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach signal processing?",
                "Spatial Audio",
                "Fundamentals of audio signal processing.",
            ),
            0,
        )

    def test_speech_recognition(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach signal processing?",
                "Speech Recognition",
                "Speech synthesis and echo cancellation.",
            ),
            0,
        )

    def test_unknown_topic_fallback(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach robotics?",
                "Introduction to Robotics",
                "Robot design and robotics applications.",
            ),
            0,
        )

    def test_unrelated_unknown_topic(self):
        self.assertEqual(
            topic_relevance(
                "Which courses teach robotics?",
                "Digital Communications",
                "Communication systems and modulation.",
            ),
            0,
        )

    def test_missing_description(self):
        self.assertEqual(
            topic_relevance(
                "Which courses teach machine learning?",
                "Machine Learning",
                "",
            ),
            0,
        )

    def test_case_insensitive(self):
        self.assertGreater(
            topic_relevance(
                "Which courses teach MACHINE LEARNING?",
                "Machine Learning",
                "Introduction to MACHINE LEARNING.",
            ),
            0,
        )

    def test_empty_question(self):
        self.assertEqual(
            topic_relevance(
                "",
                "Machine Learning",
                "Introduction to machine learning.",
            ),
            0,
        )


if __name__ == "__main__":
    unittest.main()
