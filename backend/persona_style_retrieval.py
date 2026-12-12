"""Retrieve relevant advisor communication examples."""

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STYLE_FILE = ROOT / "config" / "advisor_style_examples.json"


def tokenize(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def load_style_examples():
    return json.loads(
        STYLE_FILE.read_text(encoding="utf-8")
    )


def retrieve_style(
    advisor_id,
    context,
    question,
    recent_answers=None,
):
    """Retrieve a relevant style example, or use the default behavior."""

    question_tokens = tokenize(question)
    recent_answers = recent_answers or []

    candidates = []

    try:
        examples = load_style_examples()
    except (OSError, ValueError):
        return None

    if not isinstance(examples, list):
        return None

    for example in examples:
        if not isinstance(example, dict):
            continue

        if not all(
            isinstance(example.get(field), str)
            and example[field].strip()
            for field in ("advisor_id", "context", "opener", "closer")
        ):
            continue

        topics = example.get("topics")

        if not isinstance(topics, list) or not all(
            isinstance(topic, str) for topic in topics
        ):
            continue
        if example["advisor_id"] != advisor_id:
            continue

        if example["context"] != context:
            continue

        topics = tokenize(" ".join(example["topics"]))
        overlap = len(question_tokens & topics)

        if overlap == 0:
            continue

        repeated = any(
            example["opener"] in answer
            or example["closer"] in answer
            for answer in recent_answers
        )

        if repeated:
            continue

        candidates.append((overlap, example))

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: item[0],
        reverse=True,
    )

    selected = candidates[0][1]

    return {
        "openers": (selected["opener"],),
        "closers": (selected["closer"],),
    }
