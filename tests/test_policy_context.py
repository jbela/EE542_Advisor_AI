import unittest
from copy import deepcopy

from rag.policy_context import expand_policy_context


class TestPolicyContext(unittest.TestCase):

    def make_document(
        self,
        number,
        institution="example_university",
        document_id="policy",
        academic_level=None,
        document_type="policy",
    ):
        return {
            "chunk_id": f"{document_id}_{number}",
            "document_id": document_id,
            "institution_id": institution,
            "document_type": document_type,
            "academic_level": academic_level,
            "category": "shared",
            "title": "Academic Accommodation Policy",
            "text": (
                f"Section {number}: Academic accommodations "
                "application documentation review."
            ),
        }

    def setUp(self):
        self.documents = [
            self.make_document(i)
            for i in range(5)
        ]

        self.question = (
            "How can I request academic accommodations?"
        )

    def test_neighbor_recovery(self):
        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            self.documents,
        )

        ids = {doc["chunk_id"] for doc in results}

        self.assertEqual(
            ids,
            {"policy_1", "policy_2", "policy_3"},
        )

    def test_original_preserved_first(self):
        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            self.documents,
        )

        self.assertEqual(
            results[0]["chunk_id"],
            "policy_2",
        )

    def test_no_duplicates(self):
        results = expand_policy_context(
            self.question,
            self.documents[1:4],
            self.documents,
        )

        ids = [doc["chunk_id"] for doc in results]

        self.assertEqual(len(ids), len(set(ids)))

    def test_institution_isolation(self):
        foreign = self.make_document(
            3,
            institution="another_university",
        )

        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            [self.documents[2], foreign],
        )

        self.assertEqual(len(results), 1)

    def test_document_isolation(self):
        foreign = self.make_document(
            3,
            document_id="another_policy",
        )

        foreign["chunk_id"] = "policy_3"

        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            [self.documents[2], foreign],
        )

        self.assertEqual(len(results), 1)

    def test_academic_level_isolation(self):
        neighbor = self.make_document(
            3,
            academic_level="undergraduate",
        )

        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            [self.documents[2], neighbor],
        )

        self.assertEqual(len(results), 1)

    def test_non_policy_neighbor_rejected(self):
        neighbor = self.make_document(
            3,
            document_type="course",
        )

        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            [self.documents[2], neighbor],
        )

        self.assertEqual(len(results), 1)

    def test_chunk_budget(self):
        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            self.documents,
            max_chunks=2,
        )

        self.assertEqual(len(results), 2)

    def test_word_budget(self):
        budget = len(
            self.documents[2]["text"].split()
        )

        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            self.documents,
            max_words=budget,
        )

        self.assertEqual(len(results), 1)

    def test_expansion_metadata(self):
        results = expand_policy_context(
            self.question,
            [self.documents[2]],
            self.documents,
        )

        neighbors = [
            doc for doc in results
            if doc.get("context_expansion")
        ]

        self.assertTrue(neighbors)

        for doc in neighbors:
            self.assertEqual(
                doc["parent_chunk_id"],
                "policy_2",
            )

    def test_source_not_modified(self):
        original = deepcopy(self.documents)

        expand_policy_context(
            self.question,
            [self.documents[2]],
            self.documents,
        )

        self.assertEqual(self.documents, original)

    def test_empty_results(self):
        self.assertEqual(
            expand_policy_context(
                self.question,
                [],
                self.documents,
            ),
            [],
        )

    def test_zero_budget(self):
        self.assertEqual(
            expand_policy_context(
                self.question,
                [self.documents[2]],
                self.documents,
                max_chunks=0,
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
