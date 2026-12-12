"""Write verified prerequisite and corequisite rules for collected terms.

    py -m ingestion.verify_requirements            # every collected term
    py -m ingestion.verify_requirements 20271      # one term

Each rule is converted from the raw USC requisite groups with the site's
own display logic (see ingestion/requisite_rules.py). Hand-verified entries
already in data/verified_requirements/ are kept, and the script stops if a
converted rule disagrees with one of them.
"""

import json
import sys
from pathlib import Path

from ingestion.requisite_rules import render_usc, rule_from_usc

ROOT = Path(__file__).resolve().parents[1]
COURSES_DIR = ROOT / "data" / "courses"
VERIFIED_DIR = ROOT / "data" / "verified_requirements"
SOURCE = "usc_requisite_display_logic"


def verify_term(term_code):
    courses = json.loads((COURSES_DIR / f"ee_{term_code}.json").read_text(encoding="utf-8"))
    path = VERIFIED_DIR / f"ee_{term_code}.json"
    existing = (json.loads(path.read_text(encoding="utf-8")).get("courses", {})
                if path.is_file() else {})
    # A course whose listing shows no requisites is recorded as "none listed"
    # ([]), so answers can say the listing shows none instead of "unknown".
    entries, skipped = {}, []

    for course in courses.get("courses", []):
        code = course.get("course_code")
        raw_pre, raw_co = course.get("prerequisites"), course.get("corequisites")
        if not code:
            continue
        pre, co = rule_from_usc(raw_pre), rule_from_usc(raw_co)
        if pre is None or co is None:
            skipped.append(code)
            continue
        url = f"https://classes.usc.edu/term/{term_code}/course/{code.replace(' ', '')}"
        entry = {
            "prerequisites_display": pre,
            "verification_status": "verified",
            "verification_source": SOURCE,
            "source_url": url,
            "source_text": f"Prerequisites: {render_usc(raw_pre)}" if raw_pre else None,
        }
        if raw_co:
            entry["corequisites_display"] = co
            entry["corequisite_text"] = f"Corequisites: {render_usc(raw_co)}"

        hand = existing.get(code)
        if hand and hand.get("verification_source") != SOURCE:
            if hand["prerequisites_display"] != pre:
                raise SystemExit(f"{term_code} {code}: converted rule {pre} disagrees with the "
                                 f"hand-verified rule {hand['prerequisites_display']}")
            entry = {**entry, **hand}
        entries[code] = entry

    VERIFIED_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"term_code": str(term_code), "courses": entries},
                               indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(entries), skipped


def main(argv):
    terms = argv or sorted(p.stem[3:] for p in COURSES_DIR.glob("ee_*.json"))
    for term in terms:
        count, skipped = verify_term(term)
        note = f"; left unverified: {', '.join(skipped)}" if skipped else ""
        print(f"{term}: {count} courses verified{note}")


if __name__ == "__main__":
    main(sys.argv[1:])
