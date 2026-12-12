import unittest

from rag.catalogue_context import (
    extract_catalogue_year,
    requires_catalogue_verification,
)


class TestCatalogueContext(unittest.TestCase):

    def test_explicit_catalogue_year(self):
        self.assertEqual(
            extract_catalogue_year(
                "Requirements for the 2025-2026 catalogue"
            ),
            "2025-2026",
        )

    def test_short_year(self):
        self.assertEqual(
            extract_catalogue_year(
                "2025-26 catalogue requirements"
            ),
            "2025-2026",
        )

    def test_admission_year_not_inferred(self):
        self.assertIsNone(
            extract_catalogue_year(
                "I started in Fall 2025"
            )
        )

    def test_semester_not_catalogue(self):
        self.assertFalse(
            requires_catalogue_verification(
                "What courses are offered in Spring 2027?"
            )
        )

    def test_historical_degree_requirements(self):
        self.assertTrue(
            requires_catalogue_verification(
                "What are the MS Electrical Engineering degree "
                "requirements for the 2023-2024 catalogue?"
            )
        )

    def test_single_year_requires_verification(self):
        self.assertTrue(
            requires_catalogue_verification(
                "What are the degree requirements in the 2025 catalogue?"
            )
        )

    def test_multiple_catalogues(self):
        question = (
            "Compare degree requirements for the "
            "2024-2025 catalogue and the 2025-2026 catalogue"
        )

        self.assertIsNone(extract_catalogue_year(question))
        self.assertTrue(requires_catalogue_verification(question))

    def test_general_degree_question(self):
        self.assertFalse(
            requires_catalogue_verification(
                "How many units do I need for my master's degree?"
            )
        )

    def test_invalid_year_range(self):
        self.assertIsNone(
            extract_catalogue_year(
                "2025-2028 catalogue requirements"
            )
        )


if __name__ == "__main__":
    unittest.main()
