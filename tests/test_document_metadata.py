"""Tests for institution-independent academic document metadata."""

import unittest

from rag.document_metadata import (
    normalize_academic_level,
    normalize_document_metadata,
)


class TestDocumentMetadata(unittest.TestCase):

    def test_undergraduate_level(self):
        self.assertEqual(
            normalize_academic_level("undergrad"),
            "undergraduate",
        )

    def test_graduate_level(self):
        self.assertEqual(
            normalize_academic_level("masters"),
            "graduate",
        )

    def test_unknown_level_not_inferred(self):
        self.assertIsNone(
            normalize_academic_level("international")
        )

    def test_policy_metadata(self):
        document = {
            "id": "policy_001",
            "title": "Graduate Enrollment",
            "category": "graduate",
            "content_hash": "hash123",
            "url": "https://example.edu/policy",
        }

        result = normalize_document_metadata(
            document,
            institution_id="example_university",
        )

        self.assertEqual(
            result["institution_id"],
            "example_university",
        )
        self.assertEqual(result["document_type"], "policy")
        self.assertEqual(result["academic_level"], "graduate")
        self.assertEqual(result["content_hash"], "hash123")

    def test_syllabus_metadata(self):
        document = {
            "id": "syllabus_001",
            "title": "Example Syllabus",
            "source_type": "syllabus",
            "course_code": "CS 101",
            "term_code": "20263",
            "file_hash": "pdfhash",
            "pages": [],
        }

        result = normalize_document_metadata(
            document,
            institution_id="example_university",
        )

        self.assertEqual(result["document_type"], "syllabus")
        self.assertEqual(result["course_code"], "CS 101")
        self.assertEqual(result["content_hash"], "pdfhash")

    def test_shared_policy_level_unknown(self):
        document = {
            "id": "policy_shared",
            "title": "Registration Policy",
            "category": "shared",
            "content_hash": "hash123",
        }

        result = normalize_document_metadata(
            document,
            institution_id="usc",
        )

        self.assertIsNone(result["academic_level"])

    def test_invalid_institution_rejected(self):
        with self.assertRaises(ValueError):
            normalize_document_metadata(
                {"id": "test"},
                institution_id="",
            )

    def test_source_not_modified(self):
        document = {
            "id": "test",
            "category": "graduate",
            "content_hash": "hash123",
        }

        original = dict(document)

        normalize_document_metadata(
            document,
            institution_id="usc",
        )

        self.assertEqual(document, original)


if __name__ == "__main__":
    unittest.main()
