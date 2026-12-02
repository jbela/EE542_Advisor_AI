"""Test institution-aware hybrid retrieval using synthetic documents."""

import unittest
from unittest.mock import patch

import numpy as np

from rag import retrieve as retrieval


class FakeModel:
    def encode(self, texts, **kwargs):
        return np.array([[1.0, 0.0]], dtype=np.float32)


class FakeIndex:
    def search(self, query, k):
        return (
            np.array([[0.9, 0.8, 0.7]], dtype=np.float32),
            np.array([[0, 1, 2]], dtype=np.int64),
        )


class FakeBM25:
    def get_scores(self, tokens):
        return np.array([3.0, 2.0, 1.0])


class TestInstitutionRetrieval(unittest.TestCase):

    def setUp(self):
        self.documents = [
            {
                "chunk_id": "a1",
                "institution_id": "university_a",
                "document_type": "policy",
                "category": "graduate",
                "text": "Graduate requirements",
            },
            {
                "chunk_id": "b1",
                "institution_id": "university_b",
                "document_type": "policy",
                "category": "graduate",
                "text": "Graduate requirements",
            },
            {
                "chunk_id": "a2",
                "institution_id": "university_a",
                "document_type": "policy",
                "category": "graduate",
                "text": "Enrollment requirements",
            },
        ]

        patches = [
            patch.object(retrieval, "documents", self.documents),
            patch.object(retrieval, "model", FakeModel()),
            patch.object(retrieval, "index", FakeIndex()),
            patch.object(retrieval, "bm25", FakeBM25()),
            patch.object(
                retrieval,
                "load_institution_config",
                side_effect=lambda institution_id: {
                    "institution_id": institution_id
                },
            ),
        ]

        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_university_a_isolation(self):
        results = retrieval.retrieve(
            "Graduate requirements",
            institution_id="university_a",
        )

        self.assertEqual(len(results), 2)

        self.assertTrue(
            all(
                result["institution_id"] == "university_a"
                for result in results
            )
        )

    def test_university_b_isolation(self):
        results = retrieval.retrieve(
            "Graduate requirements",
            institution_id="university_b",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["chunk_id"], "b1")

    def test_unknown_institution_returns_no_documents(self):
        results = retrieval.retrieve(
            "Graduate requirements",
            institution_id="university_c",
        )

        self.assertEqual(results, [])

    def test_top_k_respected(self):
        results = retrieval.retrieve(
            "Graduate requirements",
            institution_id="university_a",
            top_k=1,
        )

        self.assertEqual(len(results), 1)

    def test_zero_top_k(self):
        results = retrieval.retrieve(
            "Graduate requirements",
            institution_id="university_a",
            top_k=0,
        )

        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
