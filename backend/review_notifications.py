"""Send reviewed advisor answers to students."""

import base64
import hashlib
import re
import json
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
from email.message import EmailMessage
from html import escape

from backend.review_store import ReviewStore
from ingestion.import_advisor_emails import (
    EXPECTED_ACCOUNT,
    get_service,
)


def build_student_notification(notification):
    recipient = notification["recipient"].strip().lower()

    if not re.fullmatch(
        r"[a-z0-9._+-]{1,64}@usc\.edu",
        recipient,
    ):
        raise ValueError("A valid USC student email is required.")

    question = notification["question"]
    answer = notification["answer"]
    profiles_path = (
        Path(__file__).resolve().parents[1]
        / "frontend"
        / "advisor_profiles.json"
    )
    profiles = json.loads(
        profiles_path.read_text(encoding="utf-8")
    )

    advisor_name = next(
        (
            profile["name"]
            for profile in profiles
            if profile["id"] == notification.get("advisor_id")
        ),
        None,
    )

    introduction = (
        f"Your advisor, {advisor_name}, has reviewed your question. "
        "Here is their response."
        if advisor_name
        else (
            "Your advisor has reviewed your question. "
            "Here is their response."
        )
    )

    introduction_html = (
        f'Your advisor, <strong>{escape(advisor_name)}</strong>, '
        'has reviewed your question. Here is their response.'
        if advisor_name
        else escape(introduction)
    )

    digest = hashlib.sha256(
        notification["reply_message_id"].encode()
    ).hexdigest()[:32]

    message = EmailMessage()
    message["From"] = EXPECTED_ACCOUNT
    message["To"] = recipient
    message["Reply-To"] = EXPECTED_ACCOUNT
    message["Subject"] = "[USC Trojan Guide] Advisor response"
    message["Message-ID"] = (
        f"<student-response-{digest}@trojanguide.local>"
    )
    message["X-Trojan-Guide-Request-ID"] = notification["request_id"]

    message.set_content(
        "Hi,\n\n"
        f"{introduction}\n\n"
        f"Your question:\n{question}\n\n"
        f"Advisor response:\n{answer}\n\n"
        "Thank you!\n"
        "USC Trojan Guide"
    )

    def html_text(text):
        return escape(str(text)).replace("\n", "<br>")

    html_body = (
        '<div style="font-family:Arial,Helvetica,sans-serif;'
        'font-size:14px;line-height:1.65;color:#333;'
        'max-width:680px;">'

        '<p style="margin:0 0 14px;"><strong>Hi,</strong></p>'

        '<p style="margin:0 0 22px;">'
        f'{introduction_html}</p>'

        '<div style="margin-bottom:24px;">'
        '<div style="font-size:13px;color:#666;'
        'font-weight:600;margin-bottom:6px;">Your question</div>'
        '<div style="font-size:16px;font-weight:600;">'
        f'{html_text(question)}</div></div>'

        '<div style="border-top:1px solid #e8e8e8;'
        'padding-top:18px;">'
        '<div style="color:#990000;font-weight:600;'
        'margin-bottom:10px;">Advisor response</div>'
        f'<div>{html_text(answer)}</div>'
        '</div>'

        '<p style="margin:24px 0 0;">'
        'Thank you!<br>'
        '<span style="color:#990000;font-weight:600;">'
        'USC Trojan Guide</span></p>'

        '</div>'
    )

    message.add_alternative(html_body, subtype="html")
    return message


def send_student_notification(message, service):
    encoded = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode("ascii")

    result = (
        service.users()
        .messages()
        .send(
            userId="me",
            body={"raw": encoded},
        )
        .execute(num_retries=0)
    )

    return {
        "recipient": str(message["To"]),
        "rfc_message_id": str(message["Message-ID"]),
        "gmail_message_id": result["id"],
        "gmail_thread_id": result.get("threadId"),
        "sent_at": datetime.now(timezone.utc).isoformat(),
    }


def send_pending_notifications():
    store = ReviewStore()
    pending = store.pending_notifications()

    if not pending:
        return {}

    # Authenticate before reserving any sending attempt.
    service = get_service()
    counts = Counter()

    for notification in pending:
        reply_id = notification["reply_message_id"]

        try:
            message = build_student_notification(notification)
        except (ValueError, KeyError) as exc:
            counts["invalid"] += 1
            print(f"Invalid notification {reply_id}: {exc}")
            continue

        claimed = store.begin_notification(
            reply_id,
            recipient=str(message["To"]),
            rfc_message_id=str(message["Message-ID"]),
        )

        if not claimed:
            counts["already_processing"] += 1
            continue

        try:
            result = send_student_notification(message, service)
            store.finish_notification(reply_id, result)

        except Exception as exc:
            store.mark_notification_uncertain(reply_id)
            counts["uncertain"] += 1

            print(
                f"Notification delivery needs checking: "
                f"{reply_id} ({type(exc).__name__})"
            )

        else:
            counts["sent"] += 1
            print(
                "Student response emailed for request:",
                notification["request_id"],
            )

    print("Student notification summary:", dict(counts))
    return dict(counts)