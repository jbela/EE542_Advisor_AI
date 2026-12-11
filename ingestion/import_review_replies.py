"""Import advisor replies and link them to review requests."""

import base64
import re
from collections import Counter
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr

from backend.review_store import ReviewStore
from ingestion.import_advisor_emails import (
    EXPECTED_ACCOUNT,
    get_service,
)


def sender_authenticated(mail, sender):
    """Check Gmail's incoming DMARC result for the sender domain."""
    results = [
        str(value).strip()
        for value in mail.get_all("Authentication-Results", [])
    ]

    result = next(
        (
            value
            for value in results
            if value.lower().startswith("mx.google.com;")
        ),
        None,
    )

    if result is None:
        return False

    match = re.search(
        r"\bdmarc=pass\b[^;]*\bheader\.from=\"?([a-z0-9.-]+)",
        result,
        re.IGNORECASE,
    )

    domain = sender.rsplit("@", 1)[-1].lower()

    return bool(
        match
        and match.group(1).lower() == domain
    )


def find_delivery(
    mail, sender, thread_id, deliveries, *, service
):
    candidates = [
        delivery
        for delivery in deliveries
        if delivery["recipient"].strip().lower() == sender
        and delivery.get("gmail_thread_id") == thread_id
    ]

    verified = []

    for delivery in candidates:
        outgoing_id = delivery.get("gmail_message_id")
        if not outgoing_id:
            continue

        outgoing = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=outgoing_id,
                format="metadata",
                metadataHeaders=["Message-ID"],
            )
            .execute()
        )

        if outgoing.get("threadId") != thread_id:
            continue

        actual_ids = [
            header["value"].strip()
            for header in outgoing.get(
                "payload", {}
            ).get("headers", [])
            if header["name"].lower() == "message-id"
        ]

        if len(actual_ids) == 1:
            verified.append((delivery, actual_ids[0]))

    for header in ("In-Reply-To", "References"):
        values = " ".join(
            str(value)
            for value in mail.get_all(header, [])
        )
        references = set(
            re.findall(r"<[^<>\s]+>", values)
        )

        matches = [
            delivery
            for delivery, actual_id in verified
            if actual_id in references
        ]

        if len(matches) == 1:
            return matches[0]

        if len(matches) > 1:
            return None

    return None


def extract_reply(mail):
    """Keep the new reply above quoted messages."""
    part = mail.get_body(preferencelist=("plain",))

    if part is None:
        raise ValueError("No plain-text reply body found.")

    text = part.get_content()
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    patterns = [
        r"(?m)^[ \t]*>",
        r"(?im)^[ \t]*On\b[\s\S]{0,600}?\bwrote:[ \t]*(?:\n|$)",
        r"(?m)^[ \t]*\d{4}년[\s\S]{0,600}?님이\s*작성[^\n]*(?:\n|$)",
        r"(?im)^[ \t]*[-_]{3,}[ \t]*(?:Original Message|Forwarded message)",
        r"(?im)^[ \t]*From:[ \t].+",
        r"(?m)^--[ \t]*$",
    ]

    boundaries = []

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            boundaries.append(match.start())

    if boundaries:
        text = text[:min(boundaries)]

    text = text.strip()

    # Avoid saving the original request as part of the advisor's answer.
    if re.search(
        r"(?im)^[ \t]*Request ID:[ \t]*"
        r"[0-9a-f]{8}-[0-9a-f-]{27,}",
        text,
    ):
        raise ValueError(
            "Could not safely separate the reply from the quoted request."
        )

    if not text:
        raise ValueError("The reply is empty.")

    return text


def import_once():
    store = ReviewStore()
    deliveries = store.sent_reviews()

    if not deliveries:
        print("No confirmed review deliveries found.")
        return

    service = get_service()
    counts = Counter()
    page_token = None

    while True:
        options = {
            "userId": "me",
            "q": (
                'subject:"USC Trojan Guide Review Request" '
                f"-from:{EXPECTED_ACCOUNT}"
            ),
            "maxResults": 100,
        }

        if page_token:
            options["pageToken"] = page_token

        page = (
            service.users()
            .messages()
            .list(**options)
            .execute()
        )

        for item in page.get("messages", []):
            message_id = item["id"]

            if store.has_reply(message_id):
                counts["duplicate"] += 1
                continue

            result = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=message_id,
                    format="raw",
                )
                .execute()
            )

            try:
                encoded = result["raw"]
                raw = base64.urlsafe_b64decode(
                    encoded + "=" * (-len(encoded) % 4)
                )
                mail = BytesParser(
                    policy=policy.default
                ).parsebytes(raw)

                if len(mail.get_all("From", [])) != 1:
                    counts["invalid_sender"] += 1
                    continue

                sender = parseaddr(
                    str(mail.get("From", ""))
                )[1].strip().lower()

                auto_submitted = str(
                    mail.get("Auto-Submitted", "no")
                ).split(";", 1)[0].strip().lower()

                if auto_submitted != "no":
                    counts["automatic_reply"] += 1
                    continue

                delivery = find_delivery(
                    mail,
                    sender,
                    result["threadId"],
                    deliveries,
                    service=service
                )

                if delivery is None:
                    counts["unmatched"] += 1
                    continue

                if not sender_authenticated(mail, sender):
                    counts["unverified_sender"] += 1
                    continue

                answer = extract_reply(mail)

                created = store.record_advisor_reply(
                    delivery["request_id"],
                    gmail_message_id=message_id,
                    gmail_thread_id=result["threadId"],
                    sender=sender,
                    answer=answer,
                    received_ms=int(result["internalDate"]),
                )

                counts["imported" if created else "duplicate"] += 1

                if created:
                    print(
                        "Imported reply for request:",
                        delivery["request_id"],
                    )

            except (ValueError, KeyError, UnicodeError) as exc:
                counts["invalid_reply"] += 1
                print(f"Skipped message {message_id}: {exc}")

        page_token = page.get("nextPageToken")
        if not page_token:
            break

    print("Reply import summary:", dict(counts))


if __name__ == "__main__":
    import_once()