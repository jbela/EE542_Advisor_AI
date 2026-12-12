"""Expand policy evidence with neighboring source passages."""

import re

from rag.policy_reranker import (
    detect_policy_intent,
    passage_bonus,
)


def expand_policy_context(
    question,
    results,
    documents,
    max_chunks=8,
    max_words=1400,
    radius=1,
):
    """Recover nearby policy context within a bounded evidence budget."""

    if max_chunks <= 0 or max_words <= 0:
        return []

    intent = detect_policy_intent(question)

    lookup = {
        (
            doc.get("institution_id"),
            doc.get("document_id"),
            doc.get("chunk_id"),
        ): doc
        for doc in documents
        if doc.get("document_type") == "policy"
        and doc.get("institution_id")
        and doc.get("document_id")
        and doc.get("chunk_id")
    }

    selected = []
    seen = set()
    word_count = 0

    def add_document(doc):
        nonlocal word_count

        key = (
            doc.get("institution_id"),
            doc.get("document_id"),
            doc.get("chunk_id"),
        )

        if key in seen:
            return False

        words = len(doc.get("text", "").split())

        if (
            len(selected) >= max_chunks
            or word_count + words > max_words
        ):
            return False

        selected.append(dict(doc))
        seen.add(key)
        word_count += words

        return True

    anchors = []

    for result in results:
        if add_document(result):
            anchors.append(result)

    neighbors = {}

    for position, result in enumerate(anchors):
        if result.get("document_type") != "policy":
            continue

        institution_id = result.get("institution_id")
        document_id = result.get("document_id")
        chunk_id = result.get("chunk_id", "")

        if not institution_id or not document_id:
            continue

        match = re.fullmatch(r"(.+)_(\d+)", chunk_id)

        if not match:
            continue

        prefix = match.group(1)
        number = int(match.group(2))

        for offset in range(-radius, radius + 1):
            if offset == 0 or number + offset < 0:
                continue

            neighbor_id = f"{prefix}_{number + offset}"

            key = (
                institution_id,
                document_id,
                neighbor_id,
            )

            neighbor = lookup.get(key)

            if neighbor is None or key in seen:
                continue

            if (
                neighbor.get("academic_level")
                != result.get("academic_level")
            ):
                continue

            relevance = passage_bonus(
                question,
                neighbor.get("text", ""),
                intent,
            )

            if relevance <= 0:
                continue

            priority = (
                relevance
                + 0.005 / (position + 1)
                - 0.001 * abs(offset)
            )

            previous = neighbors.get(key)

            if previous is None or priority > previous[0]:
                neighbors[key] = (
                    priority,
                    {
                        **neighbor,
                        "context_expansion": True,
                        "parent_chunk_id": chunk_id,
                        "context_score": priority,
                        "rerank_intent": intent,
                    },
                )

    ranked_neighbors = sorted(
        neighbors.values(),
        key=lambda item: item[0],
        reverse=True,
    )

    for _, neighbor in ranked_neighbors:
        add_document(neighbor)

    return selected
