"""Validate topical relevance using catalog-supported terminology."""

import re


STOPWORDS = set("""
which what where when how can could would do does did
is are the a an i me my we to for of in on with about
and or class classes course courses interested interest
learn study cover covers explore explores teach teaches
related recommend recommendations some available best
should take there their them they need prerequisite
prerequisites prereq prereqs requirements required
graduate undergraduate postgraduate master masters
bachelor bachelors doctoral student students level
spring summer fall winter semester term university
engineering phd next current non please
""".split())


TOPIC_ALIASES = {
    "computer vision": (
        "computer vision",
        "image processing",
        "image enhancement",
        "image recognition",
        "image segmentation",
        "object detection",
        "edge detection",
        "texture analysis",
        "convolutional neural networks",
        "convolutional and recurrent neural networks",
        "convolutional networks",
        "visual recognition",
        "image classification",
        "image analysis",
        "image filtering",
        "image restoration",
        "image sampling",
    ),
    "machine learning": (
        "machine learning",
        "deep learning",
        "supervised learning",
        "unsupervised learning",
        "reinforcement learning",
        "neural networks",
        "learning algorithms",
        "ml accelerators",
    ),
    "computer networks": (
        "computer network",
        "computer networks",
        "wireless network",
        "wireless networks",
        "wireless networking",
        "data networks",
        "network protocols",
        "network processor",
        "network testbed",
        "network architecture",
        "network security",
        "computer networking",
        "packet switching",
        "routing protocols",
    ),
    "signal processing": (
        "signal processing",
        "digital signals",
        "signal analysis",
        "speech recognition",
        "speech processing",
        "audio processing",
        "image processing",
        "echo cancellation",
        "spectral analysis",
        "digital filters",
    ),
}


def normalize_text(text):
    text = str(text or "").lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def contains_phrase(text, phrase):
    return bool(re.search(
        r"\b" + re.escape(phrase) + r"\b",
        text,
    ))


def course_terms(question):
    words = re.findall(
        r"[a-z]{3,}",
        question.lower(),
    )

    return {
        word for word in words
        if word not in STOPWORDS
    }


def topic_relevance(question, title, description):
    query = normalize_text(question)
    title = normalize_text(title)
    description = normalize_text(description)

    if not description:
        return 0

    content = f"{title} {description}"

    topics = [
        topic
        for topic in TOPIC_ALIASES
        if contains_phrase(query, topic)
    ]

    if topics:
        score = 0

        for topic in topics:
            if contains_phrase(title, topic):
                score += 5

            if contains_phrase(description, topic):
                score += 4

            for alias in TOPIC_ALIASES[topic]:
                if alias == topic:
                    continue

                if contains_phrase(content, alias):
                    score += 2

        return score

    terms = course_terms(question)

    if not terms:
        return 0

    matched = {
        term for term in terms
        if contains_phrase(content, term)
    }

    minimum = min(2, len(terms))

    if len(matched) < minimum:
        return 0

    return len(matched)
