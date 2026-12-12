"""Single routing entry point for USC advising retrieval.

Retrieval algorithms live in course_lookup.py and retrieve.py.  The backend
should use retrieve_for_advisor() instead of deciding routes independently.
"""
import re

from rag.course_lookup import get_term_collection_status
from rag.course_query import is_collected, parse_course_question, resolve_terms
from rag.catalog_query import course_matches, parse_catalog_filters
from rag.syllabus_lookup import find_syllabus_term
from rag.syllabus_grading import lookup_grading_fact
from rag.academic_intent import is_degree_policy
from rag.student_question import has_personal_prerequisite_intent
from rag.institution_documents import (
    resolve_institution_id,
    load_institution_document,
)

from rag.course_lookup import (
    extract_course_codes,
    find_course_offerings,
    list_courses,
    lookup_course,
    lookup_course_history,
    COURSES_DIR,
)


from config.institution_context import get_default_term

# Grading-policy questions can only be answered from a syllabus, so they
# take the syllabus route even when none is imported (the answer then says
# so instead of borrowing another course's catalog grading mode).
GRADING_POLICY_PATTERN = re.compile(
    r"\b(?:grading\s+(?:policy|policies|breakdown|scheme|weights?)|"
    r"grade\s+(?:breakdown|weights?|distribution)|how\s+(?:is|are)\s+.{0,40}\bgraded|"
    r"worth(?!\s+(?:it|taking))|late\s+(?:policy|submissions?)|attendance\s+policy)\b",
    re.IGNORECASE,
)

SYLLABUS_CONTENT_PATTERN = re.compile(
    r"\b("
    r"grading|grades?|percent(?:age)?|weight(?:ing)?|worth|"
    r"final project|gold version|assignments?|late policy|"
    r"late submissions?|attendance|quizzes?|"
    r"learning objectives|topics?|textbooks?|"
    r"office hours|ai policy|"
    r"generative\s+ai|ai\s+usage|"
    r"artificial intelligence\s+(?:usage\s+)?policy|"
    r"chatgpt|academic integrity|"
    r"guarantee(?:s|d)?\s+(?:me\s+)?an?\s+[a-f][+-]?|"
    r"score.*(?:an?\s+[a-f][+-]?)|"
    r"python|c\+\+|c programming|programming experience|"
    r"programming languages?|"
    r"labs?|laborator(?:y|ies)|"
    r"machine learning|deep learning|"
    r"who teaches|who is the professor|"
    r"who is the instructor|"
    r"course materials?|required books?|"
    r"recommended preparation"
    r")\b",
    re.IGNORECASE,
)

HISTORICAL_CATALOG_PATTERN = re.compile(
    r"\b("
    r"(?:what|which|list|show|find|display|tell me)\b.*"
    r"\b(?:courses?|classes)\b.*"
    r"\b(?:offered|available|listed|scheduled)"
    r"|"
    r"(?:list|show|display|tell me)\b.*"
    r"\b(?:all|every)\b.*"
    r"\b(?:courses?|classes)\b"
    r"|"
    r"how many\b.*"
    r"\b(?:courses?|classes)\b"
    r")",
    re.IGNORECASE,
)

SEMESTER_PATTERN = re.compile(
    r"\b(Spring|Summer|Fall)\s+(?:of\s+)?(20\d{2})\b",
    re.IGNORECASE,
)


def extract_semester(question):
    """The one semester a question names, or None for none or several.

    Understands "Fall 2026", "fall '26", "Sp27", term codes and relative
    phrases such as "this semester" (see rag.course_query.resolve_terms).
    """
    terms = resolve_terms(question)
    return terms[0] if len(terms) == 1 else None


EXACT_LOOKUP_PATTERN = re.compile(
    r"\b(prerequisites?|pre[- ]?reqs?|corequisites?|co[- ]?reqs?|"
    r"units?|requirements?|restrictions?|who teaches|instructors?|"
    r"course description|offered|offering|available|availability|"
    r"schedule|sections?|recommended preparation|"
    r"preparation|prepare|before taking|need to take|"
    r"need to complete|completed|enroll|enrollment|"
    r"eligible|eligibility|need both|need either|"
    r"sufficient|enough|satisfy|eligible|qualify|"
    r"last offered|most recent listing)\b",
    re.IGNORECASE,
)

# Prefer policies for university-wide questions that are not about a named course.
POLICY_PATTERN = re.compile(
    r"\b(policy|policies|visa|immigration|ois|international students?|"
    r"registration|register|d[- ]?clearance|waiver|exception|"
    r"degree requirements?|graduation requirements?|academic standing|"
    r"leave of absence|reduced course load|deadline|tuition|"
    r"transfer credit|transfer course|course substitution|"
    r"substitute|substitution|equivalency|equivalent course|"
    r"academic calendar|student services|"
    r"degree progress|degree audit|graduation progress|"
    r"academic accommodations?|disability accommodations?|"
    r"accessibility|student status|f-?1|j-?1)\b",
    re.IGNORECASE,
)

# Procedural policy questions must not be routed to course discovery just
# because they mention a specific course code.
POLICY_PROCEDURE_PATTERN = re.compile(
    r"\b(?:d[- ]?clearance|clearance request|reduced course load|"
    r"academic accommodations?|disability accommodations?|accessibility|"
    r"ois|international students?|visa|immigration|student status|"
    r"leave of absence|registration deadlines?|academic policies|"
    r"waivers?|substitutions?|transfer credit)\b",
    re.IGNORECASE,
)

COURSE_SPECIFIC_FACT_PATTERN = re.compile(
    r"\b(?:prerequisites?|pre[- ]?reqs?|corequisites?|restrictions?|"
    r"requirements? for|eligible for|can i take|can i enroll|"
    r"offered|availability|last offered)\b",
    re.IGNORECASE,
)

COURSE_PATTERN = re.compile(
    r"\b(courses?|classes|syllab(?:us|i)|topics?|curriculum|"
    r"instructors?|prerequisites?|corequisites?|electives?)\b",
    re.IGNORECASE,
)

SUBJECT_DISCOVERY_PATTERN = re.compile(
    r"\b("
    r"i want to (?:learn|study|understand|explore)|"
    r"i am interested in|i'm interested in|"
    r"interested in learning|"
    r"where can i (?:learn|study|explore)(?: about)?|"
    r"which (?:courses?|class|classes) "
    r"(?:teach|teaches|cover|covers|focus(?:es)? on)|"
    r"(?:courses?|class|classes) (?:about|related to)"
    r")\b",
    re.IGNORECASE,
)

# Section facts (meeting times, instructors, seats) come from the Schedule of
# Classes record for the requested semester, not from a syllabus.
SCHEDULE_PATTERN = re.compile(
    r"\b(?:when does .{0,40}\bmeet|meeting (?:times?|days?)|what time|"
    r"class times?|lecture times?|days? and times?|"
    r"who (?:teaches|taught|is teaching|was teaching|will teach)|"
    r"instructors?|professors?|open seats?|seats?|how full|"
    r"sections?|time slots?)\b",
    re.IGNORECASE,
)


def asks_schedule(question):
    return bool(SCHEDULE_PATTERN.search(question))


COMPARISON_PATTERN = re.compile(
    r"\b(compare|comparison|difference|different|"
    r"changed|change between|versus|vs\.?)\b",
    re.IGNORECASE,
)

AVAILABILITY_PATTERN = re.compile(
    r"\b(offered|offering|available|availability|"
    r"scheduled|listed|sections?)\b",
    re.IGNORECASE,
)

HISTORY_PATTERN = re.compile(
    r"\b(last offered|most recent listing|"
    r"previously offered|course history)\b",
    re.IGNORECASE,
)

ENROLLMENT_PATTERN = re.compile(
    r"\b(can i enroll|can i take|am i eligible|"
    r"do i need|have i completed|"
    r"need both|need either)\b",
    re.IGNORECASE,
)


LISTING_CUE = re.compile(
    r"\b(?:which|what|list|show|are there|any|how many|find|give me|number of)\b", re.I)


def catalog_filters(question):
    """Catalog filters for a listing question ("Which ... courses ..."), else None."""
    if not LISTING_CUE.search(question):
        return None
    return parse_catalog_filters(question)


def choose_retrieval_method(question):
    """
    Route academic advising questions by intent.

    Returns:
        exact: specific course facts
        availability: course offering questions
        history: previous course offerings
        comparison: compare course records
        policy: university policy questions
        course: course discovery
        general: general academic questions
    """

    codes = extract_course_codes(question)

    if is_degree_policy(question):
        return "policy"

    # Route procedural policies first, including named-course D-Clearance.
    # 'What are the prerequisites for EE 597?' remains an exact lookup.
    if POLICY_PROCEDURE_PATTERN.search(question):
        return "policy"

    if re.search(
        r"\b(substitute|substitution|transfer credit|"
        r"transfer course|equivalency|equivalent course)\b",
        question,
        re.IGNORECASE
    ):
        return "policy"

    if (
        not codes
        and HISTORICAL_CATALOG_PATTERN.search(question)
        and extract_semester(question)
    ):
        return "historical_catalog"

    if codes:
        q = question.lower()

        if has_personal_prerequisite_intent(question):
            return "exact"

        # Course operations that the generic patterns below would misread:
        # "how often is X offered" is not "is X offered", and comparing two
        # courses is not comparing two semesters.
        operation = parse_course_question(question)["operation"]
        # Comparing syllabus content (grading, policies) stays a syllabus comparison.
        if operation == "compare_courses" and SYLLABUS_CONTENT_PATTERN.search(question):
            operation = None
        if operation in ("frequency", "reverse_prerequisites", "compare_courses"):
            return operation
        if operation == "sequence":
            return "exact"

        if (
            ("last known" in q or "last available" in q)
            and (
                "requirements" in q
                or "prerequisites" in q
                or "show" in q
            )
        ):
            return "history"

        if re.search(
            r"\b(can i take|can i enroll|is .* offered|"
            r"is .* listed|is .* available)\b",
            q
        ) and not re.search(
            r"\b(if i completed|if i have completed|"
            r"without|prerequisites?)\b",
            q
        ):
            return "availability"

        if (
            "difference between" in q
            and "prerequisite" in q
            and "recommended preparation" in q
        ):
            return "exact"

    if codes:
        if (SCHEDULE_PATTERN.search(question)
                and not COMPARISON_PATTERN.search(question)
                and not HISTORY_PATTERN.search(question)
                and not re.search(r"\bsyllab(?:us|i)\b", question, re.IGNORECASE)):
            return "exact"

        if COMPARISON_PATTERN.search(question):
            return "comparison"

        if HISTORY_PATTERN.search(question):
            return "history"

        if AVAILABILITY_PATTERN.search(question):
            return "availability"

        if ENROLLMENT_PATTERN.search(question):
            return "exact"

        if EXACT_LOOKUP_PATTERN.search(question):
            return "exact"

        # A named collected course is answered from its record, not from a
        # semantic search that can rank other courses first. "Courses like
        # EE 559" still searches for similar courses.
        parsed = parse_course_question(question)
        if any(is_collected(code) for code in codes) and not parsed["similar"]:
            return "exact"

        return "course"

    if POLICY_PATTERN.search(question):
        return "policy"

    # "Which 500-level courses have no prerequisites?" filters the whole
    # semester; with a topic ("graduate courses on signal processing") the
    # filters narrow a semantic search instead.
    filters = catalog_filters(question)
    if filters is not None:
        return "course" if filters["topic"] else "catalog"

    if (
        COURSE_PATTERN.search(question)
        or SUBJECT_DISCOVERY_PATTERN.search(question)
    ):
        return "course"


def _course_evidence(
    course,
    requested_term,
    method="exact",
    institution_id=None,
):
    institution_id = resolve_institution_id(institution_id)

    if course.get("institution_id") != institution_id:
        raise ValueError("Course evidence institution mismatch.")

    status = get_term_collection_status(
        requested_term,
        institution_id=institution_id,
    )
    return {
        "retrieval_method": method,
        "course_code": course.get("course_code"),
        "title": course.get("title"),
        "term_code": str(course.get("term_code")),
        "requested_term": str(requested_term),
        "historical": str(course.get("term_code")) != str(requested_term),
        "requested_term_checked": (
            status["status"] == "collected"
        ),
        "description": course.get("description"),
        "prerequisites": course.get("prerequisites_display"),
        "corequisites": course.get("corequisites_display"),
        "units": course.get("units"),
        "restrictions": course.get("restrictions"),
        "recommended_preparation": course.get("recommended_preparation"),
        "source_url": course.get("source_url"),
        "prerequisite_verification": course.get("prerequisite_verification"),
        "sections": course.get("sections"),
        "collected_at": course.get("collected_at"),
        "institution_id": course["institution_id"],
        "document_type": "course",
        "document_id": course.get("document_id"),
    }


def _availability_evidence(
    code,
    term_code,
    institution_id=None,
):
    institution_id = resolve_institution_id(institution_id)

    status = get_term_collection_status(
        term_code,
        institution_id=institution_id,
    )

    checked = status["status"] == "collected"

    course = (
        lookup_course(
            code,
            term_code,
            institution_id=institution_id,
        )
        if checked else None
    )

    if course:
        result = _course_evidence(
            course,
            term_code,
            "availability",
            institution_id=institution_id,
        )

        result["availability_status"] = "listed"

        return result

    source_url = None

    if checked and institution_id == "usc":
        source_url = (
            f"https://classes.usc.edu/term/{term_code}/"
            "catalogue/school/ENGV/program/EE"
        )

    return {
        "institution_id": institution_id,
        "document_type": "course",
        "retrieval_method": "availability",
        "course_code": code,
        "term_code": str(term_code),
        "requested_term": str(term_code),
        "requested_term_checked": checked,
        "historical": False,
        "availability_status": (
            "not_listed" if checked else "term_not_collected"
        ),
        "source_url": source_url,
    }


def _history_evidence(
    code,
    term_code,
    institution_id=None,
):
    institution_id = resolve_institution_id(institution_id)

    offerings = find_course_offerings(
        code,
        max_term=term_code,
        institution_id=institution_id,
    )

    if not offerings:
        return []

    return [
        {
            **_course_evidence(
                course,
                term_code,
                "history",
                institution_id=institution_id,
            ),
            "available_terms": [
                item["term_code"] for item in offerings
            ],
        }
        for course in offerings
    ]


def _comparison_evidence(
    code,
    term_code,
    question,
    institution_id=None,
):
    institution_id = resolve_institution_id(institution_id)
    terms = resolve_terms(question)

    if len(terms) != 2:
        return [{
            "institution_id": institution_id,
            "document_type": "course",
            "retrieval_method": "comparison",
            "course_code": code,
            "comparison_status": "terms_required",
            "message": "Please specify two semesters to compare.",
        }]

    results = []

    for selected_term in terms:
        course = lookup_course(
            code,
            selected_term,
            institution_id=institution_id,
        )

        if course:
            results.append(
                _course_evidence(
                    course,
                    selected_term,
                    "comparison",
                    institution_id=institution_id,
                )
            )
        else:
            status = get_term_collection_status(
                selected_term,
                institution_id=institution_id,
            )

            results.append({
                "institution_id": institution_id,
                "document_type": "course",
                "retrieval_method": "comparison",
                "course_code": code,
                "term_code": selected_term,
                "requested_term": selected_term,
                "comparison_status": "missing",
                "requested_term_checked": (
                    status["status"] == "collected"
                ),
            })

    return results


def _requirement_codes(rule):
    if isinstance(rule, dict):
        found = set(rule.get("courses") or [])
        for group in rule.get("groups") or []:
            found |= _requirement_codes(group)
        return found
    return set()


def _dependent_evidence(code, term_code, limit=15, institution_id=None):
    """Courses in a semester that list code as a prerequisite or corequisite."""
    institution_id = resolve_institution_id(institution_id)
    results = []
    for course in list_courses(term_code, institution_id=institution_id):
        for kind, key in (("prerequisite", "prerequisites_display"),
                          ("corequisite", "corequisites_display")):
            if code in _requirement_codes(course.get(key)):
                results.append({**_course_evidence(course, term_code, institution_id=institution_id),
                                "role": "dependent", "required_course": code,
                                "requirement_kind": kind})
                break
    if not results:
        # Keep the asked-about course so the answer can say none were found.
        course = lookup_course(code, term_code, institution_id=institution_id)
        if course is not None:
            results.append({**_course_evidence(course, term_code, institution_id=institution_id),
                            "role": "target", "required_course": code})
    return results[:limit]


def prioritize_course_codes(question):
    """Order mentioned courses by likely question target."""

    codes = extract_course_codes(question)

    if len(codes) <= 1:
        return codes

    patterns = [
        r"\b(?:for|of|about)\s+([A-Z]{2,5})[\s-]*(\d{3}[A-Z]?)\b",
        r"\b(?:take|enroll in|taking)\s+([A-Z]{2,5})[\s-]*(\d{3}[A-Z]?)\b",
    ]

    for pattern in patterns:
        matches = re.findall(
            pattern,
            question,
            re.IGNORECASE
        )

        if matches:
            prefix, number = matches[-1]
            target = f"{prefix.upper()} {number.upper()}"

            if target in codes:
                return [target] + [
                    code for code in codes
                    if code != target
                ]

    return codes


def retrieve_for_advisor(
    question,
    term_code=None,
    top_k=5,
    institution_id=None,
):
    """Return raw retrieved evidence with route and term provenance.

    Historical fallback is only used when exact current-term lookup fails.
    It never treats a historical listing as confirmation of current offering.
    Missing current-term datasets are explicitly marked as not checked.
    """
    if top_k < 1:
        return []
    institution_id = resolve_institution_id(institution_id)
    term_code = str(term_code or get_default_term(institution_id))
    method = choose_retrieval_method(question)

    if method == "historical_catalog":
        requested = extract_semester(question)

        path = COURSES_DIR / f"ee_{requested}.json"

        data = load_institution_document(
            path,
            institution_id=institution_id,
        )

        if data is None:
            return [{
                "institution_id": institution_id,
                "document_type": "course_catalog",
                "retrieval_method": "historical_catalog",
                "term_code": requested,
                "status": "term_not_collected",
                "course_count": None,
                "message": (
                    f"Course records for term {requested} "
                    "have not been collected. "
                    "This does not establish which courses "
                    "the institution offered that semester."
                ),
            }]

        source_url = None

        if institution_id == "usc":
            source_url = (
                f"https://classes.usc.edu/term/{requested}/"
                "catalogue/school/ENGV/program/EE"
            )

        return [{
            "institution_id": data["institution_id"],
            "document_type": "course_catalog",
            "retrieval_method": "historical_catalog",
            "term_code": requested,
            "status": "collected",
            "course_count": len(data.get("courses", [])),
            "courses": [
                {
                    "course_code": c.get("course_code"),
                    "title": c.get("title"),
                }
                for c in data.get("courses", [])
            ],
            "source_url": source_url,
        }]


    codes = extract_course_codes(question)

    # Explicit syllabus questions use imported course documents.
    grading_policy = bool(
        GRADING_POLICY_PATTERN.search(question) and not asks_schedule(question)
    )
    if (
        len(codes) == 1
        and (
            grading_policy
            or
            re.search(
                r"\bsyllab(?:us|i)\b",
                question,
                re.IGNORECASE,
            )
            or (
                SYLLABUS_CONTENT_PATTERN.search(question)
                and not asks_schedule(question)
                and find_syllabus_term(
                    codes[0],
                    institution_id=institution_id,
                ) is not None
            )
        )

        and method not in (
            "availability",
            "history",
            "comparison",
            "historical_catalog",
        )

    ):
        explicit_term = extract_semester(question)

        selected_term = find_syllabus_term(
            codes[0],
            requested_term=explicit_term,
            max_term=term_code,
            institution_id=institution_id,
        )

        if selected_term is None:
            if explicit_term is not None or grading_policy:
                from rag.syllabus_lookup import syllabus_availability

                requested = explicit_term or term_code
                availability = syllabus_availability(
                    codes[0],
                    requested,
                    institution_id=institution_id,
                )

                return [{
                    "retrieval_method": "syllabus_unavailable",
                    "source_type": "syllabus",
                    "course_code": codes[0],
                    "term_code": requested,
                    "requested_term": requested,
                    "available_terms": availability["available_terms"],
                    "historical": False,
                    "institution_id": institution_id,
                    "document_type": "syllabus",
                }]

            return []

        grading = lookup_grading_fact(
            question,
            codes[0],
            selected_term,
            institution_id=institution_id,
        )
        if grading is not None:
            return [{
                **grading,
                "retrieval_method": "hybrid",
                "requested_term": explicit_term or term_code,
                "historical": selected_term != (explicit_term or term_code),
            }]


        from rag.retrieve import retrieve
        from rag.syllabus_reranker import rerank_syllabus

        candidates = retrieve(
            question,
            top_k=max(top_k * 3, 15),
            category="course",
            term_code=selected_term,
            source_type="syllabus",
            course_codes=codes,
            institution_id=institution_id,
        )

        results = rerank_syllabus(
            question,
            candidates,
            top_k=top_k,
        )


        return [
            {
                **result,
                "retrieval_method": "hybrid",
                "requested_term": explicit_term or term_code,
                "historical": (
                    selected_term != (explicit_term or term_code)
                ),
            }
            for result in results
        ]

    if method == "availability":
        # "Is EE 510 offered in Fall 2026 or Spring 2027?" checks each semester.
        terms = resolve_terms(question)
        terms = terms if len(terms) > 1 else [term_code]
        return [
            _availability_evidence(
                code,
                term,
                institution_id=institution_id,
            )
            for code in codes
            for term in terms
        ][:top_k]

    if method == "history":
        results = []

        for code in codes:
            results.extend(
                _history_evidence(code, term_code, institution_id=institution_id,)
            )

        return results[:top_k]

    if method == "frequency":
        # The newest record carries every collected offering in available_terms.
        return [
            evidence for code in codes
            for evidence in _history_evidence(code, term_code, institution_id=institution_id)[:1]
        ]

    if method == "compare_courses":
        results = []
        for code in codes[:4]:
            course = lookup_course(code, term_code, institution_id=institution_id) or lookup_course_history(code, term_code, institution_id=institution_id)
            if course is not None:
                results.append({**_course_evidence(course, term_code, institution_id=institution_id), "role": "compared"})
        return results

    if method == "reverse_prerequisites":
        return _dependent_evidence(codes[0], term_code, institution_id=institution_id)

    if method == "catalog":
        filters = catalog_filters(question)
        results = []
        for course in list_courses(term_code, institution_id=institution_id):
            matched, sections = course_matches(course, filters)
            if matched:
                results.append({**_course_evidence(course, term_code, institution_id=institution_id), "role": "catalog_match",
                                "matched_sections": [s.get("section_id") for s in sections]})
        return results


    # Compare syllabus-specific information across courses.
    if (
        method == "comparison"
        and len(codes) >= 2
        and SYLLABUS_CONTENT_PATTERN.search(question)
    ):
        from rag.retrieve import retrieve
        from rag.syllabus_reranker import rerank_syllabus

        explicit_term = extract_semester(question)
        results = []

        for code in codes:
            selected_term = find_syllabus_term(
                code,
                requested_term=explicit_term,
                max_term=term_code,
                institution_id=institution_id,
            )

            if selected_term is None:
                from rag.syllabus_lookup import syllabus_availability

                availability = syllabus_availability(
                    code,
                    explicit_term or term_code,
                    institution_id=institution_id,
                )

                results.append({
                    "retrieval_method": "syllabus_unavailable",
                    "source_type": "syllabus",
                    "course_code": code,
                    "term_code": explicit_term or term_code,
                    "requested_term": explicit_term or term_code,
                    "available_terms": availability["available_terms"],
                    "historical": False,
                    "institution_id": institution_id,
                    "document_type": "syllabus",
                })
                continue

            candidates = retrieve(
                question,
                top_k=15,
                category="course",
                term_code=selected_term,
                source_type="syllabus",
                course_codes=[code],
                institution_id=institution_id,
            )

            ranked = rerank_syllabus(
                question,
                candidates,
                top_k=5,
            )

            if re.search(
                r"\b(grading|grades?|grade policies|grading policies)\b",
                question,
                re.IGNORECASE,
            ):
                ranked = [
                    doc for doc in ranked
                    if str(doc.get("syllabus_section", "")).lower()
                    in ("grading", "grading policies")
                ]

            ranked = ranked[:3]

            for doc in ranked:
                results.append({
                    **doc,
                    "retrieval_method": "hybrid",
                    "requested_term": explicit_term or term_code,
                    "historical": (
                        selected_term != (explicit_term or term_code)
                    ),
                })

        return results

    if method == "comparison":
        results = []

        for code in codes:
            results.extend(
                _comparison_evidence(code, term_code, question, institution_id=institution_id,)
            )

        return results[:top_k]

    if method == "exact":
        results = []
        for code in prioritize_course_codes(question):
            course = lookup_course(
                code,
                term_code,
                institution_id=institution_id,
            )

            if course is None:
                course = lookup_course_history(
                    code,
                    term_code,
                    institution_id=institution_id,
                )
            if course is None:
                continue
            results.append({
                "retrieval_method": "exact",
                "course_code": course.get("course_code", code),
                "title": course.get("title"),
                "term_code": course.get("term_code"),
                "requested_term": term_code,
                "historical": course.get("term_code") != term_code,
                "requested_term_checked": course.get("requested_term_checked", True),
                "description": course.get("description"),
                "prerequisites": course.get("prerequisites_display"),
                "corequisites": course.get("corequisites_display"),
                "units": course.get("units"),
                "restrictions": course.get("restrictions"),
                "recommended_preparation": course.get("recommended_preparation"),
                "source_url": course.get("source_url"),
                "prerequisite_verification": course.get("prerequisite_verification"),
                "sections": course.get("sections"),
                "collected_at": course.get("collected_at"),
                "institution_id": course.get("institution_id"),
                "document_type": course.get("document_type"),
                "document_id": course.get("document_id"),
            })
            if len(results) >= top_k:
                break
        return results


    # Semantic course discovery uses the separate BGE index.
    if method == "course":
        from rag.discovery_retrieve import retrieve_discovery

        filters = catalog_filters(question)
        results = retrieve_discovery(
            question,
            term_code=term_code,
            top_k=top_k * 8 if filters else top_k,
            institution_id=institution_id,
        )
        if filters:
            # "Graduate courses on X": keep only search results that pass the filters.
            kept = []
            for result in results:
                record = lookup_course(result.get("course_code", ""), term_code, institution_id=institution_id)
                if record is not None and course_matches(record, filters)[0]:
                    kept.append(result)
            results = kept[:top_k]

        enriched = []
        for result in results:
            record = lookup_course(
                result.get("course_code", ""),
                term_code,
                institution_id=institution_id,
            )
            item = {
                **result,
                "retrieval_method": "semantic_bge",
                "requested_term": term_code,
                "historical": False,
                "requested_term_checked": True,
                "source_url": result.get("url"),
            }
            if record is not None:
                # Catalog attributes are only attached to an exact-term record.
                # Do not infer prerequisite eligibility from semantic similarity.
                item["catalog_record"] = _course_evidence(
                    record,
                    term_code,
                    institution_id=institution_id,
                )
            enriched.append(item)
        return enriched

    # Other retrieval routes continue using MiniLM + BM25.
    # Keep imports lazy so exact lookups do not load embeddings.
    from rag.retrieve import retrieve

    if method == "policy":
        from rag.policy_reranker import rerank_policies

        candidates = retrieve(
            question,
            top_k=max(40, top_k * 8),
            term_code=term_code,
            exclude_category="course",
            institution_id=institution_id,
        )

        results = rerank_policies(
            question,
            candidates,
            top_k=top_k,
        )

        from rag.policy_context import expand_policy_context
        from rag.retrieve import documents

        results = expand_policy_context(
            question,
            results,
            documents,
            max_chunks=max(top_k, 8),
            max_words=1400,
            radius=1,
        )

    else:
        results = retrieve(
            question,
            top_k=top_k,
            term_code=term_code,
            institution_id=institution_id,
        )

    return [
        {
            "retrieval_method": "hybrid",
            **result,
        }
        for result in results
    ]
