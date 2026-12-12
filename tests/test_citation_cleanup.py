import unittest
from copy import deepcopy

from backend.citation_cleanup import finalize_citations


class TestCitationCleanup(unittest.TestCase):

    def setUp(self):
        self.docs = [
            {
                "id": f"source_{i}",
                "title": f"Source {i}",
                "url": f"https://example.edu/{i}",
                "institution_id": "example_university",
            }
            for i in range(1, 6)
        ]

    def test_remove_unused_sources(self):
        answer, sources = finalize_citations(
            "First [1]. Third [3].",
            self.docs,
        )

        self.assertEqual(answer, "First [1]. Third [2].")
        self.assertEqual(sources, [self.docs[0], self.docs[2]])

    def test_first_appearance_order(self):
        answer, sources = finalize_citations(
            "Third [3]. First [1]. Second [2].",
            self.docs,
        )

        self.assertEqual(
            answer,
            "Third [1]. First [2]. Second [3].",
        )

        self.assertEqual(
            sources,
            [self.docs[2], self.docs[0], self.docs[1]],
        )

    def test_repeated_citation(self):
        answer, sources = finalize_citations(
            "First claim [3]. Second claim [3].",
            self.docs,
        )

        self.assertEqual(
            answer,
            "First claim [1]. Second claim [1].",
        )

        self.assertEqual(sources, [self.docs[2]])

    def test_invalid_citation(self):
        original = "Valid [1]. Invalid [99]."

        answer, sources = finalize_citations(
            original,
            self.docs,
        )

        self.assertEqual(answer, original)
        self.assertEqual(sources, self.docs)

    def test_previous_invalid_citation(self):
        original = "Claim [3]."

        answer, sources = finalize_citations(
            original,
            self.docs,
            invalid_citations=[99],
        )

        self.assertEqual(answer, original)
        self.assertEqual(sources, self.docs)

    def test_zero_citation(self):
        original = "Claim [0]."

        self.assertEqual(
            finalize_citations(original, self.docs),
            (original, self.docs),
        )

    def test_no_citations(self):
        original = "No inline citations."

        self.assertEqual(
            finalize_citations(original, self.docs),
            (original, self.docs),
        )

    def test_grouped_citations(self):
        answer, sources = finalize_citations(
            "Claims [3, 1].",
            self.docs,
        )

        self.assertEqual(answer, "Claims [1][2].")
        self.assertEqual(sources, [self.docs[2], self.docs[0]])

    def test_invalid_group(self):
        original = "Claims [5-2]."

        self.assertEqual(
            finalize_citations(original, self.docs),
            (original, self.docs),
        )

    def test_syllabus_without_url(self):
        doc = {
            "id": "syllabus_1",
            "document_id": "syllabus",
            "source_type": "syllabus",
            "page_number": 2,
            "url": None,
        }

        answer, sources = finalize_citations(
            "Final project is 50% [1].",
            [doc],
        )

        self.assertEqual(
            answer,
            "Final project is 50% [1].",
        )

        self.assertEqual(sources, [doc])

    def test_uncitable_document(self):
        docs = [{"title": "Unknown source", "url": None}]
        original = "Claim [1]."

        self.assertEqual(
            finalize_citations(original, docs),
            (original, docs),
        )

    def test_provenance_preserved(self):
        self.docs[2]["original_chunk_ids"] = [
            "policy_1",
            "policy_2",
        ]

        _, sources = finalize_citations(
            "Claim [3].",
            self.docs,
        )

        self.assertEqual(sources[0], self.docs[2])

    def test_original_documents_unchanged(self):
        original = deepcopy(self.docs)

        finalize_citations("Claim [3].", self.docs)

        self.assertEqual(self.docs, original)

    def test_empty_input(self):
        self.assertEqual(
            finalize_citations("", []),
            ("", []),
        )


if __name__ == "__main__":
    unittest.main()
