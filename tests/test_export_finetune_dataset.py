"""The fine-tuning export keeps only rule answers, in the backend's prompt format."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import main
from rag import export_finetune_dataset as export

DOC = {
    "institution_id": "usc",
    "id": "20271_EE 535", "title": "EE 535 - Example", "text": "Course: EE 535",
    "url": "https://classes.usc.edu/term/20271/course/EE535", "category": "course",
    "retrieval_method": "exact", "course_code": "EE 535", "term_code": "20271",
    "requested_term": "20271", "historical": False,
    "corequisites_structured": {"operator": "SINGLE", "courses": ["EE 503"]},
    "prerequisites_structured": None,
}
POLICY = {**DOC, "retrieval_method": "hybrid", "category": "shared", "course_code": None,
          "title": "USC Registration", "text": "Registration text."}


class TestExport(unittest.IsolatedAsyncioTestCase):
    async def test_rule_answer_becomes_example(self):
        with patch.object(main, "get_context", return_value=[DOC]):
            example = await export.example_for("What are the corequisites for EE 535?", main)
        messages, answer, _, docs = example
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertTrue(messages[1]["content"].startswith("Sources:\n[1] EE 535 - Example"))
        self.assertIn("EE 503", answer)
        self.assertEqual(docs, [DOC])

    async def test_llm_questions_are_skipped_without_calling_ollama(self):
        with patch.object(main, "get_context", return_value=[POLICY]), \
             patch.object(main.httpx, "AsyncClient") as client:
            self.assertIsNone(await export.example_for("How do I register?", main))
        client.assert_not_called()
        # The real functions are restored afterwards.
        self.assertIsNot(main._ollama_message, None)
        self.assertEqual(main._ollama_message.__name__, "_ollama_message")

    async def test_export_writes_jsonl_and_excludes_eval_questions(self):
        questions = [("What are the corequisites for EE 535?", "template"),
                     ("What are the corequisites for EE 535?", "template"),
                     ("What are the prerequisites for EE 562?", "template")]
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(export, "template_questions", return_value=questions), \
             patch.object(export, "development_questions", return_value=[]), \
             patch.object(export, "excluded_questions",
                          return_value={export.normalize("What are the prerequisites for EE 562?")}), \
             patch.object(main, "get_context", return_value=[DOC]):
            stats = await export.export("20271", out_dir=tmp)
            lines = []
            for name in ("train", "val"):
                lines += Path(tmp, f"sft_{name}.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(stats["questions_considered"], 1)
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["messages"][-1]["role"], "assistant")
        self.assertEqual(record["meta"]["origin"], "template")

    def test_eval_sets_are_excluded(self):
        excluded = export.excluded_questions()
        self.assertIn(export.normalize("When does EE 562 meet in Spring 2027?"), excluded)


if __name__ == "__main__":
    unittest.main()
