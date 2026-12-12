"""Student prerequisite explanations based on verified structured course rules.

Course retrieval and rule evaluation remain in rag/. This module handles
question intent, evidence selection, and the student-facing explanation.
"""

from backend.rag_service import format_term
from backend.student_question import (
    completion_statuses,
    is_personal_prerequisite,
    target_course,
)
from rag.prerequisite_evaluator import evaluate_corequisites, evaluate_prerequisites
from rag.institution_documents import resolve_institution_id


def format_rule(rule):
    """Render verified nested AND/OR requirements without dropping operators."""
    if not isinstance(rule, dict):
        return None
    op = rule.get("operator")
    if op not in ("SINGLE", "AND", "OR"):
        return None
    children = rule.get("groups")
    if isinstance(children, list):
        if not children or op == "SINGLE":
            return None
        parts = [format_rule(child) for child in children]
        if any(x is None for x in parts):
            return None
        if op == "OR":
            # "one of (EE 101 and EE 102 or EE 103)" would be ambiguous.
            parts = [f"({part})" if child.get("operator") == "AND" else part
                     for part, child in zip(parts, children)]
    else:
        parts = rule.get("courses")
        if not isinstance(parts, list) or not parts or not all(isinstance(c, str) for c in parts):
            return None
        if op == "SINGLE" and len(parts) != 1:
            return None
    if op == "SINGLE":
        return parts[0]
    if op == "AND":
        return " and ".join(parts)
    required = rule.get("required_courses", 1)
    if type(required) is not int or not 1 <= required <= len(parts):
        return None
    if required == 1:
        return "one of (" + " or ".join(parts) + ")"
    return f"at least {required} of (" + ", ".join(parts) + ")"


def assess_prerequisite_scenario(
    question,
    docs,
    institution_id=None,
):
    """Return a structured safe decision or None for ordinary questions."""
    if not is_personal_prerequisite(question):
        return None

    institution_id = resolve_institution_id(institution_id)

    code = target_course(question)
    result = _assess_prerequisites(question, code, docs, institution_id)
    coreq = assess_corequisites(question, code, docs, institution_id)
    if coreq is not None:
        result = {
            "answer": result["answer"] + "\n\n" + coreq["answer"],
            "decision_status": combine_statuses(
                result["decision_status"], coreq["decision_status"]),
        }
    elif result["decision_status"] == "none_listed":
        result = {**result, "decision_status": "satisfied"}
    restriction = restriction_note(code, docs, institution_id)
    if restriction:
        result = {**result, "answer": result["answer"] + "\n\n" + restriction}
    return result


def restriction_note(code, docs, institution_id=None):
    """Class-level registration restrictions, which prerequisites don't cover."""
    i, doc = _current_record(code, docs, institution_id)
    if doc is None:
        return None
    only, excluded = [], []
    for row in doc.get("restrictions") or []:
        if not isinstance(row, dict) or not row.get("groupDescription"):
            continue
        kind = str(row.get("restriction") or "").lower()
        if kind == "inclusive":
            only.append(row["groupDescription"])
        elif kind == "exclusive":
            excluded.append(row["groupDescription"])
    parts = []
    if only:
        parts.append("open only to " + ", ".join(only))
    if excluded:
        parts.append("not open to " + ", ".join(excluded))
    if not parts:
        return None
    term = format_term(doc.get("term_code"))
    return (f"Registration for {code} in {term} is also restricted: "
            f"{'; '.join(parts)}. Check that this applies to you. [{i}]")


def combine_statuses(*statuses):
    """Both checks must pass; any failure fails; anything else is unknown."""
    if "not_satisfied" in statuses:
        return "not_satisfied"
    if all(s in ("satisfied", "none_listed") for s in statuses):
        return "satisfied"
    return "unknown"


def _current_record(code, docs, institution_id=None):
    """The single current-semester exact record for the target course."""
    institution_id = resolve_institution_id(institution_id)
    matches = [
        (i, doc) for i, doc in enumerate(docs, 1)
        if code and doc.get("course_code") == code
        and doc.get("institution_id") == institution_id
        and doc.get("retrieval_method") == "exact"
        and not doc.get("historical")
        and str(doc.get("term_code")) == str(doc.get("requested_term"))
    ]
    return matches[0] if len(matches) == 1 else (None, None)


def assess_corequisites(question, code, docs, institution_id=None):
    """Check listed corequisites against the student's reported courses.

    Returns None when the current record lists no corequisites, so ordinary
    prerequisite answers are unchanged.
    """
    i, doc = _current_record(code, docs, institution_id)
    if doc is None:
        return None
    rule = doc.get("corequisites_structured")
    if not rule:
        return None
    term = format_term(doc.get("term_code"))
    cite = f" [{i}]" if doc.get("url") else ""
    formatted = format_rule(rule)
    if formatted is None:
        return {
            "answer": (f"The {term} record for {code} lists corequisites, but their "
                       f"logical relationship could not be interpreted safely.{cite} "
                       "Please confirm them with the department."),
            "decision_status": "unknown",
        }
    rule_line = (f"Listed corequisites for {code} in {term}: {formatted}. A corequisite "
                 f"must be completed before or taken in the same term.{cite}")
    statuses = completion_statuses(question)
    if statuses is None:
        return {"answer": rule_line, "decision_status": "unknown"}
    status = evaluate_corequisites(
        rule, statuses["completed"], statuses.get("concurrent", set()),
        statuses["not_completed"],
    )
    if status == "satisfied":
        line = (f"Based on the courses you reported completing or taking this term, "
                f"you meet the listed corequisites for {code}.{cite}")
    elif status == "not_satisfied":
        line = (f"Based on what you reported, you have not met the listed corequisites "
                f"for {code}; you would need to take them in the same term or "
                f"complete them first.{cite}")
    else:
        line = (f"I cannot tell whether you meet the corequisites for {code} from the "
                f"courses you mentioned.{cite}")
    return {"answer": line + "\n\n" + rule_line, "decision_status": status}


def _assess_prerequisites(question, code, docs, institution_id):
    candidates = []
    for i, doc in enumerate(docs, 1):
        verification = doc.get("prerequisite_verification")
        if (
            code and doc.get("course_code") == code
            and doc.get("institution_id") == institution_id
            and doc.get("retrieval_method") == "exact"
            and not doc.get("historical")
            and str(doc.get("term_code")) == str(doc.get("requested_term"))
            and isinstance(verification, dict)
            and verification.get("institution_id") == institution_id
            and verification.get("status") == "verified"
            and isinstance(doc.get("prerequisites_structured"), (dict, list))
        ):
            candidates.append((i, doc))
    if len(candidates) != 1:
        return {
            "answer": "I can't assess your prerequisites from one current, verified rule for a clearly identified target course. Please confirm the course and its requirements with the relevant academic department.",
            "decision_status": "unknown",
        }

    i, doc = candidates[0]
    term = format_term(doc.get("term_code"))
    if doc["prerequisites_structured"] == []:
        return {
            "answer": (f"The {term} Schedule of Classes listing for {code} shows no "
                       f"prerequisites, so there are none to check. [{i}] That does not "
                       "guarantee registration: D-Clearance, restrictions and open seats "
                       "can still apply."),
            "decision_status": "none_listed",
        }
    rule = format_rule(doc["prerequisites_structured"])
    if rule is None:
        return {
            "answer": "The verified prerequisite rule could not be interpreted safely. Please confirm it with the relevant academic department.",
            "decision_status": "unknown",
        }

    rule_line = f"The verified listed prerequisites for {code} in {term} are {rule}. [{i}]"
    statuses = completion_statuses(question)
    if statuses is None:
        return {
            "answer": ("I couldn't reliably interpret which courses you've completed or haven't completed. "
                       "Please list them explicitly so I can check the requirements.\n\n" + rule_line),
            "decision_status": "unknown",
        }

    status = evaluate_prerequisites(
        doc["prerequisites_structured"],
        statuses["completed"],
        doc["prerequisite_verification"],
        not_completed_courses=statuses["not_completed"],
    )
    if status == "satisfied":
        conclusion = (f"Based on the courses you reported completing, you satisfy "
                      f"the verified listed prerequisites for {code} in {term}. [{i}]")
    elif status == "not_satisfied":
        conclusion = (f"Based on what you reported completing and not completing, "
                      f"you have not satisfied all verified listed prerequisites for {code} in {term}. [{i}]")
    else:
        conclusion = (f"I cannot determine whether you satisfy all listed prerequisites "
                      f"for {code}, because some course-completion information is missing or uncertain. [{i}]")
    return {
        "answer": (conclusion + "\n\n" + rule_line +
                   "\n\nThis checks only the listed prerequisites based on your "
                   "reported courses; it does not guarantee registration eligibility."),
        "decision_status": status,
    }


def answer_prerequisite_scenario(
    question,
    docs,
    institution_id=None,
):
    """Backward-compatible helper for callers expecting an answer string."""

    result = assess_prerequisite_scenario(
        question,
        docs,
        institution_id=institution_id,
    )

    return result["answer"] if result else None
