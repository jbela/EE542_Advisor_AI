"""Persistent storage for advisor review requests."""

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]


class SubmissionConflict(Exception):
    """The same submission ID was reused with different content."""


class ReviewStore:
    def __init__(self, path=None):
        self.path = Path(
            path
            or os.getenv("ADVISOR_REVIEW_DB")
            or ROOT / "data" / "private" / "review_requests.sqlite3"
        )

    @contextmanager
    def _database(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)

        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row

        try:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS review_requests (
                    request_id TEXT PRIMARY KEY,
                    owner_hash TEXT NOT NULL,
                    submission_id TEXT NOT NULL,
                    institution_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(owner_hash, institution_id, submission_id)
                )
            """)

            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _view(row):
        if row is None:
            return None

        return {
            "request_id": row["request_id"],
            "institution_id": row["institution_id"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "request": json.loads(row["payload"]),
        }

    def create(
        self, payload, *, submission_id, access_token, institution_id
    ):
        owner_hash = hashlib.sha256(access_token.encode()).hexdigest()
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        now = datetime.now(timezone.utc).isoformat()

        with self._database() as connection:
            connection.execute("BEGIN IMMEDIATE")

            existing = connection.execute(
                """
                SELECT * FROM review_requests
                WHERE owner_hash = ?
                  AND institution_id = ?
                  AND submission_id = ?
                """,
                (owner_hash, institution_id, str(submission_id)),
            ).fetchone()

            if existing is not None:
                if existing["payload"] != serialized:
                    raise SubmissionConflict(
                        "This submission ID already has different content."
                    )

                return self._view(existing), False

            request_id = str(uuid4())

            connection.execute(
                """
                INSERT INTO review_requests (
                    request_id, owner_hash, submission_id, institution_id,
                    payload, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    request_id,
                    owner_hash,
                    str(submission_id),
                    institution_id,
                    serialized,
                    "received",
                    now,
                    now,
                ),
            )

            row = connection.execute(
                "SELECT * FROM review_requests WHERE request_id = ?",
                (request_id,),
            ).fetchone()

            return self._view(row), True

    def get(self, request_id, *, access_token, institution_id):
        owner_hash = hashlib.sha256(access_token.encode()).hexdigest()

        with self._database() as connection:
            row = connection.execute(
                """
                SELECT * FROM review_requests
                WHERE request_id = ?
                  AND owner_hash = ?
                  AND institution_id = ?
                """,
                (str(request_id), owner_hash, institution_id),
            ).fetchone()

            return self._view(row)