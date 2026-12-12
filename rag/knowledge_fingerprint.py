import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"
COURSES_DIR = ROOT / "data" / "courses"
VERIFIED_DIR = ROOT / "data" / "verified_requirements"
SYLLABI_DIR = ROOT / "data" / "processed" / "syllabi"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# Increase this when changing chunking or indexed text formatting.
INDEX_SCHEMA_VERSION = "4"


def hash_json(value):
    serialized = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def calculate_fingerprint(
    raw_dir=None,
    courses_dir=None
):
    """Fingerprint the academic inputs used by the RAG index."""

    raw_dir = Path(raw_dir) if raw_dir is not None else RAW_DIR
    courses_dir = (
        Path(courses_dir)
        if courses_dir is not None
        else COURSES_DIR
    )

    sources = []

    for path in sorted(raw_dir.glob("*.json")):
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        sources.append({
            "type": "policy",
            "file": path.name,
            "id": data["id"],
            "institution_id": data.get("institution_id"),
            "title": data.get("title"),
            "url": data.get("url"),
            "category": data.get("category"),
            "academic_level": data.get("academic_level"),
            "department": data.get("department"),
            "catalogue_year": data.get("catalogue_year"),
            "degree_program": data.get("degree_program"),
            "effective_date": data.get("effective_date"),
            "published_date": data.get("published_date"),
            "content_hash": hash_json(data["text"]),
        })

    for path in sorted(courses_dir.glob("ee_*.json")):
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        # Recompute to avoid trusting a stale stored hash.
        from ingestion.collect_courses import (
            calculate_academic_hash
        )


        sources.append({
            "type": "course",
            "file": path.name,
            "institution_id": data.get("institution_id"),
            "term_code": str(data["term_code"]),
            "school": data.get("school"),
            "program": data.get("program"),
            "source_url": data.get("source_url"),
            "academic_hash": calculate_academic_hash(
                data["courses"]
            ),
        })


    for path in sorted(VERIFIED_DIR.glob("*.json")):
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        sources.append({
            "type": "verified_requirements",
            "file": path.name,
            "content_hash": hash_json(data)
        })

    for path in sorted(SYLLABI_DIR.glob("*.json")):
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        sources.append({
            "type": "syllabus",
            "file": path.name,
            "content_hash": hash_json(data),
        })

    if not sources:
        raise ValueError(
            "Cannot fingerprint an empty knowledge base."
        )

    return hash_json({
        "model": MODEL_NAME,
        "schema_version": INDEX_SCHEMA_VERSION,
        "sources": sources
    })


if __name__ == "__main__":
    print("Knowledge fingerprint:")
    print(calculate_fingerprint())
