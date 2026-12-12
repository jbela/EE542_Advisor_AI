
"""Remove overlapping text from consecutive policy passages."""

import re
from collections import defaultdict


def overlap_words(first, second):
    a = first.split()
    b = second.split()

    for size in range(min(len(a), len(b)), 0, -1):
        if a[-size:] == b[:size]:
            return size

    return 0


def compress_policy_context(docs):
    """Merge consecutive policy chunks without losing source provenance."""

    groups = defaultdict(list)
    output = []

    for position, doc in enumerate(docs):
        match = re.fullmatch(
            r"(.+)_(\d+)",
            str(doc.get("id") or ""),
        )

        if (
            doc.get("document_type") != "policy"
            or not doc.get("institution_id")
            or not doc.get("document_id")
            or not doc.get("url")
            or not match
        ):
            output.append((position, dict(doc)))
            continue

        key = (
            doc["institution_id"],
            doc["document_id"],
            doc["url"],
            doc.get("academic_level"),
            match.group(1),
        )

        groups[key].append(
            (int(match.group(2)), position, doc)
        )

    for group in groups.values():
        group.sort(key=lambda item: item[0])

        merged = None
        previous_number = None
        first_position = None

        for number, position, doc in group:
            overlap = 0

            if (
                merged is not None
                and number == previous_number + 1
            ):
                overlap = overlap_words(
                    merged["text"],
                    doc["text"],
                )

            if overlap:
                remaining = doc["text"].split()[overlap:]

                if remaining:
                    merged["text"] += " " + " ".join(remaining)

                merged["original_chunk_ids"].append(doc["id"])

                first_position = min(
                    first_position,
                    position,
                )

            else:
                if merged is not None:
                    output.append(
                        (first_position, merged)
                    )

                merged = {
                    **doc,
                    "original_chunk_ids": [doc["id"]],
                }

                first_position = position

            previous_number = number

        if merged is not None:
            output.append((first_position, merged))

    output.sort(key=lambda item: item[0])

    return [doc for _, doc in output]