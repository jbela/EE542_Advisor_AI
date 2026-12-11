"""API for saving and retrieving advisor review requests."""

import json
import re
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from backend.review_store import ReviewStore, SubmissionConflict
from config.institution_context import get_active_institution_id

from backend.review_mailer import (
    build_review_email,
    send_review_email,
)
from ingestion.import_advisor_emails import get_service

ROOT = Path(__file__).resolve().parents[1]

router = APIRouter(
    prefix="/review-requests",
    tags=["Advisor review"],
)

AccessToken = Annotated[
    str,
    Header(
        alias="X-Review-Token",
        min_length=32,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]


class ConversationTurn(BaseModel):
    role: str = Field(pattern=r"^(user|assistant)$")
    content: str = Field(min_length=1, max_length=12000)


class ReviewSource(BaseModel):
    title: str = Field(max_length=1000)
    url: str | None = Field(default=None, max_length=2048)
    id: str | None = Field(default=None, max_length=500)


class ReviewSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_id: UUID
    question: str = Field(min_length=1, max_length=2000)
    advisor_id: str = Field(min_length=1, max_length=64)
    include_conversation: bool = False
    context: list[ConversationTurn] = Field(
        default_factory=list, max_length=20
    )
    ai_answer: str = Field(default="", max_length=12000)
    sources: list[ReviewSource] = Field(
        default_factory=list, max_length=20
    )
    reply_email: str = Field(min_length=1, max_length=72)

    term_code: str | None = Field(
        default=None, pattern=r"^\d{5}$"
    )
    department: str | None = Field(default=None, max_length=80)
    audience: str | None = Field(default=None, max_length=80)

    @field_validator("question", "advisor_id")
    @classmethod
    def validate_required_text(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("reply_email")
    @classmethod
    def validate_reply_email(cls, value):
        value = value.strip().lower()
        username, separator, domain = value.partition("@")

        if (
            not separator
            or domain != "usc.edu"
            or not 1 <= len(username) <= 64
            or not re.fullmatch(r"[a-z0-9._+-]+", username)
            or username.startswith(".")
            or username.endswith(".")
            or ".." in username
        ):
            raise ValueError("Enter a valid @usc.edu email address.")

        return value

    @model_validator(mode="after")
    def apply_conversation_preference(self):
        if not self.include_conversation:
            self.context = []
            self.ai_answer = ""
            self.sources = []

        return self

@router.post("", status_code=201)
def create_review_request(
    data: ReviewSubmission,
    response: Response,
    access_token: AccessToken,
):
    profiles = json.loads(
        (ROOT / "frontend" / "advisor_profiles.json").read_text(
            encoding="utf-8"
        )
    )
    allowed_ids = {profile["id"] for profile in profiles} | {"any"}

    if data.advisor_id not in allowed_ids:
        raise HTTPException(
            status_code=422,
            detail="Choose an available advisor.",
        )

    payload = data.model_dump(
        mode="json",
        exclude={"submission_id"},
    )

    try:
        saved, created = ReviewStore().create(
            payload,
            submission_id=data.submission_id,
            access_token=access_token,
            institution_id=get_active_institution_id(),
        )
    except SubmissionConflict:
        raise HTTPException(
            status_code=409,
            detail=(
                "This submission ID already has different content. "
                "Use a new submission ID for an edited request."
            ),
        ) from None

    response.status_code = 201 if created else 200
    response.headers["Cache-Control"] = "no-store"
    return saved


@router.get("/{request_id}")
def get_review_request(
    request_id: UUID,
    response: Response,
    access_token: AccessToken,
):
    saved = ReviewStore().get(
        request_id,
        access_token=access_token,
        institution_id=get_active_institution_id(),
    )

    if saved is None:
        raise HTTPException(
            status_code=404,
            detail="Review request not found.",
        )

    response.headers["Cache-Control"] = "no-store"
    return saved

@router.post("/{request_id}/dispatch")
def dispatch_review_request(
    request_id: UUID,
    response: Response,
    access_token: AccessToken,
):
    store = ReviewStore()
    institution_id = get_active_institution_id()

    review = store.get(
        request_id,
        access_token=access_token,
        institution_id=institution_id,
    )

    if review is None:
        raise HTTPException(
            status_code=404,
            detail="Review request not found.",
        )

    response.headers["Cache-Control"] = "no-store"

    # Repeated calls return the existing state without sending again.
    if review["status"] != "received":
        return review

    if not review["request"].get("reply_email"):
        raise HTTPException(
            status_code=422,
            detail=(
                "This earlier request has no reply email. "
                "Please submit a new request with your USC email."
            ),
        )

    # Check configuration and authentication before reserving delivery.
    try:
        message = build_review_email(review)
        service = get_service()
    except Exception:
        raise HTTPException(
            status_code=503,
            detail=(
                "Could not prepare the review email. "
                "Check the recipient configuration and Gmail login."
            ),
        ) from None

    claimed = store.begin_delivery(
        request_id,
        recipient=str(message["To"]),
        rfc_message_id=str(message["Message-ID"]),
    )

    if not claimed:
        return store.get(
            request_id,
            access_token=access_token,
            institution_id=institution_id,
        )

    try:
        result = send_review_email(
            review,
            prepared_message=message,
            service=service,
        )
        store.finish_delivery(request_id, result)

    except Exception:
        store.mark_delivery_uncertain(request_id)

        raise HTTPException(
            status_code=503,
            detail=(
                "Could not confirm email delivery. "
                "Automatic resending is blocked. "
                "Check the project Gmail Sent folder."
            ),
        ) from None

    return store.get(
        request_id,
        access_token=access_token,
        institution_id=institution_id,
    )