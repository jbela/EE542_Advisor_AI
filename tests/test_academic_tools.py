"""Rule-check tools validate input and can be called by the LLM."""
import json
import unittest
from unittest.mock import patch

from backend import academic_tools, main
from backend.academic_tools import TOOL_SPECS, TOOLS, run_tool

COURSE = {
    "institution_id": "usc",
    "course_code": "EE 535", "term_code": "20271",
    "prerequisites_display": {"operator": "SINGLE", "courses": ["EE 441"]},
    "prerequisite_verification": {"status": "verified", "institution_id": "usc"},
    "corequisites_display": {"operator": "SINGLE", "courses": ["EE 503"]},
    "source_url": "https://classes.usc.edu/term/20271/course/EE535",
}


class TestTools(unittest.TestCase):
    def test_specs_match_registry(self):
        self.assertEqual({s["function"]["name"] for s in TOOL_SPECS}, set(TOOLS))
        for spec in TOOL_SPECS:
            self.assertEqual(spec["type"], "function")
            self.assertEqual(spec["function"]["parameters"]["type"], "object")

    def test_prerequisite_tool(self):
        with patch.object(academic_tools, "lookup_course", return_value=COURSE):
            call = run_tool("check_prerequisites",
                            {"course_code": "ee535", "completed_courses": ["EE 441"]})
        self.assertTrue(call["ok"])
        self.assertEqual(call["result"]["status"], "satisfied")
        self.assertTrue(call["result"]["rule_verified"])

    def test_corequisite_tool_accepts_json_string_arguments(self):
        args = json.dumps({"course_code": "EE 535", "concurrent_courses": ["EE 503"]})
        with patch.object(academic_tools, "lookup_course", return_value=COURSE):
            call = run_tool("check_corequisites", args)
        self.assertEqual(call["result"]["status"], "satisfied")

    def test_missing_corequisite_field_is_not_specified(self):
        with patch.object(academic_tools, "lookup_course",
                          return_value={**COURSE, "corequisites_display": None}):
            call = run_tool("check_corequisites", {"course_code": "EE 535"})
        self.assertEqual(call["result"]["status"], "not_specified")

    def test_course_offered_tool(self):
        with patch.object(academic_tools, "get_term_collection_status",
                          return_value={"status": "collected"}), \
             patch.object(academic_tools, "lookup_course", return_value=None), \
             patch.object(academic_tools, "find_course_offerings", return_value=[]):
            call = run_tool("check_course_offered", {"course_code": "EE 535", "term_code": "20271"})
        self.assertEqual(call["result"]["status"], "not_listed")

    def test_classify_tool(self):
        call = run_tool("classify_question", {"question": "How do I apply for CPT?"})
        self.assertEqual(call["result"]["category"], "specialist_referral")

    def test_bad_calls_return_errors(self):
        self.assertFalse(run_tool("delete_everything", {})["ok"])
        self.assertFalse(run_tool("check_prerequisites", "not json")["ok"])
        self.assertFalse(run_tool("check_prerequisites", {"course_code": "drop table"})["ok"])
        self.assertFalse(run_tool("check_prerequisites",
                                  {"course_code": "EE 535", "term_code": "2027"})["ok"])
        with patch.object(academic_tools, "lookup_course", return_value=None):
            self.assertFalse(run_tool("check_prerequisites", {"course_code": "EE 535"})["ok"])


class ToolCallingClient:
    """Fake Ollama: first asks for a tool, then answers citing its result."""
    requests = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json):
        ToolCallingClient.requests.append(json)
        if "tools" in json:
            message = {"role": "assistant", "content": "", "tool_calls": [{
                "function": {"name": "check_corequisites",
                             "arguments": {"course_code": "EE 535",
                                           "concurrent_courses": ["EE 503"]}}}]}
        else:
            message = {"role": "assistant",
                       "content": "Taking EE 503 in the same term meets the corequisite. [2]"}
        return FakeResponse(message)


class FakeResponse:
    def __init__(self, message):
        self.message = message

    def raise_for_status(self):
        return None

    def json(self):
        return {"message": self.message}


POLICY_DOC = [{
    "institution_id": "usc",
    "id": "policy", "title": "USC Registration", "text": "Registration information.",
    "url": "https://arr.usc.edu/registration-services/", "category": "shared",
    "retrieval_method": "hybrid", "term_code": None, "historical": False,
}]


class TestLLMToolCalls(unittest.IsolatedAsyncioTestCase):
    async def test_tool_result_becomes_cited_source(self):
        ToolCallingClient.requests = []
        with patch.object(main, "LLM_TOOLS", True), \
             patch.object(main, "get_context", return_value=POLICY_DOC), \
             patch.object(main.httpx, "AsyncClient", ToolCallingClient), \
             patch.object(academic_tools, "lookup_course", return_value=COURSE):
            result = await main.ask(main.Question(
                question="Does registering for two classes together work for corequisites?"))
        self.assertIn("tools", ToolCallingClient.requests[0])
        self.assertEqual(result["tool_calls"][0]["tool"], "check_corequisites")
        self.assertEqual(result["tool_calls"][0]["result"]["status"], "satisfied")
        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual(result["sources"][0]["retrieval_method"], "tool")
        self.assertEqual(result["sources"][0]["institution_id"], "usc")
        self.assertEqual(result["sources"][0]["course_code"], "EE 535")
        self.assertEqual(
            result["sources"][0]["url"],
            "https://classes.usc.edu/term/20271/course/EE535",
        )
        self.assertIn("[1]", result["answer"])
        self.assertNotIn("[2]", result["answer"])
        self.assertEqual(result["invalid_citations"], [])
        self.assertFalse(result["missing_citations"])
        self.assertEqual(result["cited_source_count"], 1)
        self.assertEqual(result["answer_source"], "llm")
        tool_message = ToolCallingClient.requests[1]["messages"][-1]
        self.assertEqual(tool_message["role"], "tool")
        self.assertIn('"cite_as": "[2]"', tool_message["content"])

    async def test_tools_off_by_default(self):
        ToolCallingClient.requests = []
        with patch.object(main, "get_context", return_value=POLICY_DOC), \
             patch.object(main.httpx, "AsyncClient", ToolCallingClient):
            result = await main.ask(main.Question(question="How do I register?"))
        self.assertNotIn("tools", ToolCallingClient.requests[0])
        self.assertEqual(result["tool_calls"], [])


if __name__ == "__main__":
    unittest.main()
