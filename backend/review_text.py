"""Remove repeated advisor referral notes from review context."""

import re


ADVISOR_REFERRAL = re.compile(
    r"(?m)^[ \t]*\*\*Ask an advisor to confirm:\*\*[ \t]*\r?\n"
    r"(?:[ \t]*\r?\n)*"
    r"(?:[ \t]*-[ \t]+[^\r\n]*(?:\r?\n|$)(?:[ \t]*\r?\n)*)+"
)


def clean_review_text(text):
    return ADVISOR_REFERRAL.sub("", text or "").strip()