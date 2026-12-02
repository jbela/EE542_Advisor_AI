"""Validate institution metadata across indexed academic documents."""

import unittest

from rag.build_index import (
    load_policy_documents,
    load_course_documents,
    load_syllabus_documents,
)


class TestAcademicIndexMetadata(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.groups = {
            "policy": load_policy_documents(),
            "course": load_course_documents(),
            "syllabus": load_syllabus_documents(),
        }

    def test_all_document_types_present(self):
        for kind, documents in self.groups.items():
            with self.subTest(document_type=kind):
                self.assertTrue(documents)

    def test_institution_identity_present(self):
        for kind, documents in self.groups.items():
            for document in documents:
                with self.subTest(
                    document_type=kind,
                    chunk_id=document.get("chunk_id"),
                ):
                    self.assertEqual(
                        document.get("institution_id"),
                        "usc",
                    )

    def test_document_types_correct(self):
        for kind, documents in self.groups.items():
            for document in documents:
                with self.subTest(
                    document_type=kind,
                    chunk_id=document.get("chunk_id"),
                ):
                    self.assertEqual(
                        document.get("document_type"),
                        kind,
                    )

    def test_unique_chunk_ids(self):
        documents = [
            document
            for group in self.groups.values()
            for document in group
        ]

        identifiers = [
            document["chunk_id"]
            for document in documents
        ]

        self.assertEqual(
            len(identifiers),
            len(set(identifiers)),
        )


if __name__ == "__main__":
    unittest.main()
