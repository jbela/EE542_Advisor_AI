"""Rule-based answers to course questions, built from the course records.

Covers record fields (title, units, description, restrictions, recommended
preparation), a course overview, several courses at once, course-to-course
comparisons, which of two courses comes first, which courses require a
course, and how often a course is offered. Prerequisite, corequisite and
schedule details reuse the existing rule paths.

answer_course_question() returns None when the question needs something
the records don't hold; the LLM then answers with the same records.
"""

import re

from backend.answer_quality import answer_exact_prerequisites, unverified_parts
from backend.prerequisite_service import format_rule
from backend.rag_service import format_requirement, format_term
from rag.course_query import collected_terms, parse_course_question

RECORD_FIELDS = ("title", "units", "description", "restrictions", "preparation")
SEASON_ORDER = (("1", "Spring"), ("3", "Fall"), ("2", "Summer"))
AND_LIST = r"[A-Z]{2,5}\s*-?\s*\d{3}[A-Z]?"
JOINED_CODES = re.compile(AND_LIST + r"\s*(?:,|and|&)\s*(?:" + AND_LIST + r"|\d{3})", re.I)
CODE_IN_TEXT = re.compile(r"\b([A-Z]{2,5})\s*-?\s*(\d{3}[A-Z]?)\b")


# ----------------------------------------------------------------- helpers


def _cite(index, doc):
    return f" [{index}]" if doc.get("url") else ""


def _records(docs, roles=None):
    """(index, doc) for course records, optionally limited to some roles."""
    return [(i, d) for i, d in enumerate(docs, 1)
            if d.get("retrieval_method") in ("exact", "history") and d.get("course_code")
            and (roles is None or d.get("role") in roles)]


def _record_for(code, docs):
    for i, doc in _records(docs):
        if doc.get("course_code") == code:
            return i, doc
    return None, None


def _title(doc):
    return " ".join(str(doc.get("course_title") or "").split())


def _units(doc):
    units = [u for u in doc.get("units") or [] if isinstance(u, (int, float))]
    if not units:
        return None
    if len(units) == 1:
        value = units[0]
        value = int(value) if float(value).is_integer() else value
        return f"{value} unit" + ("" if value == 1 else "s")
    low, high = min(units), max(units)
    return f"{low:g} to {high:g} units (variable)"


def _description(doc):
    return " ".join(str(doc.get("description") or "").split())


def _first_sentence(text, limit=160):
    sentence = re.split(r"(?<=[.!?])\s+", text)[0] if text else ""
    return sentence if len(sentence) <= limit else sentence[:limit - 3].rsplit(" ", 1)[0] + "..."


def _requirement(rule):
    if rule is None:
        return "Not specified in the record"
    if rule == []:
        return "None listed"
    formatted = format_rule(rule)
    if formatted:
        return formatted
    parts = unverified_parts(rule)
    if parts:
        return "; ".join(parts) + " (how these combine isn't verified)"
    return format_requirement(rule)


def _restrictions(doc):
    rows = doc.get("restrictions") or []
    only, excluded, other = [], [], []
    for row in rows:
        if not isinstance(row, dict):
            continue
        group = row.get("groupDescription") or row.get("groupCode")
        kind = str(row.get("restriction") or "").lower()
        if not group:
            continue
        (only if kind == "inclusive" else excluded if kind == "exclusive" else other).append(group)
    parts = []
    if only:
        parts.append("open only to " + ", ".join(only))
    if excluded:
        parts.append("not open to " + ", ".join(excluded))
    if other:
        parts.append("restricted by " + ", ".join(other))
    return "; ".join(parts) or None


def _where(doc):
    """'in Spring 2027' or a note that the record is from another semester."""
    term = format_term(doc.get("term_code"))
    if doc.get("historical"):
        requested = format_term(doc.get("requested_term"))
        return (f"{doc['course_code']} is not listed in the collected {requested} records; "
                f"this is from the {term} record.")
    return None


def _level(code):
    match = re.search(r"\d", code)
    return f"{code.split()[1][0]}00-level" if match else "Unknown"


def _sections_summary(doc):
    sections = doc.get("sections") or []
    lectures = [s for s in sections if str(s.get("type", "")).lower().startswith("lec")]
    count = len(lectures) or len(sections)
    if not sections:
        return None
    kind = "lecture section" if lectures else "section"
    return f"{count} {kind}{'' if count == 1 else 's'}"


# ----------------------------------------------------------------- record fields


def _field_lines(field, code, i, doc):
    cite = _cite(i, doc)
    term = format_term(doc.get("term_code"))
    if field == "title":
        return f"The title of {code} is **{_title(doc)}**.{cite}"
    if field == "units":
        units = _units(doc)
        if units is None:
            return f"The {term} record for {code} does not list units.{cite}"
        return f"{code} is {units} ({term} record).{cite}"
    if field == "description":
        text = _description(doc)
        if not text:
            return f"The {term} record for {code} has no course description.{cite}"
        return f"**{code} — {_title(doc)}**: {text}{cite}"
    if field == "restrictions":
        restriction = _restrictions(doc)
        if restriction is None:
            return (f"No class-level registration restrictions are listed in the {term} record "
                    f"for {code}. Prerequisites and D-Clearance are listed separately.{cite}")
        return f"In {term}, {code} is {restriction}.{cite}"
    if field == "preparation":
        prep = " ".join(str(doc.get("recommended_preparation") or "").split()).rstrip(".")
        if not prep:
            return f"No recommended preparation is listed in the {term} record for {code}.{cite}"
        return (f"Recommended preparation for {code} ({term}): {prep}. This is advice, "
                f"not a formal prerequisite.{cite}")
    return None


def _overview(code, i, doc, docs):
    cite = _cite(i, doc)
    header = f"**{code} — {_title(doc)}**"
    units = _units(doc)
    lines = [header + (f" ({units})" if units else "") + cite]
    note = _where(doc)
    if note:
        lines.append(note)
    description = _description(doc)
    if description:
        lines.append(description)
    prereq = answer_exact_prerequisites(f"What are the prerequisites for {code}?", docs)
    if prereq:
        lines.append("- " + prereq.split("\n\n")[0])
    else:
        lines.append(f"- Prerequisites: {_requirement(doc.get('prerequisites_structured'))}.")
    if doc.get("recommended_preparation"):
        prep = " ".join(str(doc["recommended_preparation"]).split()).rstrip(".")
        lines.append(f"- Recommended preparation (not required): {prep}.")
    if not doc.get("historical"):
        sections = _sections_summary(doc)
        if sections:
            lines.append(f"- {format_term(doc.get('term_code'))}: {sections} listed. Ask when "
                         f"it meets for times and instructors.{cite}")
    return "\n".join(lines)


def _lookup(question, parsed, docs):
    fields = parsed["fields"]
    targets = [code for code in parsed["courses"] if _record_for(code, docs)[1] is not None]
    if not targets:
        return None
    record_fields = [f for f in RECORD_FIELDS if f in fields]
    wants_prereqs = "prerequisites" in fields
    several = len(targets) > 1 and bool(JOINED_CODES.search(question))

    # "Prerequisites for EE 562 and EE 503": answer each course.
    if wants_prereqs and several and not record_fields:
        blocks = [answer_exact_prerequisites(f"What are the prerequisites for {code}?", docs)
                  for code in targets]
        blocks = [b for b in blocks if b]
        return "\n\n".join(blocks) if len(blocks) > 1 else None

    if record_fields:
        codes = targets if several else targets[:1]
        lines = []
        for code in codes:
            i, doc = _record_for(code, docs)
            note = _where(doc)
            if note:
                lines.append(note)
            lines += [_field_lines(field, code, i, doc) for field in record_fields]
            if wants_prereqs:
                prereq = answer_exact_prerequisites(f"What are the prerequisites for {code}?", docs)
                if prereq:
                    lines.append(prereq)
        return "\n\n".join(line for line in lines if line)

    # Fields other paths own (schedule, prerequisites, ...) are left to them.
    if fields - {"offered"}:
        return None
    stripped = re.sub(r"[^a-z0-9 ]", " ", question.lower())
    stripped = CODE_IN_TEXT.sub(" ", stripped.upper()).lower().split()
    # "EE 562?" or "what about 562?": nothing but the course.
    if parsed["overview"] or len(stripped) <= 1:
        return "\n\n".join(_overview(code, *_record_for(code, docs), docs) for code in targets[:3])
    return None


# ----------------------------------------------------------------- operations


def _compare(parsed, docs):
    rows = [(i, d) for i, d in _records(docs, roles={"compared"})]
    if len(rows) < 2:
        return None
    header = "| | " + " | ".join(f"{d['course_code']}{_cite(i, d)}" for i, d in rows) + " |"
    lines = [header, "|---" * (len(rows) + 1) + "|"]

    def row(label, values):
        cells = [str(v).replace("|", "/").replace("\n", " ") for v in values]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")

    row("Title", [_title(d) for _, d in rows])
    row("Units", [_units(d) or "Not listed" for _, d in rows])
    row("Level", [_level(d["course_code"]) for _, d in rows])
    row("Prerequisites", [_requirement(d.get("prerequisites_structured")) for _, d in rows])
    row("Corequisites", [_requirement(d.get("corequisites_structured"))
                         if d.get("corequisites_structured") else "None listed" for _, d in rows])
    row("Recommended preparation",
        [" ".join(str(d.get("recommended_preparation") or "None listed").split()) for _, d in rows])
    requested = format_term(rows[0][1].get("requested_term"))
    row(f"Listed in {requested}",
        [("Yes" + (f", {_sections_summary(d)}" if _sections_summary(d) else "")) if not d.get("historical")
         else f"No (latest record: {format_term(d.get('term_code'))})" for _, d in rows])
    row("Description", [_first_sentence(_description(d)) or "None" for _, d in rows])
    return ("Here is how the course records compare:\n\n" + "\n".join(lines)
            + "\n\nThese are catalog facts; an advisor can help decide which fits your program.")


def _mentions(text, code):
    return any(f"{m.group(1).upper()} {m.group(2).upper()}" == code
               for m in CODE_IN_TEXT.finditer(str(text or "")))


def _sequence(parsed, docs):
    codes = parsed["courses"][:2]
    found = [_record_for(code, docs) for code in codes]
    if any(doc is None for _, doc in found):
        return None
    (i_a, a), (i_b, b) = found
    code_a, code_b = codes
    for (i_x, x, code_x), (i_y, y, code_y) in (((i_a, a, code_a), (i_b, b, code_b)),
                                               ((i_b, b, code_b), (i_a, a, code_a))):
        rule = x.get("prerequisites_structured")
        if code_y in _flat_codes(rule):
            return (f"Take **{code_y} first**: it is a listed prerequisite for {code_x} "
                    f"({_requirement(rule)}).{_cite(i_x, x)}")
    for (i_x, x, code_x), code_y in (((i_a, a, code_a), code_b), ((i_b, b, code_b), code_a)):
        prep = " ".join(str(x.get("recommended_preparation") or "").split()).rstrip(".")
        if _mentions(prep, code_y):
            return (f"The records suggest **{code_y} first**: {code_x}'s recommended preparation "
                    f"is \"{prep}.\"{_cite(i_x, x)} That is advice, not a formal prerequisite, "
                    f"so you may be able to take them in either order.")
    return (f"Neither {code_a} nor {code_b} lists the other as a prerequisite or recommended "
            f"preparation in the course records{_cite(i_a, a)}{_cite(i_b, b)}, so the records "
            "don't set an order. An advisor can help sequence them for your program.")


def _flat_codes(rule):
    if isinstance(rule, dict):
        found = set(rule.get("courses") or [])
        for group in rule.get("groups") or []:
            found |= _flat_codes(group)
        return found
    return set()


def _dependents(parsed, docs):
    code = parsed["courses"][0]
    dependents = _records(docs, roles={"dependent"})
    if not dependents:
        target = _records(docs, roles={"target"})
        if not target:
            return None
        i, doc = target[0]
        return (f"No course in the collected {format_term(doc.get('term_code'))} EE records lists "
                f"{code} as a prerequisite or corequisite.{_cite(i, doc)}")
    term = format_term(dependents[0][1].get("term_code"))
    lines = [f"These {term} EE courses list {code} in their requirements:"]
    for i, doc in dependents:
        kind = doc.get("requirement_kind") or "prerequisite"
        rule = doc.get("prerequisites_structured" if kind == "prerequisite"
                       else "corequisites_structured")
        lines.append(f"- **{doc['course_code']} — {_title(doc)}** ({kind}: {_requirement(rule)})"
                     f"{_cite(i, doc)}")
    lines.append("Where a rule offers alternatives, you may not need " + code + " itself.")
    return "\n".join(lines)


def _frequency(parsed, docs):
    rows = _records(docs)
    if not rows:
        return None
    i, doc = rows[0]
    code = doc["course_code"]
    offered = set(doc.get("available_terms") or [])
    upto = str(doc.get("requested_term") or "")
    terms = [t for t in collected_terms() if not upto or t <= upto]
    if not offered or not terms:
        return None
    lines = [f"{code} appears in {len(offered & set(terms))} of the {len(terms)} collected "
             f"semesters from {format_term(terms[0])} to {format_term(terms[-1])}:{_cite(i, doc)}"]
    for digit, season in SEASON_ORDER:
        season_terms = [t for t in terms if t[4] == digit]
        if not season_terms:
            continue
        hits = [format_term(t) for t in season_terms if t in offered]
        listed = f" ({', '.join(hits)})" if hits else ""
        lines.append(f"- {season}: {len(hits)} of {len(season_terms)}{listed}")
    lines.append("Past listings show a pattern but don't guarantee future offerings.")
    return "\n".join(lines)


def answer_course_question(question, docs):
    """A rule-based answer from course records, or None."""
    parsed = parse_course_question(question)
    operation = parsed["operation"]
    if operation is None or not docs:
        return None
    if operation == "frequency":
        return _frequency(parsed, docs)
    if operation == "reverse_prerequisites":
        return _dependents(parsed, docs)
    if operation == "compare_courses":
        return _compare(parsed, docs)
    if operation == "sequence":
        return _sequence(parsed, docs)
    return _lookup(question, parsed, docs)
