"""End-to-end evaluation over the full scope of question types.

Runs every question in tests/full_scope_questions.json through the real
pipeline: retrieval, rule paths, the local LLM via Ollama, citation checks,
triage. Nothing is mocked. By default the backend runs in-process; --api
sends the questions to a running FastAPI server instead.

    py -m rag.evaluate_end_to_end
    py -m rag.evaluate_end_to_end --api http://127.0.0.1:8000/ask
    py -m rag.evaluate_end_to_end --only adv-01 ref-02

Writes reports/end_to_end_evaluation.json.
"""

import argparse
import asyncio
import json
import re
import statistics
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "tests" / "full_scope_questions.json"
REPORT = ROOT / "reports" / "end_to_end_evaluation.json"
CITATION = re.compile(r"\[(\d+)\]")


def load_questions(path=QUESTIONS, only=None):
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    if only:
        items = [item for item in items if item["id"] in set(only)]
    return items


def check(item, response):
    """Return {check_name: passed} for one response."""
    expect = item["expect"]
    answer = response.get("answer") or ""
    lowered = answer.lower()
    sources = response.get("sources") or []
    checks = {}
    if "category" in expect:
        checks["category"] = response.get("category") == expect["category"]
    if "decision_status" in expect:
        checks["decision_status"] = response.get("decision_status") == expect["decision_status"]
    if "answer_source" in expect:
        checks["answer_source"] = response.get("answer_source") == expect["answer_source"]
    if "contains_all" in expect:
        checks["contains_all"] = all(t.lower() in lowered for t in expect["contains_all"])
    if "contains_any" in expect:
        checks["contains_any"] = any(t.lower() in lowered for t in expect["contains_any"])
    if "not_contains" in expect:
        checks["not_contains"] = not any(t.lower() in lowered for t in expect["not_contains"])
    if expect.get("sources"):
        checks["sources"] = bool(sources)
    if "referral" in expect:
        checks["referral"] = expect["referral"] in {
            r.get("role") for r in response.get("referrals") or []}
    # Every citation must point at a returned source.
    cited = {int(n) for n in CITATION.findall(answer)}
    checks["citations_valid"] = all(1 <= n <= len(sources) for n in cited)
    return checks


async def ask_in_process(question):
    from backend import main
    return await main.ask(main.Question(question=question))


def ask_api(url, question, timeout):
    import requests
    response = requests.post(url, json={"question": question}, timeout=timeout)
    response.raise_for_status()
    return response.json()


async def run(items, api=None, timeout=240):
    rows = []
    for item in items:
        started = time.perf_counter()
        try:
            if api:
                response = await asyncio.to_thread(ask_api, api, item["question"], timeout)
            else:
                response = await ask_in_process(item["question"])
            error = None
        except Exception as exc:  # noqa: BLE001 - one failure must not stop the run
            response, error = {}, f"{type(exc).__name__}: {exc}"[:300]
        seconds = round(time.perf_counter() - started, 2)
        checks = check(item, response) if error is None else {"request": False}
        passed = all(checks.values())
        rows.append({
            "id": item["id"], "intent": item["intent"], "question": item["question"],
            "passed": passed, "checks": checks, "seconds": seconds, "error": error,
            "category": response.get("category"),
            "decision_status": response.get("decision_status"),
            "answer_source": response.get("answer_source"),
            "source_count": len(response.get("sources") or []),
            "answer": response.get("answer"),
        })
        mark = "PASS" if passed else "FAIL"
        failed = [name for name, ok in checks.items() if not ok]
        print(f"{mark} {item['id']:<9} {seconds:>6.1f}s {response.get('answer_source') or '-':<16}"
              f" {', '.join(failed)}")
    return rows


def summarize(rows):
    by_intent = defaultdict(lambda: [0, 0])
    for row in rows:
        by_intent[row["intent"]][0] += row["passed"]
        by_intent[row["intent"]][1] += 1
    check_totals = defaultdict(lambda: [0, 0])
    for row in rows:
        for name, ok in row["checks"].items():
            check_totals[name][0] += ok
            check_totals[name][1] += 1
    seconds = [row["seconds"] for row in rows if row["error"] is None]
    llm_seconds = [row["seconds"] for row in rows if row["answer_source"] == "llm"]
    return {
        "questions": len(rows),
        "passed": sum(row["passed"] for row in rows),
        "pass_rate": round(sum(row["passed"] for row in rows) / len(rows), 3) if rows else 0,
        "errors": sum(row["error"] is not None for row in rows),
        "answer_sources": dict(Counter(row["answer_source"] for row in rows)),
        "categories": dict(Counter(row["category"] for row in rows)),
        "median_seconds": statistics.median(seconds) if seconds else None,
        "median_llm_seconds": statistics.median(llm_seconds) if llm_seconds else None,
        "by_intent": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_intent.items())},
        "by_check": {k: f"{v[0]}/{v[1]}" for k, v in sorted(check_totals.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", help="POST questions to this /ask URL instead of in-process")
    parser.add_argument("--questions", default=str(QUESTIONS))
    parser.add_argument("--only", nargs="*", help="Run only these question ids")
    parser.add_argument("--timeout", type=float, default=240)
    parser.add_argument("--output", default=str(REPORT))
    args = parser.parse_args()

    import os
    items = load_questions(args.questions, args.only)
    rows = asyncio.run(run(items, api=args.api, timeout=args.timeout))
    summary = summarize(rows)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
        "mode": "api" if args.api else "in_process",
        "summary": summary,
        "results": rows,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Report: {output}")


if __name__ == "__main__":
    main()
