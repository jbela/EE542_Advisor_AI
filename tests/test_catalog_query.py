"""Catalog questions are filters over a semester's records."""
import unittest
from unittest.mock import patch

from backend import catalog_answers
from backend.catalog_answers import answer_catalog_query
from rag.advisor_retrieval import choose_retrieval_method
from rag.catalog_query import course_matches, parse_catalog_filters


def section(sid, days, start="10:00", end="11:50", kind="Lecture", instructor=None):
    return {"section_id": sid, "type": kind,
            "instructors": [{"firstName": instructor[0], "lastName": instructor[1]}] if instructor else [],
            "schedule": [{"days": days, "startTime": start, "endTime": end}]}


COURSES = [
    {"course_code": "EE 503", "title": "Probability", "prerequisites_display": None,
     "sections": [section("1", ["Tue", "Thu"], "18:00", "19:50", instructor=("Ann", "Lee"))]},
    {"course_code": "EE 562", "title": "Random Processes",
     "prerequisites_display": {"operator": "SINGLE", "courses": ["EE 503"]},
     "sections": [section("2", ["Mon", "Wed"], instructor=("Urbashi", "Mitra"))]},
    {"course_code": "EE 450", "title": "Networks", "prerequisites_display": None,
     "sections": [section("3", ["Mon", "Wed"]), section("4", ["Fri"], "14:00", "14:50", "Discussion")]},
]


def matches(question):
    filters = parse_catalog_filters(question)
    return [c["course_code"] for c in COURSES if course_matches(c, filters)[0]]


class TestFilters(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_catalog_filters("Which 500-level courses have no prerequisites?"),
                         {"level": (500, 599), "no_prerequisites": True, "topic": None})
        self.assertEqual(parse_catalog_filters("Which courses does Professor Mitra teach?")["instructor"],
                         "Mitra")
        self.assertEqual(parse_catalog_filters("Which graduate courses cover signal processing?"),
                         {"level": (500, 799), "topic": "signal processing"})
        self.assertTrue(parse_catalog_filters("How many 600-level courses are offered?")["count"])
        self.assertIsNone(parse_catalog_filters("Which courses cover machine learning?"))

    def test_clock_times_are_filters_not_topics(self):
        self.assertEqual(parse_catalog_filters("Which courses meet after 5pm?"),
                         {"start_after": "17:00", "topic": None})
        self.assertEqual(parse_catalog_filters("Which classes end before noon?"),
                         {"end_before": "12:00", "topic": None})
        self.assertEqual(parse_catalog_filters("Which courses start after 9:30 a.m.?")["start_after"],
                         "09:30")
        self.assertEqual(choose_retrieval_method("Which courses meet after 5pm?"), "catalog")

    def test_matching(self):
        self.assertEqual(matches("Which 500-level courses have no prerequisites?"), ["EE 503"])
        self.assertEqual(matches("Which courses meet on Fridays?"), ["EE 450"])
        self.assertEqual(matches("Which courses have no Friday lectures?"), ["EE 503", "EE 562", "EE 450"])
        self.assertEqual(matches("What evening classes are there?"), ["EE 503"])
        self.assertEqual(matches("Which courses are taught by Urbashi Mitra?"), ["EE 562"])
        self.assertEqual(matches("Which undergraduate courses meet on Mondays?"), ["EE 450"])

    def test_routing(self):
        self.assertEqual(choose_retrieval_method("Which EE courses meet on Fridays?"), "catalog")
        self.assertEqual(choose_retrieval_method("Which graduate courses cover signal processing?"),
                         "course")
        self.assertNotEqual(choose_retrieval_method("Can graduate students take undergraduate courses?"),
                            "catalog")


def doc(course, sections=()):
    return {"role": "catalog_match", "course_code": course["course_code"],
            "course_title": course["title"], "sections": course["sections"],
            "matched_sections": list(sections), "url": "https://classes.usc.edu/"}


class TestAnswers(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(catalog_answers, "list_courses", return_value=COURSES)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lists_matches_with_sections(self):
        answer = answer_catalog_query("Which courses meet on Fridays?", [doc(COURSES[2], ["4"])], "20271")
        self.assertIn("1 EE course in Spring 2027 with a section meeting on Friday:", answer)
        self.assertIn("**EE 450** Networks — Discussion 4: Fri 14:00-14:50 [1]", answer)

    def test_unknown_instructor(self):
        answer = answer_catalog_query("Which courses does Professor Ortega teach?", [], "20271")
        self.assertIn("lists an instructor named Ortega", answer)
        self.assertIn("2 of 4 Spring 2027 EE sections don't list an instructor", answer)

    def test_no_prerequisites_caveat(self):
        answer = answer_catalog_query("Which 500-level courses have no prerequisites?",
                                      [doc(COURSES[0])], "20271")
        self.assertIn("1 500-level EE course in Spring 2027 with no prerequisites listed", answer)
        self.assertIn("doesn't rule out", answer)

    def test_count(self):
        answer = answer_catalog_query("How many 500-level courses are offered?",
                                      [doc(COURSES[0]), doc(COURSES[1])], "20271")
        self.assertIn("2 500-level EE courses in Spring 2027 are listed", answer)


if __name__ == "__main__":
    unittest.main()
