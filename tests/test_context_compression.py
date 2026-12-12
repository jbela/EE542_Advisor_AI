import unittest
from copy import deepcopy

from backend.context_compression import (
    overlap_words,
    compress_policy_context,
)


class TestContextCompression(unittest.TestCase):

    def make_document(
        self,
        number,
        text,
        institution="example_university",
        document_id="policy",
        document_type="policy",
        academic_level=None,
    ):
        return {
            "id": f"{document_id}_{number}",
            "document_id": document_id,
            "institution_id": institution,
            "document_type": document_type,
            "academic_level": academic_level,
            "title": "Academic Policy",
            "url": "https://example.edu/policy",
            "text": text,
        }

    def setUp(self):
        self.first = self.make_document(
            0, "one two three four"
        )

        self.second = self.make_document(
            1, "three four five six"
        )

    def test_exact_overlap(self):
        self.assertEqual(
            overlap_words(
                self.first["text"],
                self.second["text"],
            ),
            2,
        )

    def test_no_overlap(self):
        self.assertEqual(
            overlap_words("one two", "three four"),
            0,
        )

    def test_merge_consecutive_chunks(self):
        results = compress_policy_context(
            [self.first, self.second]
        )

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["text"],
            "one two three four five six",
        )

    def test_provenance_preserved(self):
        results = compress_policy_context(
            [self.first, self.second]
        )

        self.assertEqual(
            results[0]["original_chunk_ids"],
            ["policy_0", "policy_1"],
        )

    def test_nonconsecutive_chunks(self):
        second = self.make_document(
            3, self.second["text"]
        )

        results = compress_policy_context(
            [self.first, second]
        )

        self.assertEqual(len(results), 2)

    def test_institution_isolation(self):
        second = {
            **self.second,
            "institution_id": "another_university",
        }

        results = compress_policy_context(
            [self.first, second]
        )

        self.assertEqual(len(results), 2)

    def test_document_isolation(self):
        second = {
            **self.second,
            "document_id": "another_policy",
        }

        results = compress_policy_context(
            [self.first, second]
        )

        self.assertEqual(len(results), 2)

    def test_academic_level_isolation(self):
        second = {
            **self.second,
            "academic_level": "graduate",
        }

        results = compress_policy_context(
            [self.first, second]
        )

        self.assertEqual(len(results), 2)

    def test_source_url_isolation(self):
        second = {
            **self.second,
            "url": "https://example.edu/other",
        }

        results = compress_policy_context(
            [self.first, second]
        )

        self.assertEqual(len(results), 2)

    def test_non_policy_preserved(self):
        first = {
            **self.first,
            "document_type": "syllabus",
        }

        second = {
            **self.second,
            "document_type": "syllabus",
        }

        results = compress_policy_context(
            [first, second]
        )

        self.assertEqual(results, [first, second])

    def test_missing_metadata_preserved(self):
        first = {"text": "Academic policy"}

        self.assertEqual(
            compress_policy_context([first]),
            [first],
        )

    def test_reverse_order(self):
        results = compress_policy_context(
            [self.second, self.first]
        )

        self.assertEqual(
            results[0]["text"],
            "one two three four five six",
        )

    def test_original_documents_unchanged(self):
        docs = [self.first, self.second]
        original = deepcopy(docs)

        compress_policy_context(docs)

        self.assertEqual(docs, original)

    def test_empty_input(self):
        self.assertEqual(
            compress_policy_context([]),
            [],
        )


if __name__ == "__main__":
    unittest.main()
