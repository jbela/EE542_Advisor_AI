"""Test trusted institution identity during policy indexing."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rag import build_index


class TestPolicySourceValidation(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        root = Path(temp.name)
        self.raw_dir = root / "raw"
        self.raw_dir.mkdir()

        self.sources_file = root / "sources.json"

        self.source = {
            "id": "example_policy",
            "institution_id": "test_university",
            "title": "Graduate Enrollment Policy",
            "url": "https://example.edu/enrollment",
            "category": "graduate",
        }

        self.document = {
            **self.source,
            "text": "Graduate enrollment requirements and procedures.",
            "content_hash": "test_hash",
        }

        self.save()

        config = {
            "institution_id": "test_university",
            "sources_file": str(self.sources_file),
        }

        patches = [
            patch.object(build_index, "RAW_DIR", self.raw_dir),
            patch.object(
                build_index,
                "load_institution_config",
                return_value=config,
            ),
            patch.dict(
                "os.environ",
                {"ADVISOR_INSTITUTION_ID": "test_university"},
            ),
        ]

        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def save(self):
        self.sources_file.write_text(
            json.dumps([self.source]),
            encoding="utf-8",
        )

        (self.raw_dir / "example_policy.json").write_text(
            json.dumps(self.document),
            encoding="utf-8",
        )

    def test_valid_source(self):
        results = build_index.load_policy_documents()

        self.assertTrue(results)
        self.assertTrue(
            all(
                doc["institution_id"] == "test_university"
                for doc in results
            )
        )

    def test_wrong_institution_rejected(self):
        self.document["institution_id"] = "other_university"
        self.save()

        with self.assertRaises(ValueError):
            build_index.load_policy_documents()

    def test_wrong_url_rejected(self):
        self.document["url"] = "https://other.edu/policy"
        self.save()

        with self.assertRaises(ValueError):
            build_index.load_policy_documents()

    def test_wrong_category_rejected(self):
        self.document["category"] = "undergraduate"
        self.save()

        with self.assertRaises(ValueError):
            build_index.load_policy_documents()

    def test_unconfigured_source_rejected(self):
        self.sources_file.write_text(
            json.dumps([]),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            build_index.load_policy_documents()

    def test_duplicate_source_rejected(self):
        self.sources_file.write_text(
            json.dumps([self.source, self.source]),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            build_index.load_policy_documents()


if __name__ == "__main__":
    unittest.main()
