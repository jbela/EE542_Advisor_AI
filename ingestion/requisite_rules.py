"""Convert USC Schedule of Classes requisites into evaluable rules.

The raw API data is a list of groups:
    [{"requiredCourses": k, "courseOptions": [{"courseSpace": "EE 503",
                                               "ands": [...]}, ...]}, ...]

classes.usc.edu renders it with its `courseRequisite` display pipe
(lazy chunk 612 of the site's Angular app, read 2026-12-07):

    groups are joined with " and "
    a group with one option shows that option
    a group with several options shows "k from (A or B)", or "(A and B)"
        when k equals the number of options
    an option with "ands" shows "(X and Y)": all of those courses

So the rule is fully determined by the data: all groups are required; a
group is satisfied by k of its options; an option needs all its courses.
render_usc() reproduces the site's text so a converted rule can be checked
against what students see. Anything outside that shape returns None and
stays unverified.
"""

import re

CODE = re.compile(r"^[A-Z]{2,5} \d{3}[A-Z]?$")


def _code(option):
    code = option.get("courseSpace") if isinstance(option, dict) else None
    if not isinstance(code, str):
        return None
    code = " ".join(code.split()).upper()
    return code if CODE.match(code) else None


def _option(option):
    """An option's rule: one course, or all of course + ands."""
    first = _code(option)
    if first is None:
        return None
    ands = option.get("ands") or []
    if not isinstance(ands, list):
        return None
    rest = [_code(extra) for extra in ands]
    if any(code is None for code in rest):
        return None
    codes = [first, *rest]
    if len(set(codes)) != len(codes):
        return None
    if len(codes) == 1:
        return {"operator": "SINGLE", "courses": codes}
    return {"operator": "AND", "courses": codes}


def _group(group):
    if not isinstance(group, dict):
        return None
    options = group.get("courseOptions")
    required = group.get("requiredCourses")
    if not isinstance(options, list) or not options:
        return None
    if type(required) is not int or not 1 <= required <= len(options):
        return None
    rules = [_option(option) for option in options]
    if any(rule is None for rule in rules):
        return None
    if len(rules) == 1:
        return rules[0]
    if required == len(rules):
        operator = "AND"
    else:
        operator = "OR"
    if all(rule["operator"] == "SINGLE" for rule in rules):
        rule = {"operator": operator, "courses": [r["courses"][0] for r in rules]}
    else:
        rule = {"operator": operator, "groups": rules}
    if operator == "OR":
        rule["required_courses"] = required
    return rule


def rule_from_usc(groups):
    """The evaluable rule for raw USC requisite groups.

    Returns [] for no requisites, a rule dict, or None if the data has a
    shape the site's display logic doesn't define.
    """
    if groups is None or groups == []:
        return []
    if not isinstance(groups, list):
        return None
    rules = [_group(group) for group in groups]
    if any(rule is None for rule in rules):
        return None
    if len(rules) == 1:
        return rules[0]
    if all(rule["operator"] == "SINGLE" for rule in rules):
        return {"operator": "AND", "courses": [r["courses"][0] for r in rules]}
    return {"operator": "AND", "groups": rules}


def render_usc(groups):
    """The requisite text classes.usc.edu shows, without its links."""
    text = ""
    for index, group in enumerate(groups or []):
        options = group.get("courseOptions")
        if not options:
            continue
        prefix = ""
        if len(options) > 1:
            prefix = f"{group['requiredCourses']} from ("
        parts = []
        for option in options:
            shown = option.get("courseSpace") or ""
            if option.get("ands"):
                shown = "(" + shown + " and " + " and ".join(
                    extra.get("courseSpace") or "" for extra in option["ands"]) + ")"
            parts.append(shown)
        body = " or ".join(parts)
        if len(options) > 1:
            body += ")"
        if index < len(groups) - 1:
            body += " and "
        if len(options) > 1 and len(options) == group["requiredCourses"]:
            text += "(" + body.replace("or", "and")
        else:
            text += prefix + body
    return text
