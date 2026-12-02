"""Test institution isolation in BGE course discovery."""

import unittest
from unittest.mock import patch

import numpy as np

from rag import discovery_retrieve as discovery


class FakeModel:
    def encode(self, texts, **kwargs):
        return np.array([[1.0, 0.0]], dtype=np.float32)


class FakeIndex:
    ntotal = 3

    def search(self, query, k):
        return (
            np.array([[0.9, 0.8, 0.7]], dtype=np.float32),
            np.array([[0, 1, 2]], dtype=np.int64),
        )


class TestDiscoveryInstitution(unittest.TestCase):

    def setUp(self):
        self.documents = [
            {
                "chunk_id": "a1",
                "document_id": "a1",
                "institution_id": "university_a",
                "document_type": "course",
                "category": "course",
                "source_type": "catalog",
                "course_code": "CS 101",
                "term_code": "20263",
                "title": "Introduction to Computing",
                "text": "Computing fundamentals",
                "url": "https://a.example.edu/cs101",
            },
            {
                "chunk_id": "b1",
                "document_id": "b1",
                "institution_id": "university_b",
                "document_type": "course",
                "category": "course",
                "source_type": "catalog",
                "course_code": "CS 201",
                "term_code": "20263",
                "title": "Machine Learning",
                "text": "Machine learning fundamentals",
                "url": "https://b.example.edu/cs201",
            },
            {
                "chunk_id": "a2",
                "document_id": "a2",
                "institution_id": "university_a",
                "document_type": "course",
                "category": "course",
                "source_type": "catalog",
                "course_code": "CS 301",
                "term_code": "20271",
                "title": "Advanced Computing",
                "text": "Advanced computing concepts",
                "url": "https://a.example.edu/cs301",
            },
        ]

        patches = [
            patch.object(
                discovery,
                "load_manifest",
                return_value={
                    "version": "test",
                    "knowledge_fingerprint": "test_hash",
                },
            ),
            patch.object(
                discovery,
                "calculate_discovery_fingerprint",
                return_value="test_hash",
            ),
            patch.object(
                discovery,
                "load_index",
                return_value=(FakeIndex(), self.documents),
            ),
            patch.object(
                discovery,
                "load_model",
                return_value=FakeModel(),
            ),
            patch.object(
                discovery,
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
        results = discovery.retrieve_discovery(
            "Computing",
            institution_id="university_a",
        )

        self.assertEqual(len(results), 2)
        self.assertTrue(
            all(
                item["institution_id"] == "university_a"
                for item in results
            )
        )

    def test_university_b_isolation(self):
        results = discovery.retrieve_discovery(
            "Machine learning",
            institution_id="university_b",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["course_code"],
            "CS 201",
        )

    def test_semester_filter(self):
        results = discovery.retrieve_discovery(
            "Computing",
            institution_id="university_a",
            term_code="20263",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["course_code"],
            "CS 101",
        )

    def test_no_matching_institution(self):
        results = discovery.retrieve_discovery(
            "Computing",
            institution_id="university_c",
        )

        self.assertEqual(results, [])

    def test_top_k(self):
        results = discovery.retrieve_discovery(
            "Computing",
            institution_id="university_a",
            top_k=1,
        )

        self.assertEqual(len(results), 1)


if __name__ == "__main__":
    unittest.main()
