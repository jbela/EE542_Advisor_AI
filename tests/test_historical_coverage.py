import unittest
from unittest.mock import patch

from rag import advisor_retrieval


class TestHistoricalCoverage(unittest.TestCase):

    @patch.object(advisor_retrieval, "load_institution_document")
    def test_missing_historical_catalog(self, mock_status):
        mock_status.return_value = None

        results = advisor_retrieval.retrieve_for_advisor(
            "What courses were offered in Fall 2025?",
            term_code="20253"
        )

        mock_status.assert_called_once_with(
            advisor_retrieval.COURSES_DIR / "ee_20253.json",
            institution_id="usc",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["institution_id"], "usc")
        self.assertEqual(
            results[0]["retrieval_method"],
            "historical_catalog"
        )
        self.assertEqual(
            results[0]["status"],
            "term_not_collected"
        )
        self.assertIsNone(results[0]["course_count"])


if __name__ == "__main__":
    unittest.main()
