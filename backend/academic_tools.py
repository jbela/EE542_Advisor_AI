"""Academic rule checks exposed as tools.

Each tool wraps a rule check the backend already uses (prerequisite and
corequisite evaluation, course listings, the OIS final-semester rule,
question triage), so the logic lives in one place. TOOL_SPECS uses Ollama's
function-calling format; run_tool() validates arguments and never raises,
so a bad model call becomes an error result rather than a crash.

The LLM is offered these tools only when TG_LLM_TOOLS=1. Fixed-rule answer
paths in backend/main.py do not need the model to call them.
"""

import json
import re

from backend.policy_answers import final_semester_answer
from backend.question_triage import classify_question
from backend.rag_service import format_term
from rag.course_lookup import (
    find_course_offerings,
    get_term_collection_status,
    lookup_course,
)
from rag.prerequisite_evaluator import (
    evaluate_corequisites,
    evaluate_prerequisites,
    normalize_course_code,
)

TERM = re.compile(r"^\d{4}[123]$")
MAX_COURSES = 20


class ToolError(ValueError):
    pass


def _course(args):
    code = normalize_course_code(args.get("course_code"))
    if code is None:
        raise ToolError("course_code must look like 'EE 562'.")
    return code


def _term(args, default="20271"):
    term = str(args.get("term_code") or default)
    if not TERM.match(term):
        raise ToolError("term_code must look like 20271 (year + 1 spring, 2 summer, 3 fall).")
    return term


def _courses(args, key):
    value = args.get(key) or []
    if isinstance(value, str):
        value = [part for part in re.split(r"\s*,\s*", value) if part]
    if not isinstance(value, list) or len(value) > MAX_COURSES:
        raise ToolError(f"{key} must be a list of course codes.")
    codes = {normalize_course_code(code) for code in value}
    if None in codes:
        raise ToolError(f"{key} contains an invalid course code.")
    return codes


def _record(code, term):
    record = lookup_course(code, term, institution_id="usc")
    if record is None:
        raise ToolError(f"{code} is not in the collected {format_term(term)} listings.")
    return record


def check_prerequisites(args):
    code, term = _course(args), _term(args)
    record = _record(code, term)
    rule = record.get("prerequisites_display")
    verification = record.get("prerequisite_verification")
    status = evaluate_prerequisites(
        rule, _courses(args, "completed_courses"), verification,
        not_completed_courses=_courses(args, "not_completed_courses"),
    )
    return {
        "course_code": code, "term": format_term(term), "status": status,
        "rule": rule,
        "rule_verified": isinstance(verification, dict) and verification.get("status") == "verified",
        "source_url": record.get("source_url"),
        "note": "Checks listed prerequisites only; it does not guarantee registration.",
    }


def check_corequisites(args):
    code, term = _course(args), _term(args)
    record = _record(code, term)
    rule = record.get("corequisites_display")
    completed = _courses(args, "completed_courses")
    concurrent = _courses(args, "concurrent_courses")
    not_completed = _courses(args, "not_completed_courses")
    # The record leaves the field empty; that is not proof there are none.
    status = "not_specified" if rule is None else evaluate_corequisites(
        rule, completed, concurrent, not_completed)
    return {
        "course_code": code, "term": format_term(term), "status": status,
        "rule": rule, "source_url": record.get("source_url"),
        "note": "A corequisite must be completed before or taken in the same term.",
    }


def check_course_offered(args):
    code, term = _course(args), _term(args)
    collection = get_term_collection_status(term, institution_id="usc")
    if collection["status"] != "collected":
        status = "term_not_collected"
    else:
        status = "listed" if lookup_course(code, term, institution_id="usc") else "not_listed"
    offerings = find_course_offerings(code, institution_id="usc")
    return {
        "course_code": code, "term": format_term(term), "status": status,
        "collected_terms_listing_course": [format_term(o["term_code"]) for o in offerings[:10]],
        "source_url": f"https://classes.usc.edu/term/{term}/course/{code.replace(' ', '')}",
        "note": "A listing does not confirm open seats or eligibility.",
    }


def ois_final_semester_rule(_args):
    result = final_semester_answer(
        "Can an F-1 international student take a reduced course load in the final semester?")
    if result is None:
        raise ToolError("The OIS reduced course load page is not available.")
    return {"status": "found", "answer": result["answer"],
            "source_url": result["sources"][0]["url"]}


def classify(args):
    question = args.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ToolError("question is required.")
    return classify_question(question[:2000])


def _object(properties, required):
    return {"type": "object", "properties": properties, "required": required}


COURSE = {"type": "string", "description": "Course code, e.g. 'EE 562'."}
TERM_ARG = {"type": "string", "description": "USC term code, e.g. 20271 for Spring 2027."}
COURSE_LIST = {"type": "array", "items": {"type": "string"}}

TOOLS = {
    "check_prerequisites": (check_prerequisites, (
        "Check whether a student's reported courses satisfy a course's listed prerequisites.",
        _object({"course_code": COURSE, "term_code": TERM_ARG,
                 "completed_courses": COURSE_LIST, "not_completed_courses": COURSE_LIST},
                ["course_code", "completed_courses"]))),
    "check_corequisites": (check_corequisites, (
        "Check a course's listed corequisites against completed and same-term courses.",
        _object({"course_code": COURSE, "term_code": TERM_ARG,
                 "completed_courses": COURSE_LIST, "concurrent_courses": COURSE_LIST,
                 "not_completed_courses": COURSE_LIST},
                ["course_code"]))),
    "check_course_offered": (check_course_offered, (
        "Check whether a course is listed in a semester's collected USC schedule.",
        _object({"course_code": COURSE, "term_code": TERM_ARG}, ["course_code"]))),
    "ois_final_semester_rule": (ois_final_semester_rule, (
        "Quote the OIS rule on F-1/J-1 students taking a reduced load in their final semester.",
        _object({}, []))),
    "classify_question": (classify, (
        "Classify a question as routine, advisor_review or specialist_referral, with offices to contact.",
        _object({"question": {"type": "string"}}, ["question"]))),
}

TOOL_SPECS = [
    {"type": "function",
     "function": {"name": name, "description": description, "parameters": parameters}}
    for name, (_, (description, parameters)) in TOOLS.items()
]


def run_tool(name, arguments):
    """Run one tool call; returns {"tool", "ok", "result" | "error"}."""
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except ValueError:
            arguments = None
    if name not in TOOLS:
        return {"tool": name, "ok": False, "error": "Unknown tool."}
    if not isinstance(arguments, dict):
        return {"tool": name, "ok": False, "error": "Arguments must be an object."}
    try:
        return {"tool": name, "ok": True, "result": TOOLS[name][0](arguments)}
    except ToolError as exc:
        return {"tool": name, "ok": False, "error": str(exc)}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"tool": name, "ok": False, "error": f"Rule check failed: {type(exc).__name__}"}


def tool_source(call, index):
    """A tool result as a numbered, citable source for the answer."""
    result = call.get("result") or {}
    return {
        "institution_id": "usc",
        "id": f"tool_{call['tool']}_{index}",
        "title": f"Rule check: {call['tool']}",
        "text": json.dumps(result, ensure_ascii=False)[:1800],
        "url": result.get("source_url"),
        "category": "rule_check",
        "retrieval_method": "tool",
        "course_code": result.get("course_code"),
        "term_code": None,
        "historical": False,
    }
