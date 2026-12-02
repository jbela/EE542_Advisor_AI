"""Tests for institution configuration loading."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config import institution_config


class TestInstitutionConfig(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)

        self.config = {
            "institution_id": "example_university",
            "name": "Example University",
            "academic_levels": [
                "undergraduate",
                "graduate",
            ],
            "departments": [],
        }

        self.path = self.directory / "example_university.json"

        self.path.write_text(
            json.dumps(self.config),
            encoding="utf-8",
        )

        patcher = patch.object(
            institution_config,
            "INSTITUTIONS_DIR",
            self.directory,
        )

        patcher.start()
        self.addCleanup(patcher.stop)

    def test_valid_configuration(self):
        result = institution_config.load_institution_config(
            "example_university"
        )

        self.assertEqual(
            result["institution_id"],
            "example_university",
        )

    def test_missing_configuration(self):
        with self.assertRaises(FileNotFoundError):
            institution_config.load_institution_config(
                "unknown_university"
            )

    def test_invalid_identifier(self):
        with self.assertRaises(ValueError):
            institution_config.load_institution_config(
                "../example_university"
            )

    def test_mismatched_identifier(self):
        self.config["institution_id"] = "different"

        self.path.write_text(
            json.dumps(self.config),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            institution_config.load_institution_config(
                "example_university"
            )

    def test_missing_name(self):
        self.config.pop("name")

        self.path.write_text(
            json.dumps(self.config),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            institution_config.load_institution_config(
                "example_university"
            )


if __name__ == "__main__":
    unittest.main()
