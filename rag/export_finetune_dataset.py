"""Export a supervised fine-tuning dataset for the local LLM.

Every example uses the exact prompt the backend sends Ollama (system rules
for the retrieved evidence, numbered sources, the question), and the target
answer comes from a fixed-rule path: record lookups, prerequisite and
corequisite checks, schedules, course discovery, OIS quotes. Those answers
are built from records and cite them as [n], so the model learns the house
citation format and the conservative wording without learning a guess.

Questions are generated from templates over the collected course catalog
plus the development discovery questions. The evaluation sets
(full_scope_questions.json, semantic_course_holdout.json) are excluded so
evaluation stays fair. No LLM is called.

    py -m rag.export_finetune_dataset
    py -m rag.export_finetune_dataset --term 20271 --limit 50

Writes data/finetune/sft_train.jsonl, sft_val.jsonl and stats.json.
"""

import argparse
import asyncio
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "finetune"
COURSES_DIR = ROOT / "data" / "courses"
TESTS = ROOT / "tests"
EXCLUDED_SETS = ("full_scope_questions.json", "semantic_course_holdout.json")

TEMPLATES = (
    "What are the prerequisites for {code}?",
    "What are the corequisites for {code}?",
    "When does {code} meet in {term}?",
    "Is {code} offered in {term}?",
)


class NeedsLLM(Exception):
    """Raised instead of calling Ollama; the question has no rule answer."""


def excluded_questions():
    excluded = set()
    for name in EXCLUDED_SETS:
        path = TESTS / name
        if path.is_file():
            for item in json.loads(path.read_text(encoding="utf-8")):
                excluded.add(normalize(item.get("question", "")))
    return excluded


def normalize(question):
    return " ".join(question.lower().split()).rstrip("?.!")


def template_questions(term_code, format_term):
    path = COURSES_DIR / f"ee_{term_code}.json"
    if not path.is_file():
        raise FileNotFoundError(f"No collected course data for {term_code}: {path}")
    courses = json.loads(path.read_text(encoding="utf-8")).get("courses", [])
    term = format_term(term_code)
    for course in courses:
        for template in TEMPLATES:
            yield template.format(code=course["course_code"], term=term), "template"


def development_questions():
    path = TESTS / "semantic_course_questions.json"
    if path.is_file():
        for item in json.loads(path.read_text(encoding="utf-8")):
            if item.get("question"):
                yield item["question"], "discovery_dev"


def build_messages(question, docs, system_prompt):
    context = "\n\n".join(f"[{i}] {d['title']}\n{d['text']}" for i, d in enumerate(docs, 1))
    return [
        {"role": "system", "content": system_prompt(docs)},
        {"role": "user", "content": f"Sources:\n{context}\n\nQuestion: {question}"},
    ]


async def example_for(question, main):
    """Return (messages, answer, result, docs) for a rule-answered question, else None."""
    captured = {}
    original = main.get_context

    def capture(*args, **kwargs):
        captured["docs"] = original(*args, **kwargs)
        return captured["docs"]

    async def refuse(*args, **kwargs):
        raise NeedsLLM

    main.get_context, saved_message = capture, main._ollama_message
    main._ollama_message = refuse
    try:
        result = await main._answer(main.Question(question=question))
    except NeedsLLM:
        return None
    finally:
        main.get_context, main._ollama_message = original, saved_message
    docs = captured.get("docs")
    answer = result.get("answer")
    # Only answers grounded in the same numbered sources the prompt shows.
    if not docs or not isinstance(answer, str) or result.get("sources") is None:
        return None
    if len(result["sources"]) != len(docs):
        return None
    return build_messages(question, docs, main.system_prompt), answer, result, docs


def split_for(question):
    digest = hashlib.sha256(normalize(question).encode("utf-8")).digest()
    return "val" if digest[0] < 26 else "train"  # about 10%


async def export(term_code, limit=None, out_dir=OUT_DIR):
    from backend import main
    from backend.answer_quality import check_citations
    from backend.rag_service import format_term

    excluded = excluded_questions()
    questions, seen = [], set()
    for question, origin in [*template_questions(term_code, format_term),
                             *development_questions()]:
        key = normalize(question)
        if key in excluded or key in seen:
            continue
        seen.add(key)
        questions.append((question, origin))
    if limit:
        questions = questions[:limit]

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {name: (out_dir / f"sft_{name}.jsonl").open("w", encoding="utf-8")
             for name in ("train", "val")}
    stats = Counter()
    try:
        for question, origin in questions:
            example = await example_for(question, main)
            if example is None:
                stats["skipped_needs_llm_or_no_sources"] += 1
                continue
            messages, answer, result, docs = example
            _, invalid = check_citations(answer, docs)
            if invalid:
                stats["skipped_invalid_citations"] += 1
                continue
            split = split_for(question)
            record = {
                "messages": messages + [{"role": "assistant", "content": answer}],
                "meta": {"origin": origin, "decision_status": result.get("decision_status"),
                         "term_code": term_code},
            }
            files[split].write(json.dumps(record, ensure_ascii=False) + "\n")
            stats[split] += 1
            stats[f"origin_{origin}"] += 1
    finally:
        for handle in files.values():
            handle.close()
    stats["questions_considered"] = len(questions)
    (out_dir / "stats.json").write_text(json.dumps(dict(stats), indent=2), encoding="utf-8")
    return dict(stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--term", default="20271")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output", default=str(OUT_DIR))
    args = parser.parse_args()
    stats = asyncio.run(export(args.term, args.limit, args.output))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
