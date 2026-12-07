"""Course answers are built from the records, field by field."""
import unittest
from unittest.mock import patch

from backend import course_answers
from backend.course_answers import answer_course_question
from rag import course_query

TITLES = {"EE 562": "Random Processes in Engineering", "EE 503": "Probability",
          "EE 559": "Machine Learning I: Supervised Methods", "EE 541": "Deep Learning",
          "EE 660": "Machine Learning II", "EE 512": "Stochastic Processes",
          "EE 597": "Wireless Networks", "EE 141": "Applied Linear Algebra for Engineering"}


def record(code, i=None, **extra):
    base = {
        "id": f"20271_{code}", "title": f"{code} - {TITLES.get(code, 'Course')}", "text": "",
        "url": f"https://classes.usc.edu/term/20271/course/{code.replace(' ', '')}",
        "category": "course", "retrieval_method": "exact", "course_code": code,
        "course_title": TITLES.get(code, "Course"), "term_code": "20271",
        "requested_term": "20271", "historical": False, "units": [4],
        "description": f"About {code}. More detail.", "restrictions": None,
        "recommended_preparation": None, "prerequisites_structured": None,
        "corequisites_structured": None, "prerequisite_verification": None,
        "sections": [{"section_id": "30991", "type": "Lecture"}],
    }
    return {**base, **extra}


class CatalogPatch(unittest.TestCase):
    def setUp(self):
        course_query.clear_cache()
        patcher = patch.object(course_query, "catalog", return_value={
            "titles": TITLES, "prefixes": frozenset({"EE"})})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(course_query.clear_cache)


class TestFields(CatalogPatch):
    def test_title_units_description(self):
        docs = [record("EE 562")]
        self.assertIn("**Random Processes in Engineering**",
                      answer_course_question("What is the title of EE 562?", docs))
        self.assertIn("EE 562 is 4 units", answer_course_question("How many units is EE 562?", docs))
        self.assertIn("About EE 562. More detail.",
                      answer_course_question("What is EE 562 about?", docs))

    def test_variable_units(self):
        docs = [record("EE 562", units=[1, 2, 3, 4])]
        self.assertIn("1 to 4 units (variable)",
                      answer_course_question("How many units is EE 562?", docs))

    def test_restrictions(self):
        docs = [record("EE 562", restrictions=[
            {"groupDescription": "Junior", "restriction": "Inclusive"},
            {"groupDescription": "Senior", "restriction": "Inclusive"},
            {"groupDescription": "Freshman", "restriction": "Exclusive"}])]
        answer = answer_course_question("Does EE 562 have restrictions?", docs)
        self.assertIn("open only to Junior, Senior", answer)
        self.assertIn("not open to Freshman", answer)
        none = answer_course_question("Does EE 562 have restrictions?", [record("EE 562")])
        self.assertIn("No class-level registration restrictions", none)
        self.assertNotIn("has restrictions", none)

    def test_preparation(self):
        docs = [record("EE 559", recommended_preparation="Python at the level of EE 541.")]
        answer = answer_course_question("Is there recommended preparation for EE 559?", docs)
        self.assertIn("Python at the level of EE 541", answer)
        self.assertIn("not a formal prerequisite", answer)

    def test_title_resolves_course(self):
        answer = answer_course_question(
            "How many units is Applied Linear Algebra for Engineering?", [record("EE 141")])
        self.assertIn("EE 141 is 4 units", answer)

    def test_historical_record_is_labeled(self):
        docs = [record("EE 660", term_code="20263", historical=True)]
        answer = answer_course_question("How many units is EE 660?", docs)
        self.assertIn("not listed in the collected Spring 2027 records", answer)
        self.assertIn("Fall 2026", answer)


class TestOverviewAndRouting(CatalogPatch):
    def test_overview(self):
        answer = answer_course_question("What about 562?", [record("EE 562")])
        self.assertIn("**EE 562 — Random Processes in Engineering** (4 units) [1]", answer)
        self.assertIn("1 lecture section listed", answer)

    def test_other_paths_keep_their_fields(self):
        docs = [record("EE 562")]
        for q in ("When does EE 562 meet?", "What are the prerequisites for EE 562?",
                  "Who teaches EE 562?"):
            self.assertIsNone(answer_course_question(q, docs), q)

    def test_open_questions_go_to_the_llm(self):
        self.assertIsNone(answer_course_question("Is EE 562 hard?", [record("EE 562")]))

    def test_no_course_named(self):
        self.assertIsNone(answer_course_question("Which courses cover ML?", [record("EE 562")]))

    def test_prerequisites_for_several_courses(self):
        docs = [record("EE 562", prerequisites_structured={"operator": "SINGLE", "courses": ["EE 503"]}),
                record("EE 503")]
        answer = answer_course_question("What are the prerequisites for EE 562 and EE 503?", docs)
        self.assertIn("for EE 562", answer)
        self.assertIn("for EE 503", answer)


class TestOperations(CatalogPatch):
    def test_compare_courses(self):
        unverified = {"operator": "UNVERIFIED", "groups": [
            {"operator": "SINGLE", "courses": ["EE 503"]},
            {"operator": "UNVERIFIED", "courses": ["EE 441", "EE 510"], "required_courses": 1}]}
        docs = [record("EE 559", role="compared", corequisites_structured=unverified),
                record("EE 660", role="compared", term_code="20263", historical=True)]
        answer = answer_course_question("What is the difference between EE 559 and EE 660?", docs)
        self.assertIn("| Title | Machine Learning I: Supervised Methods | Machine Learning II |", answer)
        self.assertIn("EE 503; one of (EE 441 or EE 510) (how these combine isn't verified)", answer)
        self.assertIn("No (latest record: Fall 2026)", answer)
        self.assertNotIn('"operator"', answer)

    def test_sequence_from_prerequisite(self):
        docs = [record("EE 562", prerequisites_structured={"operator": "SINGLE", "courses": ["EE 503"]}),
                record("EE 503")]
        answer = answer_course_question("Should I take EE 562 or EE 503 first?", docs)
        self.assertIn("Take **EE 503 first**", answer)

    def test_sequence_from_preparation(self):
        docs = [record("EE 559", recommended_preparation="Python at the level of EE 541"),
                record("EE 541")]
        answer = answer_course_question("Should I take EE 559 or EE 541 first?", docs)
        self.assertIn("**EE 541 first**", answer)
        self.assertIn("not a formal prerequisite", answer)

    def test_sequence_without_a_relationship(self):
        answer = answer_course_question("Should I take EE 562 or EE 141 first?",
                                        [record("EE 562"), record("EE 141")])
        self.assertIn("don't set an order", answer)

    def test_dependents(self):
        docs = [record("EE 512", role="dependent", requirement_kind="prerequisite",
                       prerequisites_structured={"operator": "SINGLE", "courses": ["EE 503"]}),
                record("EE 597", role="dependent", requirement_kind="corequisite",
                       corequisites_structured={"operator": "SINGLE", "courses": ["EE 503"]})]
        answer = answer_course_question("What courses require EE 503?", docs)
        self.assertIn("EE 512", answer)
        self.assertIn("(corequisite: EE 503)", answer)

    def test_no_dependents(self):
        answer = answer_course_question("What courses require EE 141?",
                                        [record("EE 141", role="target")])
        self.assertIn("No course in the collected Spring 2027 EE records lists EE 141", answer)

    def test_frequency(self):
        doc = record("EE 562", retrieval_method="history",
                     available_terms=["20271", "20251", "20223", "20211"])
        with patch.object(course_answers, "collected_terms",
                          return_value=["20211", "20213", "20223", "20251", "20263", "20271"]):
            answer = answer_course_question("How often is EE 562 offered?", [doc])
        self.assertIn("appears in 4 of the 6 collected semesters", answer)
        self.assertIn("- Spring: 3 of 3 (Spring 2021, Spring 2025, Spring 2027)", answer)
        self.assertIn("- Fall: 1 of 3 (Fall 2022)", answer)


if __name__ == "__main__":
    unittest.main()
