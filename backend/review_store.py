"""Persistent storage for advisor review requests."""

import hashlib
import json
import os
import re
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

            connection.execute("""
                CREATE TABLE IF NOT EXISTS review_deliveries (
                    request_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS review_replies (
                    gmail_message_id TEXT PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    gmail_thread_id TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    received_ms INTEGER NOT NULL,
                    saved_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS review_notifications (
                    reply_message_id TEXT PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    state TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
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

            view = self._view(row)

            if view is None:
                return None

            reply = connection.execute(
                """
                SELECT answer, received_ms
                FROM review_replies
                WHERE request_id = ?
                ORDER BY received_ms DESC, gmail_message_id DESC
                LIMIT 1
                """,
                (str(request_id),),
            ).fetchone()

            view["advisor_reply"] = (
                {
                    "answer": reply["answer"],
                    "received_at": datetime.fromtimestamp(
                        reply["received_ms"] / 1000,
                        timezone.utc,
                    ).isoformat(),
                }
                if reply is not None
                else None
            )

            return view

    def begin_delivery(self, request_id, *, recipient, rfc_message_id):
        """Reserve a request for one delivery attempt."""
        request_id = str(request_id)
        now = datetime.now(timezone.utc).isoformat()

        metadata = json.dumps({
            "recipient": recipient,
            "rfc_message_id": rfc_message_id,
        })

        with self._database() as connection:
            connection.execute("BEGIN IMMEDIATE")

            request = connection.execute(
                "SELECT status FROM review_requests WHERE request_id = ?",
                (request_id,),
            ).fetchone()

            if request is None:
                raise ValueError("Review request not found.")

            if request["status"] != "received":
                return False

            inserted = connection.execute(
                """
                INSERT OR IGNORE INTO review_deliveries (
                    request_id, state, metadata, updated_at
                ) VALUES (?, ?, ?, ?)
                """,
                (request_id, "sending", metadata, now),
            )

            if inserted.rowcount != 1:
                return False

            connection.execute(
                """
                UPDATE review_requests
                SET status = ?, updated_at = ?
                WHERE request_id = ?
                """,
                ("sending", now, request_id),
            )

            return True

    def finish_delivery(self, request_id, result):
        """Record a confirmed Gmail send result."""
        if not result.get("gmail_message_id"):
            raise ValueError("A Gmail message ID is required.")

        request_id = str(request_id)
        now = datetime.now(timezone.utc).isoformat()

        with self._database() as connection:
            connection.execute("BEGIN IMMEDIATE")

            delivery = connection.execute(
                "SELECT * FROM review_deliveries WHERE request_id = ?",
                (request_id,),
            ).fetchone()

            if delivery is None or delivery["state"] != "sending":
                raise ValueError("No active delivery attempt.")

            metadata = json.loads(delivery["metadata"])

            if (
                result.get("recipient") != metadata["recipient"]
                or result.get("rfc_message_id") != metadata["rfc_message_id"]
            ):
                raise ValueError("Delivery details do not match.")

            metadata.update(result)

            connection.execute(
                """
                UPDATE review_deliveries
                SET state = ?, metadata = ?, updated_at = ?
                WHERE request_id = ?
                """,
                ("sent", json.dumps(metadata), now, request_id),
            )

            connection.execute(
                """
                UPDATE review_requests
                SET status = ?, updated_at = ?
                WHERE request_id = ?
                """,
                ("waiting_for_advisor", now, request_id),
            )

    def mark_delivery_uncertain(self, request_id):
        """Prevent automatic retries when the send outcome is unknown."""
        request_id = str(request_id)
        now = datetime.now(timezone.utc).isoformat()

        with self._database() as connection:
            connection.execute("BEGIN IMMEDIATE")

            updated = connection.execute(
                """
                UPDATE review_deliveries
                SET state = ?, updated_at = ?
                WHERE request_id = ? AND state = ?
                """,
                ("uncertain", now, request_id, "sending"),
            )

            if updated.rowcount:
                connection.execute(
                    """
                    UPDATE review_requests
                    SET status = ?, updated_at = ?
                    WHERE request_id = ?
                    """,
                    ("delivery_uncertain", now, request_id),
                )

    def sent_reviews(self):
        """Return confirmed deliveries for matching incoming replies."""
        with self._database() as connection:
            rows = connection.execute(
                """
                SELECT request_id, metadata
                FROM review_deliveries
                WHERE state = 'sent'
                """
            ).fetchall()

            return [
                {
                    "request_id": row["request_id"],
                    **json.loads(row["metadata"]),
                }
                for row in rows
            ]

    def record_advisor_reply(
        self,
        request_id,
        *,
        gmail_message_id,
        gmail_thread_id,
        sender,
        answer,
        received_ms,
    ):
        """Save a reply from the recipient assigned to this request."""
        request_id = str(request_id)
        sender = sender.strip().lower()
        answer = answer.strip()
        received_ms = int(received_ms)

        if not answer or len(answer) > 12000:
            raise ValueError("The advisor reply is empty or too long.")

        if received_ms <= 0:
            raise ValueError("Invalid reply timestamp.")

        now = datetime.now(timezone.utc).isoformat()

        with self._database() as connection:
            connection.execute("BEGIN IMMEDIATE")

            delivery = connection.execute(
                """
                SELECT metadata FROM review_deliveries
                WHERE request_id = ? AND state = 'sent'
                """,
                (request_id,),
            ).fetchone()

            if delivery is None:
                raise ValueError("No confirmed delivery for this request.")

            metadata = json.loads(delivery["metadata"])

            if sender != metadata["recipient"].strip().lower():
                raise ValueError("The sender is not the assigned reviewer.")

            if gmail_thread_id != metadata.get("gmail_thread_id"):
                raise ValueError("The reply belongs to a different thread.")

            existing = connection.execute(
                """
                SELECT request_id FROM review_replies
                WHERE gmail_message_id = ?
                """,
                (gmail_message_id,),
            ).fetchone()

            if existing is not None:
                if existing["request_id"] != request_id:
                    raise ValueError(
                        "This reply is already linked to another request."
                    )
                return False

            connection.execute(
                """
                INSERT INTO review_replies (
                    gmail_message_id, request_id, gmail_thread_id,
                    sender, answer, received_ms, saved_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    gmail_message_id,
                    request_id,
                    gmail_thread_id,
                    sender,
                    answer,
                    received_ms,
                    now,
                ),
            )

            request_row = connection.execute(
                """
                SELECT payload FROM review_requests
                WHERE request_id = ?
                """,
                (request_id,),
            ).fetchone()

            payload = json.loads(request_row["payload"])
            recipient = payload.get("reply_email")

            recipient = (
                recipient.strip().lower()
                if isinstance(recipient, str)
                else ""
            )

            username, separator, domain = recipient.partition("@")

            valid_email = (
                separator == "@"
                and domain == "usc.edu"
                and re.fullmatch(r"[a-z0-9._+-]{1,64}", username)
                and not username.startswith(".")
                and not username.endswith(".")
                and ".." not in username
            )

            if valid_email:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO review_notifications (
                        reply_message_id, request_id, recipient,
                        state, metadata, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        gmail_message_id,
                        request_id,
                        recipient,
                        "pending",
                        "{}",
                        now,
                        now,
                    ),
                )

            connection.execute(
                """
                UPDATE review_requests
                SET status = ?, updated_at = ?
                WHERE request_id = ?
                """,
                ("answered", now, request_id),
            )

            return True

    def has_reply(self, gmail_message_id):
        with self._database() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM review_replies
                WHERE gmail_message_id = ?
                """,
                (gmail_message_id,),
            ).fetchone()

            return row is not None

    def pending_notifications(self):
        """Return student notifications waiting to be sent."""
        with self._database() as connection:
            rows = connection.execute(
                """
                SELECT
                    n.reply_message_id,
                    n.request_id,
                    n.recipient,
                    r.answer,
                    r.received_ms,
                    q.payload
                FROM review_notifications AS n
                JOIN review_replies AS r
                    ON r.gmail_message_id = n.reply_message_id
                JOIN review_requests AS q
                    ON q.request_id = n.request_id
                WHERE n.state = 'pending'
                ORDER BY r.received_ms, n.reply_message_id
                LIMIT 50
                """
            ).fetchall()

            notifications = []

            for row in rows:
                payload = json.loads(row["payload"])

                notifications.append({
                    "reply_message_id": row["reply_message_id"],
                    "request_id": row["request_id"],
                    "recipient": row["recipient"],
                    "question": payload["question"],
                    "advisor_id": payload["advisor_id"],
                    "answer": row["answer"],
                    "received_ms": row["received_ms"],
                })

            return notifications

    def begin_notification(
        self, reply_message_id, *, recipient, rfc_message_id
    ):
        """Reserve a student notification for one sending attempt."""
        recipient = recipient.strip().lower()
        now = datetime.now(timezone.utc).isoformat()

        with self._database() as connection:
            connection.execute("BEGIN IMMEDIATE")

            row = connection.execute(
                """
                SELECT recipient, state
                FROM review_notifications
                WHERE reply_message_id = ?
                """,
                (reply_message_id,),
            ).fetchone()

            if row is None:
                raise ValueError("Notification not found.")

            if row["recipient"] != recipient:
                raise ValueError("The student email does not match.")

            if row["state"] != "pending":
                return False

            metadata = json.dumps({
                "recipient": recipient,
                "rfc_message_id": rfc_message_id,
            })

            connection.execute(
                """
                UPDATE review_notifications
                SET state = ?, metadata = ?, updated_at = ?
                WHERE reply_message_id = ?
                """,
                ("sending", metadata, now, reply_message_id),
            )

            return True

    def finish_notification(self, reply_message_id, result):
        """Record a confirmed Gmail send result."""
        if not result.get("gmail_message_id"):
            raise ValueError("A Gmail message ID is required.")

        now = datetime.now(timezone.utc).isoformat()

        with self._database() as connection:
            connection.execute("BEGIN IMMEDIATE")

            row = connection.execute(
                """
                SELECT state, metadata
                FROM review_notifications
                WHERE reply_message_id = ?
                """,
                (reply_message_id,),
            ).fetchone()

            if row is None or row["state"] != "sending":
                raise ValueError("No active notification attempt.")

            metadata = json.loads(row["metadata"])

            if (
                result.get("recipient") != metadata["recipient"]
                or result.get("rfc_message_id") != metadata["rfc_message_id"]
            ):
                raise ValueError("Notification details do not match.")

            metadata.update(result)

            connection.execute(
                """
                UPDATE review_notifications
                SET state = ?, metadata = ?, updated_at = ?
                WHERE reply_message_id = ?
                """,
                (
                    "sent",
                    json.dumps(metadata),
                    now,
                    reply_message_id,
                ),
            )

    def mark_notification_uncertain(self, reply_message_id):
        """Block automatic retries when the send outcome is unknown."""
        now = datetime.now(timezone.utc).isoformat()

        with self._database() as connection:
            connection.execute(
                """
                UPDATE review_notifications
                SET state = ?, updated_at = ?
                WHERE reply_message_id = ? AND state = ?
                """,
                (
                    "uncertain",
                    now,
                    reply_message_id,
                    "sending",
                ),
            )

    def notification_state(self, reply_message_id):
        with self._database() as connection:
            row = connection.execute(
                """
                SELECT state FROM review_notifications
                WHERE reply_message_id = ?
                """,
                (reply_message_id,),
            ).fetchone()

            return row["state"] if row is not None else None