"""Course-question benchmark: parsing and answers.

Two parts:

labeled   tests/course_questions.json: hand-checked questions with the
          expected courses and semesters and answer checks.
golden    Generated from the course records: for every course in a term,
          ask for its title, units, description, prerequisites, schedule,
          instructor and listing, and check the answer contains the value
          from the record. Record facts should never need the LLM, so the
          golden part always runs with the LLM disabled.

    py -m rag.evaluate_courses                 # both parts, labeled with the LLM
    py -m rag.evaluate_courses --no-llm        # fast: LLM answers count as missing
    py -m rag.evaluate_courses --part golden --term 20271

The labeled part pins today's date to the file's reference_date, so
"this semester" stays testable. Writes reports/course_evaluation.json.
"""

import argparse
import asyncio
import json
import os
import re
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from ingestion.requisite_rules import rule_from_usc
from rag.evaluate_end_to_end import check

ROOT = Path(__file__).resolve().parents[1]
LABELED = ROOT / "tests" / "course_questions.json"
COURSES_DIR = ROOT / "data" / "courses"
REPORT = ROOT / "reports" / "course_evaluation.json"
SEASONS = {"1": "Spring", "2": "Summer", "3": "Fall"}


class LLMDisabled(Exception):
    pass


def term_name(code):
    return f"{SEASONS[code[-1]]} {code[:4]}"


def squash(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def requirement_codes(rule):
    """All course codes in a stored requirement structure."""
    if isinstance(rule, dict):
        found = list(rule.get("courses") or [])
        for group in rule.get("groups") or []:
            found += requirement_codes(group)
        return found
    return []


def golden_questions(term_code):
    """Fact questions whose expected values come straight from the records."""
    data = json.loads((COURSES_DIR / f"ee_{term_code}.json").read_text(encoding="utf-8"))
    term = term_name(term_code)
    items = []
    for course in data.get("courses", []):
        code = course["course_code"]

        def add(field, question, expect):
            items.append({"id": f"{field}:{code}", "group": field, "question": question,
                          "parse": {"courses": [code]},
                          "expect": {**expect, "answer_source": "rule"}})

        add("title", f"What is the title of {code}?",
            {"contains_all": [squash(course["title"])]})
        units = course.get("units") or []
        if len(units) == 1:
            value = units[0]
            add("units", f"How many units is {code}?",
                {"contains_any": [f"{value} unit", f"{float(value):.1f} unit"]})
        words = squash(course.get("description")).split()[:6]
        if words:
            add("description", f"What is {code} about?", {"contains_all": [" ".join(words)]})
        rule = course.get("prerequisites_display")
        if rule:
            add("prerequisites", f"What are the prerequisites for {code}?",
                {"contains_all": sorted(set(requirement_codes(rule)))})
        else:
            add("prerequisites", f"What are the prerequisites for {code}?",
                {"contains_any": ["does not specify", "No prerequisites"]})
        sections = course.get("sections") or []
        if sections and sections[0].get("section_id"):
            add("schedule", f"When does {code} meet in {term}?",
                {"contains_all": [str(sections[0]["section_id"])]})
        names = [i.get("lastName") for s in sections for i in s.get("instructors") or []
                 if i.get("lastName")]
        if names:
            add("instructor", f"Who teaches {code} in {term}?", {"contains_any": names})
        add("offered", f"Is {code} offered in {term}?", {"contains_any": ["appears", "is listed"]})

        # Eligibility from the official requisite structure: completing every
        # listed course must satisfy it; completing none must not.
        pre = rule_from_usc(course.get("prerequisites"))
        co = rule_from_usc(course.get("corequisites"))
        if pre and co is not None:
            required = sorted(set(requirement_codes(pre)) - {code})
            needed = sorted(set(required) | set(requirement_codes(co) if co else []) - {code})
            for label, question, mentioned, status in (
                ("all", f"I have completed {join_codes(needed, 'and')}. Can I take {code}?",
                 needed, "satisfied"),
                ("none", f"I haven't taken {join_codes(required, 'or')}. Can I take {code}?",
                 required, "not_satisfied"),
            ):
                items.append({"id": f"eligibility-{label}:{code}", "group": "eligibility",
                              "question": question, "parse": {"courses": [*mentioned, code]},
                              "expect": {"decision_status": status, "answer_source": "rule"}})
    return items


def join_codes(codes, word):
    return codes[0] if len(codes) == 1 else ", ".join(codes[:-1]) + f" {word} {codes[-1]}"


async def answer(question, allow_llm):
    from backend import main
    if allow_llm:
        return await main.ask(main.Question(question=question))
    saved = main._ollama_message

    async def refuse(*args, **kwargs):
        raise LLMDisabled

    main._ollama_message = refuse
    try:
        return await main.ask(main.Question(question=question))
    except LLMDisabled:
        return {"answer": "", "sources": [], "answer_source": "llm_disabled"}
    finally:
        main._ollama_message = saved


def parse_checks(item):
    from rag.course_query import resolve_courses, resolve_terms
    expected = item.get("parse") or {}
    checks = {}
    if "courses" in expected:
        checks["parse_courses"] = resolve_courses(item["question"]) == expected["courses"]
    if "terms" in expected:
        checks["parse_terms"] = resolve_terms(item["question"]) == expected["terms"]
    return checks


async def run_items(items, allow_llm, verbose=True):
    rows = []
    for item in items:
        started = time.perf_counter()
        parsed = parse_checks(item)
        try:
            response = await answer(item["question"], allow_llm)
            error = None
        except Exception as exc:  # noqa: BLE001 - one failure must not stop the run
            response, error = {}, f"{type(exc).__name__}: {exc}"[:300]
        answered = check(item, response) if error is None else {"request": False}
        answered.pop("citations_valid", None) if not response.get("sources") else None
        row = {
            "id": item["id"], "group": item["group"], "question": item["question"],
            "parse_ok": all(parsed.values()), "answer_ok": all(answered.values()),
            "checks": {**parsed, **answered}, "answer_source": response.get("answer_source"),
            "seconds": round(time.perf_counter() - started, 2), "error": error,
            "answer": response.get("answer"),
        }
        rows.append(row)
        if verbose:
            failed = [k for k, ok in row["checks"].items() if not ok]
            mark = "PASS" if row["parse_ok"] and row["answer_ok"] else "FAIL"
            print(f"{mark} {item['id']:<26} {row['answer_source'] or '-':<14} {', '.join(failed)}",
                  flush=True)
    return rows


def summarize(rows):
    groups = defaultdict(lambda: {"n": 0, "parse": 0, "answer": 0})
    for row in rows:
        g = groups[row["group"]]
        g["n"] += 1
        g["parse"] += row["parse_ok"]
        g["answer"] += row["answer_ok"]
    n = len(rows) or 1
    return {
        "questions": len(rows),
        "parse_accuracy": round(sum(r["parse_ok"] for r in rows) / n, 3),
        "answer_accuracy": round(sum(r["answer_ok"] for r in rows) / n, 3),
        "fully_correct": sum(r["parse_ok"] and r["answer_ok"] for r in rows),
        "by_group": {k: f"parse {v['parse']}/{v['n']}, answer {v['answer']}/{v['n']}"
                     for k, v in sorted(groups.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--part", choices=("labeled", "golden", "both"), default="both")
    parser.add_argument("--no-llm", action="store_true",
                        help="Disable the LLM for the labeled part too")
    parser.add_argument("--term", default="20271", help="Term for the golden part")
    parser.add_argument("--only", nargs="*", help="Labeled question ids to run")
    parser.add_argument("--output", default=str(REPORT))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    report = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "model": os.getenv("OLLAMA_MODEL", "qwen2.5:3b")}
    if args.part in ("labeled", "both"):
        data = json.loads(LABELED.read_text(encoding="utf-8"))
        os.environ["TG_TODAY"] = data["reference_date"]
        items = data["questions"]
        if args.only:
            items = [i for i in items if i["id"] in set(args.only)]
        rows = asyncio.run(run_items(items, allow_llm=not args.no_llm, verbose=not args.quiet))
        report["labeled"] = {"llm": not args.no_llm, "summary": summarize(rows), "results": rows}
        print(json.dumps(report["labeled"]["summary"], indent=2))
    if args.part in ("golden", "both"):
        items = golden_questions(args.term)
        rows = asyncio.run(run_items(items, allow_llm=False, verbose=not args.quiet))
        failures = [{k: r[k] for k in ("id", "checks", "answer_source", "answer")}
                    for r in rows if not (r["parse_ok"] and r["answer_ok"])]
        report["golden"] = {"term": args.term, "summary": summarize(rows), "failures": failures}
        print(json.dumps(report["golden"]["summary"], indent=2))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Report: {output}")


if __name__ == "__main__":
    main()
