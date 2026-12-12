"""Rule-based answers to catalog questions ("Which courses meet on Fridays?").

The matching courses come from rag/advisor_retrieval.py (route "catalog");
this module only lists them, says what was filtered, and states the limits
of the records (sections without an instructor, unlisted prerequisites).
"""

from backend.rag_service import format_term
from rag.catalog_query import describe_filters, describe_level, parse_catalog_filters
from rag.course_lookup import list_courses

MAX_LISTED = 40


def _sections(doc):
    wanted = set(doc.get("matched_sections") or [])
    return [s for s in doc.get("sections") or [] if s.get("section_id") in wanted]


def _meeting(section):
    parts = []
    for meeting in section.get("schedule") or []:
        days = "/".join(meeting.get("days") or []) or "TBA"
        start, end = meeting.get("startTime"), meeting.get("endTime")
        parts.append(f"{days} {start}-{end}" if start and end and start[0].isdigit() else days)
    return ", ".join(parts) or "time TBA"


def _instructors(section):
    names = [f"{p.get('firstName', '')} {p.get('lastName', '')}".strip()
             for p in section.get("instructors") or []]
    return ", ".join(n for n in names if n)


def _detail(doc, filters):
    sections = _sections(doc)
    if not sections:
        return ""
    shown = []
    for section in sections[:3]:
        text = f"{section.get('type', 'Section')} {section.get('section_id')}: {_meeting(section)}"
        if "instructor" in filters and _instructors(section):
            text += f" ({_instructors(section)})"
        shown.append(text)
    more = f"; +{len(sections) - 3} more" if len(sections) > 3 else ""
    return " — " + "; ".join(shown) + more


def _unassigned_sections(term_code):
    total = missing = 0
    for course in list_courses(term_code):
        for section in course.get("sections") or []:
            total += 1
            missing += not section.get("instructors")
    return missing, total


def answer_catalog_query(question, docs, term_code):
    """List the courses that matched a catalog query, or None if not one."""
    filters = parse_catalog_filters(question)
    if filters is None:
        return None
    matches = [(i, d) for i, d in enumerate(docs, 1) if d.get("role") == "catalog_match"]
    if docs and not matches:
        return None
    term = format_term(term_code)
    described = describe_filters(filters)
    level = describe_level(filters)

    def subject(count=2):
        noun = "course" if count == 1 else "courses"
        return " ".join(part for part in (level, "EE", noun, "in", term, described) if part)

    notes = []
    if filters.get("no_prerequisites"):
        notes.append("“No prerequisites listed” means the Schedule of Classes record lists none; "
                     "it doesn't rule out department or program requirements, D-Clearance, "
                     "or recommended preparation.")
    if "instructor" in filters:
        missing, total = _unassigned_sections(term_code)
        if missing:
            notes.append(f"{missing} of {total} {term} EE sections don't list an instructor yet, "
                         "so this may be incomplete.")

    if not matches:
        if "instructor" in filters:
            lines = [f"No {term} EE section in the collected records lists an instructor "
                     f"named {filters['instructor']}."]
        else:
            lines = [f"I found no {subject()} in the collected records."]
        return "\n\n".join(lines + notes)

    if filters.get("count"):
        verb = "is" if len(matches) == 1 else "are"
        lines = [f"{len(matches)} {subject(len(matches))} {verb} listed in the collected records:"]
    else:
        lines = [f"{len(matches)} {subject(len(matches))}:"]
    for i, doc in matches[:MAX_LISTED]:
        title = doc.get("course_title") or doc.get("title") or ""
        title = title.split(" - ", 1)[-1] if title.startswith(doc["course_code"]) else title
        title = " ".join(title.split())
        lines.append(f"- **{doc['course_code']}** {title}{_detail(doc, filters)} [{i}]")
    if len(matches) > MAX_LISTED:
        lines.append(f"- …and {len(matches) - MAX_LISTED} more.")
    return "\n".join(lines) + ("\n\n" + "\n".join(notes) if notes else "")
