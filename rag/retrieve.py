
import json
import re
from pathlib import Path
import os

from config.institution_config import load_institution_config
import faiss
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / "indexes"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

print("Loading retrieval models...")

model = SentenceTransformer(MODEL_NAME)


CURRENT_FILE = INDEX_DIR / "current.json"

manifest = json.loads(
    CURRENT_FILE.read_text(encoding="utf-8")
)

version_id = manifest["version"]

# Reject unexpected paths in the manifest
if (
    not isinstance(version_id, str)
    or not version_id
    or "/" in version_id
    or "\\" in version_id
    or version_id in (".", "..")
):
    raise ValueError("Invalid index version identifier")

version_dir = INDEX_DIR / "versions" / version_id

index = faiss.read_index(
    str(version_dir / "faiss.index")
)

documents = json.loads(
    (version_dir / "chunks.json").read_text(
        encoding="utf-8"
    )
)

if index.ntotal != len(documents):
    raise RuntimeError(
        "Active FAISS index does not match its metadata"
    )

if manifest.get("embedding_model") != MODEL_NAME:
    raise RuntimeError(
        "Embedding model does not match active index"
    )

print(f"Loaded index version: {version_id}")



def tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())


tokenized_corpus = [
    tokenize(doc["text"])
    for doc in documents
]

bm25 = BM25Okapi(tokenized_corpus)


def retrieve(
    question,
    top_k=5,
    category=None,
    term_code=None,
    exclude_category=None,
    source_type=None,
    course_codes=None,
    institution_id=None,
):
    """Hybrid retrieval restricted to an institution and eligible documents."""

    if top_k <= 0:
        return []

    if institution_id is None:
        institution_id = os.getenv(
            "ADVISOR_INSTITUTION_ID",
            "usc",
        )

    config = load_institution_config(institution_id)
    institution_id = config["institution_id"]

    def eligible(doc):
        if doc.get("institution_id") != institution_id:
            return False

        if (
            source_type is not None
            and doc.get("source_type") != source_type
        ):
            return False

        if (
            course_codes is not None
            and doc.get("course_code") not in course_codes
        ):
            return False

        if (
            exclude_category is not None
            and doc.get("category") == exclude_category
        ):
            return False

        if category is not None:
            if category == "course":
                if doc.get("category") != "course":
                    return False
            elif doc.get("category") not in (category, "shared"):
                return False

        if term_code is not None:
            if doc.get("category") == "course":
                if str(doc.get("term_code")) != str(term_code):
                    return False

        return True

    eligible_indices = [
        idx
        for idx, doc in enumerate(documents)
        if eligible(doc)
    ]

    if not eligible_indices:
        return []

    query_vector = model.encode(
        [question],
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).astype(np.float32)

    _, faiss_indices = index.search(
        query_vector,
        len(documents),
    )

    bm25_scores = bm25.get_scores(
        tokenize(question)
    )

    eligible_set = set(eligible_indices)

    semantic_ranking = [
        int(idx)
        for idx in faiss_indices[0]
        if int(idx) in eligible_set
    ]

    keyword_ranking = sorted(
        eligible_indices,
        key=lambda idx: (-bm25_scores[idx], idx),
    )

    rrf_scores = {}

    for ranking in (semantic_ranking, keyword_ranking):
        for rank, idx in enumerate(ranking, start=1):
            rrf_scores[idx] = (
                rrf_scores.get(idx, 0.0)
                + 1.0 / (60 + rank)
            )

    ranked = sorted(
        rrf_scores.items(),
        key=lambda item: (-item[1], item[0]),
    )

    return [
        {
            **documents[idx],
            "score": float(score),
        }
        for idx, score in ranked[:top_k]
    ]


if __name__ == "__main__":
    question = input(
        "Ask a USC academic question: "
    )

    results = retrieve(
        question,
        top_k=5,
        category="course",
        term_code="20271"
    )

    for i, result in enumerate(results, start=1):
        print(f"\n{'=' * 50}")
        print(f"RESULT {i}")
        print(f"Title: {result['title']}")
        print(f"Category: {result['category']}")
        print(f"RRF Score: {result['score']:.4f}")
        print(f"Source: {result['url']}")
        print(f"\nText:\n{result['text'][:700]}")
