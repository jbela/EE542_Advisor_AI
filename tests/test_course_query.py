"""Questions resolve to the right courses and semesters."""
import unittest
from datetime import date
from unittest.mock import patch

from rag import course_query
from rag.course_query import current_term, resolve_courses, resolve_terms

CATALOG = {
    "titles": {
        "EE 562": "Random Processes in Engineering",
        "EE 559": "Machine Learning I: Supervised Methods",
        "EE 660": "Machine Learning II: Mathematical Foundations and Methods",
        "EE 443": "Power Systems",
        "EE 501": "Example A", "EE 503": "Probability for Electrical and Computer Engineers",
        "EE 590": "Directed Research", "EE 591": "Directed Research",
        "EE 594A": "Master's Thesis",
    },
    "prefixes": frozenset({"EE", "MATH", "CSCI"}),
}
DEC_7 = date(2026, 12, 7)


class CourseResolution(unittest.TestCase):
    def setUp(self):
        course_query.clear_cache()
        patcher = patch.object(course_query, "catalog", return_value=CATALOG)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(course_query.clear_cache)

    def test_code_formats(self):
        for q in ("Tell me about ee562", "Prereqs for EE-562", "EE 562?", "What is EE562's title?"):
            self.assertEqual(resolve_courses(q), ["EE 562"], q)

    def test_words_that_look_like_codes_are_ignored(self):
        for q in ("Which 500 level courses cover ML?", "Are there 500-level courses?",
                  "Which EE courses under 500 cover robotics?", "Is there a class with over 100 seats?"):
            self.assertEqual(resolve_courses(q), [], q)

    def test_bare_number_of_a_collected_course(self):
        self.assertEqual(resolve_courses("What about 562?"), ["EE 562"])
        self.assertEqual(resolve_courses("Is EE 501 or 503 easier?"), ["EE 501", "EE 503"])
        self.assertEqual(resolve_courses("What about 999?"), [])

    def test_other_departments(self):
        self.assertEqual(resolve_courses("Does CSCI 570 have prerequisites?"), ["CSCI 570"])
        self.assertEqual(resolve_courses("I took math 245"), ["MATH 245"])
        # Unknown prefix typed in capitals is taken as deliberate.
        self.assertEqual(resolve_courses("I finished ZZ 123"), ["ZZ 123"])

    def test_titles(self):
        self.assertEqual(resolve_courses("Prerequisites for Random Processes in Engineering?"),
                         ["EE 562"])
        self.assertEqual(resolve_courses("When does the Machine Learning I course meet?"),
                         ["EE 559"])
        self.assertEqual(resolve_courses("Machine Learning II vs Machine Learning I"),
                         ["EE 660", "EE 559"])

    def test_short_titles_need_a_definite_reference(self):
        self.assertEqual(resolve_courses("A good course to learn about power systems?"), [])
        self.assertEqual(resolve_courses("When does the Power Systems course meet?"), ["EE 443"])

    def test_generic_and_shared_titles_are_ignored(self):
        self.assertEqual(resolve_courses("How does directed research work?"), [])

    def test_order_of_mention(self):
        self.assertEqual(resolve_courses("Do I need EE 503 before EE 562?"), ["EE 503", "EE 562"])

    def test_suffix_letters(self):
        self.assertEqual(resolve_courses("Is EE 594A offered?"), ["EE 594A"])


class TermResolution(unittest.TestCase):
    def test_named_semesters(self):
        cases = {
            "Is EE 562 offered in Spring 2027?": ["20271"],
            "Is EE 562 offered in spring '27?": ["20271"],
            "What about Fall26?": ["20263"],
            "Sp27 and FA26": ["20271", "20263"],
            "2026 fall": ["20263"],
            "term 20263": ["20263"],
            "Summer of 2025": ["20252"],
            "in autumn 2024": ["20243"],
        }
        for q, expected in cases.items():
            self.assertEqual(resolve_terms(q, DEC_7), expected, q)

    def test_several_semesters(self):
        self.assertEqual(resolve_terms("Offered in Fall 2026 or Spring 2027?", DEC_7),
                         ["20263", "20271"])
        self.assertEqual(resolve_terms("Fall 2026 Spring 2027", DEC_7), ["20263", "20271"])

    def test_relative_semesters(self):
        cases = {
            "this semester": "20263", "current term": "20263",
            "next semester": "20271", "upcoming term": "20271",
            "last semester": "20261", "previous term": "20261",
            "this fall": "20263", "this spring": "20271",
            "next fall": "20273", "last fall": "20253", "last spring": "20261",
        }
        for q, expected in cases.items():
            self.assertEqual(resolve_terms(q, DEC_7), [expected], q)

    def test_relative_in_spring_and_summer(self):
        self.assertEqual(resolve_terms("next semester", date(2027, 3, 1)), ["20273"])
        self.assertEqual(resolve_terms("last semester", date(2027, 3, 1)), ["20263"])
        self.assertEqual(resolve_terms("this semester", date(2027, 6, 20)), ["20272"])
        self.assertEqual(resolve_terms("next semester", date(2027, 6, 20)), ["20273"])

    def test_current_term_boundaries(self):
        self.assertEqual(current_term(date(2027, 5, 15)), "20271")
        self.assertEqual(current_term(date(2027, 5, 16)), "20272")
        self.assertEqual(current_term(date(2027, 8, 16)), "20273")

    def test_year_alone_is_not_a_semester(self):
        self.assertEqual(resolve_terms("I took 3 classes in 2025", DEC_7), [])
        self.assertEqual(resolve_terms("Which courses are offered?", DEC_7), [])

    def test_pinned_today(self):
        with patch.dict("os.environ", {"TG_TODAY": "2027-03-01"}):
            self.assertEqual(resolve_terms("this semester"), ["20271"])


if __name__ == "__main__":
    unittest.main()
