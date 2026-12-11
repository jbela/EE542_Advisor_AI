"""Advisor selection and review-request UI previews; no messages are sent."""
import os
import secrets
from uuid import uuid4

import requests
import base64
import json
import re
from html import escape
from pathlib import Path
import streamlit as st
from backend.review_text import clean_review_text

ROOT = Path(__file__).resolve().parent

REVIEW_API_URL = os.getenv(
    "USC_ADVISOR_REVIEW_API_URL",
    os.getenv(
        "USC_ADVISOR_API_URL",
        "http://127.0.0.1:8000/ask",
    ).rsplit("/", 1)[0] + "/review-requests",
)

def load_profiles():
    return json.loads((ROOT / 'advisor_profiles.json').read_text(encoding='utf-8'))

def get_profile(advisor_id):
    return next((p for p in load_profiles() if p['id'] == advisor_id), None)

def advisor_avatar(advisor_id, fallback='👤'):
    path = ROOT / 'assets' / 'advisors' / f'{advisor_id}.png'
    return str(path) if path.is_file() else fallback

def build_reply_email(username):
    username = username.strip()
    if (not username or len(username) > 64
        or not re.fullmatch(r'[A-Za-z0-9._+-]+', username)
        or username.startswith('.') or username.endswith('.') or '..' in username):
        return None
    return f'{username}@usc.edu'

def render_advisor_picker(prefix, selected_id=None):
    profiles = load_profiles()
    if not profiles:
        st.info('No advisors are available right now.')
        return None
    st.html('''<style>
        div[class*="st-key-advisor_card_"] {border-radius:16px;padding:1rem;background:#fff;}
        .advisor-photo {width:76px;height:76px;border-radius:50%;object-fit:cover;display:block;margin-bottom:12px;}
        </style>''')
    chosen = None
    for column, profile in zip(st.columns(len(profiles), gap='small'), profiles):
        with column:
            with st.container(border=True, key=f"advisor_card_{prefix}_{profile['id']}"):
                path = ROOT / 'assets' / 'advisors' / f"{profile['id']}.png"
                photo_html = ''
                if path.is_file():
                    photo = base64.b64encode(path.read_bytes()).decode('ascii')
                    photo_html = f'<img class="advisor-photo" src="data:image/png;base64,{photo}" alt="{escape(profile["name"], quote=True)}">'
                st.html(f'''{photo_html}
                    <h3 style="margin:0;padding:0;color:#990000;font-size:1.25rem;line-height:1.2;">{escape(profile['name'])}</h3>
                    <div style="margin-top:4px;color:#808080;font-size:.85rem;line-height:1.4;">
                    {escape(profile['title'])}<br>{escape(profile['department'])}</div>
                    <div style="margin-top:14px;font-size:.9rem;line-height:1.4;">
                    <strong>Pronouns:</strong> {escape(profile['pronouns'])}</div>
                    <div style="margin-top:4px;font-size:.9rem;line-height:1.4;">
                    <strong>Hometown:</strong> {escape(profile['hometown'])}</div>''')
                if st.button('✓ Selected' if selected_id == profile['id'] else f"Choose {profile['name'].split()[0]}",
                    key=f"{prefix}_choose_{profile['id']}", width='stretch',
                    type='primary' if selected_id == profile['id'] else 'secondary'):
                    chosen = profile['id']
    return chosen

def review_needed(message):
    if message.get("status") == "error":
        return False

    decision = message.get("decision_status")

    # Ask for missing student information before recommending review.
    if decision in ("student_context_required", "unknown"):
        return False

    if (
        message.get("missing_citations", False)
        or message.get("invalid_citations")
    ):
        return True

    category = message.get("category")
    if category is not None:
        return category in ("advisor_review", "specialist_referral")

    # Fallback for responses without a category.
    return decision in {
        "advisor_verification_required",
        "no_enrollment_guarantee",
        "course_not_found",
        "evidence_unavailable",
        "future_availability_unconfirmed",
    }

def call_saved_review_api(request_id, *, dispatch=False):
    token = st.session_state.get("review_access_token")

    if not token:
        raise ValueError("The review session is unavailable.")

    url = f"{REVIEW_API_URL}/{request_id}"
    if dispatch:
        url += "/dispatch"

    response = requests.request(
        "POST" if dispatch else "GET",
        url,
        headers={"X-Review-Token": token},
        timeout=120 if dispatch else 15,
    )
    response.raise_for_status()

    saved = response.json()

    if (
        not isinstance(saved, dict)
        or not saved.get("request_id")
        or not isinstance(saved.get("request"), dict)
    ):
        raise ValueError("Invalid review API response.")

    return saved

@st.fragment
def render_saved_review(message, prefix):
    saved = message.get("review_request")

    if not saved:
        return

    refresh_failed = False

    try:
        saved = call_saved_review_api(saved["request_id"])
        message["review_request"] = saved

        if saved.get("status") in (
            "waiting_for_advisor",
            "answered",
        ):
            message.pop("review_delivery_error", None)

    except (
        requests.exceptions.RequestException,
        ValueError,
    ):
        refresh_failed = True

    request = saved["request"]
    status = saved.get("status", "received")
    profile = get_profile(request["advisor_id"])

    advisor_name = (
        "Any available ECE advisor"
        if request["advisor_id"] == "any"
        else (
            profile["name"]
            if profile
            else request["advisor_id"]
        )
    )

    titles = {
        "received": "Request received",
        "sending": "Sending review request",
        "waiting_for_advisor": "Waiting for advisor review",
        "delivery_uncertain": "Delivery needs confirmation",
        "answered": "Advisor response received",
    }

    labels = {
        "received": "Pending delivery",
        "sending": "Sending",
        "waiting_for_advisor": "Sent · Awaiting advisor response",
        "delivery_uncertain": "Delivery outcome unknown",
        "answered": "Reviewed · Reply received",
    }

    with st.container(border=True):
        st.markdown(
            f"**{titles.get(status, 'Review request')}**"
        )
        st.caption(f"Status: {labels.get(status, status)}")

        if refresh_failed:
            st.caption(
                "Status is temporarily unavailable. "
                "Showing the last confirmed state."
            )

        st.write(f"**Reviewer:** {advisor_name}")
        st.write("**Question:**")
        st.write(request["question"])

        reply = saved.get("advisor_reply")

        if status == "answered" and reply:
            st.markdown("**Advisor response**")
            st.write(reply["answer"])

        if request.get("reply_email"):
            st.caption(
                f"Reply email: {request['reply_email']}"
            )

            if (
                request.get("include_conversation")
                and request.get("context")
            ):
                with st.expander("Shared conversation"):
                    for item in request["context"]:
                        text = (
                            clean_review_text(item["content"])
                            if item["role"] == "assistant"
                            else item["content"]
                        )

                        if text:
                            speaker = (
                                "Student"
                                if item["role"] == "user"
                                else "Trojan Guide"
                            )

                            st.markdown(f"**{speaker}**")
                            st.write(text)

        if message.get("review_delivery_error"):
            st.warning(message["review_delivery_error"])

        if status == "delivery_uncertain":
            st.warning(
                "Delivery needs to be checked by the project team. "
                "Automatic resending is disabled."
            )

        if status == "received":
            if st.button(
                "Send request",
                key=f"{prefix}_send_saved",
                type="primary",
            ):
                try:
                    with st.spinner("Sending request..."):
                        updated = call_saved_review_api(
                            saved["request_id"],
                            dispatch=True,
                        )

                    message["review_request"] = updated
                    message.pop("review_delivery_error", None)

                except (
                    requests.exceptions.RequestException,
                    ValueError,
                ):
                    st.error(
                        "Could not confirm delivery. "
                        "Please try again later."
                    )

                else:
                    st.rerun()

def render_review_request(
    message, question, context, prefix,
    allow_advisor_change=False,
):
    if message.get("review_request"):
        render_saved_review(message, prefix)
        return
    if not message.get("review_open"):
        chat = st.session_state["chats"][
            st.session_state["active_chat_id"]
        ]

        with st.container(gap=None):
            if review_needed(message):
                if message.get("category") == "specialist_referral":
                    notice = (
                        "This question may need review by the relevant USC office."
                    )
                else:
                    notice = "This question may need an advisor's review."

                st.html(
                    f'<div role="note" style="'
                    'color:#990000;'
                    'font-size:0.9rem;'
                    'font-weight:600;'
                    'line-height:1.5;'
                    'margin:0 0 8px;'
                    f'">{notice}</div>'
                )

            if st.button(
                "Request advisor review",
                icon=":material/chat_bubble:",
                key=f"{prefix}_open",
                type="primary",
            ):
                if allow_advisor_change:
                    message["review_advisor_id"] = chat.get("advisor_id")
                else:
                    message.pop("review_advisor_id", None)

                message["show_advisor_picker"] = False
                message["review_open"] = True
                st.rerun()

        return
    with st.container(border=True):
        chosen = None
        st.markdown("**Request an advisor's review**")
        st.write(question)
        profile = get_profile(
            message.get(
                "review_advisor_id",
                message.get("advisor_id"),
            )
        )
        target = profile['id'] if profile else None
        target_name = profile['name'] if profile else None
        if profile:
            st.caption(f'Selected advisor: {target_name}')
        else:
            route = st.radio('Who should review your question?', ['Choose an advisor', 'Any available advisor'],
                             horizontal=True, key=f'{prefix}_route')
            if route == 'Any available advisor':
                target, target_name = 'any', 'Any available ECE advisor'
            else:
                target = st.session_state.get(f'{prefix}_target')
                chosen = render_advisor_picker(f'{prefix}_picker', target)
                if chosen:
                    st.session_state[f'{prefix}_target'] = chosen
                    target = chosen
                selected = get_profile(target)
                target_name = selected['name'] if selected else None
        include_conversation = st.checkbox(
            "Include chat history",
            value=False,
            key=f"{prefix}_include_conversation",
            help=(
                "Share up to 20 recent messages from this chat. "
                "Leave unchecked to send only your question."
            ),
        )

        shared_context = (
            prepare_review_context(context)
            if include_conversation
            else []
        )

        if include_conversation:
            with st.expander("Preview conversation to share"):
                if not shared_context:
                    st.caption("No conversation is available to share.")

                for turn in shared_context:
                    speaker = (
                        "Student"
                        if turn["role"] == "user"
                        else "Trojan Guide"
                    )

                    st.markdown(f"**{speaker}**")
                    st.write(turn["content"])

        st.markdown("**Enter your USC email to receive their reply.**")

        with st.container(width=360):
            local_col, domain_col = st.columns(
                [3, 1],
                gap="small",
                vertical_alignment="bottom",
            )

            with local_col:
                username = st.text_input(
                    "USC email username",
                    placeholder="Your USC username",
                    max_chars=64,
                    key=f"{prefix}_email",
                    label_visibility="collapsed",
                )

            with domain_col:
                st.html(
                    '<div style="height:40px;display:flex;'
                    'align-items:center;white-space:nowrap;">'
                    '@usc.edu</div>'
                )

        reply_email = build_reply_email(username)

        if username.strip() and reply_email is None:
            st.error(
                "Enter only your USC username, without @usc.edu."
            )
        with st.container(horizontal=True, gap='small'):
            submit = st.button('Request review', key=f'{prefix}_submit', type='primary',
                               disabled=not target_name or reply_email is None, width=130)
            cancel = st.button(
                "Cancel", key=f"{prefix}_cancel", width=130
            )
        if submit:
            if reply_email is None:
                st.warning(
                    "Enter a valid USC email username, without @usc.edu."
                )
            else:
                try:
                    with st.spinner("Saving your review request..."):
                        saved = submit_review_request(
                            message=message,
                            question=question,
                            context=context,
                            advisor_id=target,
                            reply_email=reply_email,
                            include_conversation=include_conversation,
                        )

                except requests.exceptions.HTTPError as exc:
                    status_code = exc.response.status_code

                    if status_code == 422:
                        st.error(
                            "Some request details are invalid. "
                            "Check the question, advisor and email."
                        )
                    elif status_code == 409:
                        st.error(
                            "This submission conflicts with an existing request."
                        )
                    else:
                        st.error(
                            f"Could not save the request "
                            f"(HTTP {status_code}). Please try again."
                        )

                except (requests.exceptions.RequestException, ValueError):
                    st.error(
                        "Could not confirm that your request was saved. "
                        "Check the backend connection and try again."
                    )

                else:
                    # Keep the saved request even if dispatch fails.
                    message["review_request"] = saved
                    message["review_open"] = False

                    try:
                        with st.spinner("Sending your request to an advisor..."):
                            message["review_request"] = call_saved_review_api(
                                saved["request_id"],
                                dispatch=True,
                            )

                        message.pop("review_delivery_error", None)

                    except (
                        requests.exceptions.RequestException,
                        ValueError,
                    ):
                        message["review_delivery_error"] = (
                            "Your request was saved, but its delivery "
                            "could not be confirmed. Refresh the status "
                            "before taking further action."
                        )

                    st.rerun()
        if cancel:
            message['review_open'] = False
            st.rerun()
        if chosen:
            st.rerun()

def prepare_review_context(context):
    recent = [
        item
        for item in context
        if item.get("role") in ("user", "assistant")
        and item.get("content")
    ][-20:]

    shared = []

    for item in recent:
        text = str(item["content"])[:12000]

        if item["role"] == "assistant":
            text = clean_review_text(text)

        if text.strip():
            shared.append({
                "role": item["role"],
                "content": text,
            })

    return shared

def submit_review_request(
    message,
    question,
    context,
    advisor_id,
    reply_email,
    *,
    include_conversation=False,
):
    if "review_access_token" not in st.session_state:
        st.session_state["review_access_token"] = secrets.token_urlsafe(32)

    recent_context = (
        prepare_review_context(context)
        if include_conversation
        else []
    )

    payload = {
        "question": question,
        "advisor_id": advisor_id,
        "include_conversation": include_conversation,
        "context": recent_context,
        "ai_answer": "",
        "sources": [],
        "reply_email": reply_email,
    }

    attempt = message.get("review_submission")

    if attempt is None or attempt["payload"] != payload:
        attempt = {
            "submission_id": str(uuid4()),
            "payload": payload,
        }
        message["review_submission"] = attempt

    response = requests.post(
        REVIEW_API_URL,
        headers={
            "X-Review-Token": st.session_state["review_access_token"],
        },
        json={
            **attempt["payload"],
            "submission_id": attempt["submission_id"],
        },
        timeout=15,
    )
    response.raise_for_status()

    saved = response.json()

    if (
        not isinstance(saved, dict)
        or not saved.get("request_id")
        or not isinstance(saved.get("request"), dict)
    ):
        raise ValueError("Invalid review API response.")

    return saved