"""Finalize citation numbering while preserving source provenance."""

from backend.answer_quality import (
    CITATION,
    CITATION_GROUP,
    is_citable,
    normalize_citation_groups,
)


def finalize_citations(answer, docs, invalid_citations=None):
    """Keep cited sources in order of first appearance.

    Leave answers unchanged when citations are missing,
    malformed, or invalid.
    """

    if invalid_citations:
        return answer, docs

    normalized = normalize_citation_groups(answer)

    if CITATION_GROUP.search(normalized):
        return answer, docs

    cited = [
        int(match.group(1))
        for match in CITATION.finditer(normalized)
    ]

    if not cited:
        return answer, docs

    for number in cited:
        if not 1 <= number <= len(docs):
            return answer, docs

        if not is_citable(docs[number - 1]):
            return answer, docs

    ordered = list(dict.fromkeys(cited))

    mapping = {
        old: new
        for new, old in enumerate(ordered, start=1)
    }

    cleaned = CITATION.sub(
        lambda match: f"[{mapping[int(match.group(1))]}]",
        normalized,
    )

    sources = [
        docs[number - 1]
        for number in ordered
    ]

    return cleaned, sources
