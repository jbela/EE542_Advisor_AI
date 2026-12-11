"""Course answers: several semesters, and courses outside the collected department."""
import unittest
from unittest.mock import patch

from backend import main
from backend.quality_improvements import catalog_availability_answer


def availability(term, status):
    return {"retrieval_method": "availability", "course_code": "EE 510", "term_code": term,
            "requested_term": term, "requested_term_checked": status != "term_not_collected",
            "availability_status": status,
            "url": f"https://classes.usc.edu/term/{term}/course/EE510"}


class TestAvailability(unittest.TestCase):
    def test_each_semester_gets_a_line(self):
        answer = catalog_availability_answer(
            [availability("20263", "listed"), availability("20271", "not_listed")])
        self.assertIn("appears in the collected USC course listings for Fall 2026. [1]", answer)
        self.assertIn("was not found in the collected USC course listings for Spring 2027. [2]",
                      answer)

    def test_single_semester_unchanged(self):
        answer = catalog_availability_answer([availability("20271", "listed")])
        self.assertTrue(answer.startswith("EE 510 appears in the collected USC course listings "
                                          "for Spring 2027. [1]"))


class TestOutsideDepartment(unittest.IsolatedAsyncioTestCase):
    async def test_other_department_is_explained(self):
        with patch.object(main, "get_context") as context:
            result = await main.ask(main.Question(question="Does CSCI 570 have prerequisites?"))
        context.assert_not_called()
        self.assertIn("only have EE courses", result["answer"])
        self.assertIn("CSCI 570", result["answer"])
        self.assertEqual(result["category"], "routine")

    async def test_mixed_departments_still_answer(self):
        with patch.object(main, "get_context", return_value=[]):
            result = await main.ask(main.Question(
                question="I took MATH 245. What are the prerequisites for EE 370?"))
        self.assertNotIn("only have EE courses", result["answer"])


if __name__ == "__main__":
    unittest.main()
