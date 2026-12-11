"""Compose and send advisor review emails."""

import base64
import json
import re
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from uuid import UUID
from backend.review_text import clean_review_text
from html import escape

from ingestion.import_advisor_emails import (
    EXPECTED_ACCOUNT,
    get_service,
)


ROOT = Path(__file__).resolve().parents[1]
RECIPIENTS_FILE = (
    ROOT / ".secrets" / "advisor_review_recipients.json"
)

def resolve_recipient(advisor_id):
    recipients = json.loads(
        RECIPIENTS_FILE.read_text(encoding="utf-8")
    )
    recipient = recipients.get(advisor_id)

    if (
        not isinstance(recipient, str)
        or not re.fullmatch(
            r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+",
            recipient,
        )
    ):
        raise ValueError(
            f"No valid review recipient configured for {advisor_id}."
        )

    return recipient

def build_review_email(review):
    request_id = str(UUID(review["request_id"]))
    request = review["request"]
    advisor_id = request["advisor_id"]

    recipient = resolve_recipient(advisor_id)

    greeting = (
        "Hi Advisor,"
        if advisor_id == "any"
        else f"Hi {advisor_id.split('-')[0].title()},"
    )

    def html_text(text):
        return escape(str(text)).replace("\n", "<br>")

    lines = [
        greeting,
        "",
        "A student has requested your guidance through USC Trojan Guide.",
        "",
        f"Request ID: {request_id}",
        "",
        f"Student Question: {request['question']}",
    ]

    conversation = request.get("context") or []

    if not conversation and request.get("ai_answer"):
        conversation = [{
            "role": "assistant",
            "content": request["ai_answer"],
        }]

    conversation_html = []

    if conversation:
        lines.extend(["", "Recent Conversation:", ""])

        for turn in conversation:
            speaker = (
                "Student"
                if turn["role"] == "user"
                else "Trojan Guide"
            )

            text = (
                clean_review_text(turn["content"])
                if turn["role"] == "assistant"
                else turn["content"]
            )

            if text:
                lines.extend([
                    f"{speaker}: {text}",
                    "",
                ])

                conversation_html.append(
                    '<div style="margin:0 0 16px;">'
                    '<div style="font-size:12px;font-weight:400;'
                    'color:#777;margin-bottom:4px;">'
                    f'{html_text(speaker)}</div>'
                    '<div style="font-size:14px;line-height:1.65;'
                    'color:#333;">'
                    f'{html_text(text)}</div>'
                    '</div>'
                )

    lines.extend([
        "",
        "How to Respond:",
        "Please reply directly to this email with your response "
        "above the quoted message.",
        "Please leave the Request ID in the quoted message.",
        "",
        "Thank you!",
        "USC Trojan Guide",
    ])

    conversation_section = ""

    if conversation_html:
        conversation_section = (
            '<p style="margin:22px 0 12px;">'
            '<strong>Recent Conversation:</strong></p>'
            + "".join(conversation_html)
        )

    html_body = (
        '<div style="font-family:Arial,Helvetica,sans-serif;'
        'font-size:14px;line-height:1.65;color:#333;'
        'max-width:680px;">'

        '<p style="margin:0 0 14px;">'
        f'<strong>{html_text(greeting)}</strong></p>'

        '<p style="margin:0 0 20px;">'
        'A student has requested your guidance through '
        '<span style="color:#990000;font-weight:600;">'
        'USC Trojan Guide</span>.</p>'

        '<p style="margin:0 0 20px;font-size:12px;color:#777;">'
        f'<strong>Request ID:</strong> {request_id}</p>'

        '<div style="margin:0 0 24px;">'
        '<div style="font-size:13px;font-weight:600;'
        'color:#555;margin-bottom:6px;">Student Question:</div>'
        '<div style="font-size:16px;font-weight:600;'
        'line-height:1.5;color:#222;">'
        f'{html_text(request["question"])}</div>'
        '</div>'

        f'{conversation_section}'

        '<div style="margin-top:24px;padding-top:16px;'
        'border-top:1px solid #e8e8e8;">'
        '<p style="margin:0 0 8px;">'
        '<strong>How to Respond:</strong></p>'

        '<p style="margin:0;">'
        'Please <strong>reply directly to this email</strong> '
        'and write your response '
        '<strong>above the quoted message</strong>.<br>'
        'Please leave the <strong>Request ID</strong> '
        'in the quoted message.</p>'
        '</div>'

        '<p style="margin:22px 0 0;">'
        'Thank you!<br>'
        '<span style="color:#990000;font-weight:600;">'
        'USC Trojan Guide</span></p>'

        '</div>'
    )

    message = EmailMessage()
    message["From"] = EXPECTED_ACCOUNT
    message["To"] = recipient
    message["Reply-To"] = EXPECTED_ACCOUNT
    message["Subject"] = "[USC Trojan Guide Review Request]"
    message["Message-ID"] = (
        f"<review-{request_id}@trojanguide.local>"
    )

    message.set_content("\n".join(lines))
    message.add_alternative(html_body, subtype="html")

    return message

def send_review_email(
    review, *, prepared_message=None, service=None
):
    message = (
        prepared_message
        if prepared_message is not None
        else build_review_email(review)
    )

    if service is None:
        service = get_service()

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
        "gmail_message_id": result["id"],
        "gmail_thread_id": result.get("threadId"),
        "rfc_message_id": str(message["Message-ID"]),
        "sent_at": datetime.now(timezone.utc).isoformat(),
    }