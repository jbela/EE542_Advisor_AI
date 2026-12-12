import unittest

from rag.policy_reranker import (
    contains_phrase,
    detect_academic_level,
    detect_policy_intent,
    rerank_policies,
)


class TestPolicyReranker(unittest.TestCase):

    def setUp(self):
        self.documents = [
            {
                "chunk_id": "graduate_1",
                "title": "Graduate Degree Requirements",
                "category": "graduate",
                "academic_level": "graduate",
                "text": "Graduate degree requirements and minimum units.",
                "institution_id": "example_university",
                "score": 0.030,
            },
            {
                "chunk_id": "undergraduate_1",
                "title": "Undergraduate Degree Requirements",
                "category": "undergraduate",
                "academic_level": "undergraduate",
                "text": "Undergraduate curriculum and required units.",
                "institution_id": "example_university",
                "score": 0.032,
            },
            {
                "chunk_id": "shared_1",
                "title": "University Academic Policies",
                "category": "shared",
                "academic_level": None,
                "text": "Students must complete their degree requirements.",
                "institution_id": "example_university",
                "score": 0.025,
            },
        ]

    def test_word_boundary(self):
        self.assertFalse(
            contains_phrase("undergraduate", "graduate")
        )

        self.assertTrue(
            contains_phrase("graduate program", "graduate")
        )

    def test_graduate_level(self):
        self.assertEqual(
            detect_academic_level("Master's degree requirements"),
            "graduate",
        )

    def test_undergraduate_level(self):
        self.assertEqual(
            detect_academic_level("Undergraduate degree requirements"),
            "undergraduate",
        )

    def test_mixed_levels(self):
        self.assertIsNone(
            detect_academic_level(
                "Compare graduate and undergraduate requirements"
            )
        )

    def test_graduate_filter(self):
        results = rerank_policies(
            "What are the graduate degree requirements?",
            self.documents,
        )

        self.assertTrue(results)

        self.assertFalse(any(
            doc["academic_level"] == "undergraduate"
            for doc in results
        ))

    def test_undergraduate_filter(self):
        results = rerank_policies(
            "What are the undergraduate degree requirements?",
            self.documents,
        )

        self.assertTrue(results)

        self.assertFalse(any(
            doc["academic_level"] == "graduate"
            for doc in results
        ))

    def test_shared_policy_preserved(self):
        results = rerank_policies(
            "What are the graduate degree requirements?",
            self.documents,
        )

        self.assertTrue(any(
            doc["category"] == "shared"
            for doc in results
        ))

    def test_accommodation_intent(self):
        self.assertEqual(
            detect_policy_intent(
                "How can I request academic accommodations?"
            ),
            "accommodations",
        )

    def test_degree_progress_intent(self):
        self.assertEqual(
            detect_policy_intent(
                "Where can I access my degree audit?"
            ),
            "degree_progress",
        )

    def test_clearance_intent(self):
        self.assertEqual(
            detect_policy_intent(
                "How do I get D-clearance for a graduate course?"
            ),
            "clearance",
        )

    def test_metadata_preserved(self):
        results = rerank_policies(
            "Graduate degree requirements",
            self.documents,
        )

        for result in results:
            self.assertEqual(
                result["institution_id"],
                "example_university",
            )

            self.assertIn("chunk_id", result)
            self.assertIn("score", result)
            self.assertIn("rerank_score", result)

    def test_top_k(self):
        results = rerank_policies(
            "Academic requirements",
            self.documents,
            top_k=1,
        )

        self.assertEqual(len(results), 1)

    def test_empty_results(self):
        self.assertEqual(
            rerank_policies("Academic requirements", []),
            [],
        )

    def test_zero_top_k(self):
        self.assertEqual(
            rerank_policies(
                "Academic requirements",
                self.documents,
                top_k=0,
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
