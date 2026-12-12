import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from rag.verified_grading_documents import (
    load_verified_grading_documents,
)


class TestVerifiedGradingDocuments(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        root = Path(temp.name)

        self.docs = root / "syllabi"
        self.facts = root / "reviewed"

        self.docs.mkdir()
        self.facts.mkdir()

        resolver = patch(
            "rag.verified_grading_documents.resolve_institution_id",
            side_effect=lambda value=None: value or "usc",
        )

        resolver.start()
        self.addCleanup(resolver.stop)

        self.create_record("usc", "usc_example", 50)
        self.create_record("other", "other_example", 30)

    def create_record(self, institution, document_id, weight):
        document = {
            "id": document_id,
            "institution_id": institution,
            "course_code": "EE 542",
            "term_code": "20263",
            "file_hash": f"{document_id}_hash",
            "pages": [{
                "page_number": 1,
                "text": f"Final Project: {weight}%",
            }],
        }

        reviewed = {
            "institution_id": institution,
            "document_id": document_id,
            "course_code": "EE 542",
            "term_code": "20263",
            "source_file_hash": document["file_hash"],
            "items": [{
                "name": "Final Project",
                "weight_percent": weight,
                "page_number": 1,
                "source_quote": f"Final Project: {weight}%",
                "verified": True,
            }],
        }

        (self.docs / f"{document_id}.json").write_text(
            json.dumps(document),
            encoding="utf-8",
        )

        (self.facts / f"{document_id}.json").write_text(
            json.dumps(reviewed),
            encoding="utf-8",
        )

    def lookup(self, institution="usc"):
        return load_verified_grading_documents(
            "EE 542",
            "20263",
            self.docs,
            self.facts,
            institution_id=institution,
        )

    def change_reviewed(self, key, value):
        path = self.facts / "usc_example.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data[key] = value
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_usc_record_selected(self):
        document, reviewed = self.lookup("usc")

        self.assertEqual(document["institution_id"], "usc")
        self.assertEqual(reviewed["items"][0]["weight_percent"], 50)

    def test_other_institution_selected(self):
        document, reviewed = self.lookup("other")

        self.assertEqual(document["institution_id"], "other")
        self.assertEqual(reviewed["items"][0]["weight_percent"], 30)

    def test_unknown_institution_returns_none(self):
        self.assertIsNone(self.lookup("unknown"))

    def test_default_institution(self):
        document, _ = self.lookup(None)
        self.assertEqual(document["institution_id"], "usc")

    def test_reviewed_institution_mismatch(self):
        self.change_reviewed("institution_id", "other")
        self.assertIsNone(self.lookup())

    def test_reviewed_course_mismatch(self):
        self.change_reviewed("course_code", "EE 510")
        self.assertIsNone(self.lookup())

    def test_reviewed_term_mismatch(self):
        self.change_reviewed("term_code", "20271")
        self.assertIsNone(self.lookup())

    def test_reviewed_document_id_mismatch(self):
        self.change_reviewed("document_id", "other_example")
        self.assertIsNone(self.lookup())

    def test_source_hash_mismatch(self):
        self.change_reviewed("source_file_hash", "old_hash")
        self.assertIsNone(self.lookup())

    def test_missing_reviewed_institution(self):
        path = self.facts / "usc_example.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.pop("institution_id")
        path.write_text(json.dumps(data), encoding="utf-8")

        self.assertIsNone(self.lookup())

    def test_missing_reviewed_record(self):
        (self.facts / "usc_example.json").unlink()
        self.assertIsNone(self.lookup())

    def test_ambiguous_same_institution(self):
        self.create_record("usc", "usc_second_section", 40)
        self.assertIsNone(self.lookup("usc"))

    def test_other_institution_does_not_create_ambiguity(self):
        self.create_record("other", "other_second_section", 40)

        self.assertIsNotNone(self.lookup("usc"))
        self.assertIsNone(self.lookup("other"))


if __name__ == "__main__":
    unittest.main()
