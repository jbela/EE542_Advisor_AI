"""Experimental lexical query expansion."""

import re
from nltk.corpus import wordnet


def expand_query(question, max_expansions=3):
    words = re.findall(r"[a-zA-Z]+", question.lower())

    stopwords = {
        "i", "want", "to", "the", "a", "an", "where",
        "which", "what", "how", "can", "do", "in",
        "for", "with", "and", "or", "of", "is",
        "are", "that", "teach", "study", "learn"
    }

    expansions = [question]
    seen = {question.lower()}

    for word in words:
        if word in stopwords or len(word) < 5:
            continue

        for synset in wordnet.synsets(word):
            for lemma in synset.lemmas():
                synonym = lemma.name().replace("_", " ")

                if synonym.lower() == word:
                    continue

                expanded = re.sub(
                    rf"\b{re.escape(word)}\b",
                    synonym,
                    question,
                    flags=re.IGNORECASE
                )

                if expanded.lower() not in seen:
                    expansions.append(expanded)
                    seen.add(expanded.lower())

                if len(expansions) >= max_expansions + 1:
                    return expansions

    return expansions
