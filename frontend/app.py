import uuid
import os
import base64
import re
from html import escape
from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import streamlit as st

from frontend.advisor_panel import (
    advisor_avatar, get_profile,
    render_advisor_picker, render_review_request,
)


# ----------------------------------
# Page Configuration
# ----------------------------------
st.set_page_config(
    page_title="USC Trojan Guide",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent
APP_TIMEZONE = ZoneInfo("America/Los_Angeles")
LOGO_PATH = BASE_DIR / "assets" / "usc-seal.png"
TOMMY_PATH = BASE_DIR / "assets" / "tommy-avatar.png"
TRAVELER_PATH = BASE_DIR / "assets" / "traveler.avif"

ASSISTANT_AVATAR = (
    str(TOMMY_PATH) if TOMMY_PATH.is_file() else "🎓"
)

USER_AVATAR = (
    str(TRAVELER_PATH) if TRAVELER_PATH.is_file() else "👤"
)


# ----------------------------------
# USC Theme
# ----------------------------------
st.markdown(
    """
    <style>
        :root {
            --usc-cardinal: #990000;
            --usc-gold: #FFCC00;
            --usc-bg: #FCFAF7;
            --usc-border: #E8E0D7;
        }

        .stApp {
            background-color: var(--usc-bg);
        }

        .block-container {
            padding-top: 3rem;
            padding-bottom: 2rem;
            max-width: 1150px;
        }

        h1, h2, h3 {
            color: var(--usc-cardinal) !important;
        }

        section[data-testid="stSidebar"] .stButton button p {
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        .stButton > button {
            border-radius: 9px;
            border: 1px solid #DED6CE;
            background-color: white;
            color: #303030;
            font-weight: 500;
        }

        .stButton > button:hover {
            border-color: var(--usc-cardinal);
            color: var(--usc-cardinal);
        }

        .st-key-chat_mode_switch [data-testid="stButtonGroup"] {
            width: 100%;
            gap: 0;
            padding: 4px;
            border-radius: 999px;
            background: #F5E8E8;
            flex-wrap: nowrap;
        }

        .st-key-chat_mode_switch button {
            flex: 1 1 0;
            min-width: 0;
            min-height: 44px;
            padding: 0.45rem 0.8rem;
            border: 1px solid transparent !important;
            border-radius: 999px !important;
            background: transparent !important;
            color: #990000 !important;
            box-shadow: none;
            margin: 0 !important;
        }

        .st-key-chat_mode_switch [role="radiogroup"] {
            width: 100%;
            gap: 0;
        }

        .st-key-chat_mode_switch button p {
            white-space: nowrap;
            font-weight: 600;
        }

        .st-key-chat_mode_switch button[aria-pressed="true"],
        .st-key-chat_mode_switch button[aria-checked="true"],
        .st-key-chat_mode_switch button[data-selected],
        .st-key-chat_mode_switch button[data-testid="stBaseButton-segmented_controlActive"] {
            background: #990000 !important;
            border-color: #990000 !important;
            color: #FFFFFF !important;
            box-shadow: 0 2px 5px rgba(153, 0, 0, 0.12);
        }

        .st-key-chat_mode_switch button:focus-visible {
            outline: 2px solid #990000;
            outline-offset: 2px;
        }

        div[class*="st-key-advisor_identity_"] button {
            height: 28px !important;
            min-height: 28px !important;
            padding: 0 0.6rem !important;
            display: inline-flex !important;
            align-items: center !important;
            border: 1px solid #E8E0D7 !important;
            border-radius: 999px !important;
            background: #FFFFFF !important;
            color: #990000 !important;
        }

        div[class*="st-key-advisor_identity_"] button > div,
        div[class*="st-key-advisor_identity_"] button [data-testid="stMarkdownContainer"] {
            height: 100% !important;
            display: flex !important;
            align-items: center !important;
            margin: 0 !important;
            padding-top: 0 !important;
            padding-bottom: 0 !important;
        }

        div[class*="st-key-advisor_identity_"] button p {
            font-size: 0.74rem !important;
            line-height: 1 !important;
            margin: 0 !important;
            padding: 0 !important;
            white-space: nowrap;
        }

        div[class*="st-key-advisor_identity_"] button:hover {
            background: #FFF5F0 !important;
            border-color: #990000 !important;
        }

        .usc-current-mode {
            min-height: 44px;
            display: flex;
            align-items: center;
            justify-content: flex-end;
            flex-wrap: wrap;
            gap: 7px;
            line-height: 1.4;
        }

        .usc-current-mode-label {
            color: #808080;
            font-size: 0.9rem;
        }

        .usc-current-mode-value {
            color: #990000;
            font-size: 1rem;
            font-weight: 600;
        }

        div[class*="st-key-review_"][class*="_open"] button {
            height: 36px !important;
            min-height: 36px !important;
            padding: 0 0.85rem !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
        }

        div[class*="st-key-review_"][class*="_open"] button p {
            margin: 0 !important;
            line-height: 1.2 !important;
        }

        button[kind="primary"],
        button[data-testid="stBaseButton-primary"] {
            background-color: var(--usc-cardinal) !important;
            border-color: var(--usc-cardinal) !important;
            color: white !important;
        }

        button[kind="primary"]:hover,
        button[data-testid="stBaseButton-primary"]:hover {
            background-color: #750000 !important;
        }

        .usc-sources-row {
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.4rem;
            margin-top: 0.65rem;
            padding-bottom: 0.7rem;
            min-height: 2.5rem;
        }

        .usc-sources-label {
            font-size: 0.78rem;
            color: #990000;
            font-weight: 600;
            margin-right: 0.15rem;
        }

        .usc-source-chip {
            display: inline-flex;
            align-items: center;
            padding: 0.2rem 0.55rem;
            font-size: 0.74rem;
            line-height: 1.2;
            background-color: #FFFFFF;
            border: 1px solid #E8E0D7;
            border-radius: 999px;
            color: #990000 !important;
            text-decoration: none !important;
            max-width: 190px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }


        /* Syllabus document citations */
        .usc-syllabus-chip {
            max-width: 100%;
            white-space: normal;
            overflow: visible;
            text-overflow: clip;
            line-height: 1.5;
            overflow-wrap: anywhere;
            cursor: default;
        }

        .usc-source-chip:hover {
            background-color: #FFF5F0;
            border-color: #990000;
            color: #990000 !important;
        }

        [data-testid="stChatMessage"] h3 {
            margin-top: 0 !important;
            padding-top: 0 !important;
            margin-bottom: 0.5rem !important;
            font-size: 1.35rem !important;
            line-height: 1.25 !important;
        }

        [data-testid="stChatMessageAvatar"]:has(img) {
            margin-top: 6px;
        }

        [data-testid="stChatMessage"] {
            background-color: white;
            border: 1px solid var(--usc-border);
            border-radius: 12px;
            padding: 0.7rem;
        }

        [data-testid="stChatMessageAvatar"] {
            background-color: transparent !important;
            border: none !important;
        }

        [data-testid="stChatMessageAvatar"] img {
            width: 48px !important;
            height: 48px !important;
            object-fit: contain;
            border-radius: 10px;
            background-color: transparent;
        }

        [data-testid="stChatInput"] {
            border-radius: 12px;
        }

        [data-testid="stBottom"] {
            background-color: var(--usc-bg);
        }

        .stAppDeployButton,
        [data-testid="stAppDeployButton"] {
            display: none !important;
        }

        footer {
            visibility: hidden;
        }

        hr {
            border-color: var(--usc-border);
        }

        [class*="st-key-answer_toggle_"] button {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: var(--usc-cardinal) !important;
            padding: 0 !important;
            min-height: 2rem;
        }

        [class*="st-key-answer_toggle_"] button:hover {
            background: transparent !important;
            color: #750000 !important;
        }

        [class*="st-key-answer_toggle_"] button:hover p {
            text-decoration: underline;
            text-underline-offset: 3px;
        }

        [class*="st-key-answer_toggle_"] button:focus-visible {
            outline: 2px solid var(--usc-gold) !important;
            outline-offset: 3px;
        }

        /* Match regular source chips and Advisor buttons. */
        [class*="st-key-source_row_"] .usc-source-chip:not(.usc-syllabus-chip),
        [class*="st-key-source_row_"] button {
            box-sizing: border-box !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            height: 28px !important;
            min-height: 28px !important;
            padding: 0 10px !important;
            border: 1px solid #E8E0D7 !important;
            border-radius: 999px !important;
            background: #FFFFFF !important;
            color: #990000 !important;
            font-size: 12px !important;
            font-weight: 400 !important;
            line-height: 1 !important;
            box-shadow: none !important;
        }

        [class*="st-key-source_row_"] button p {
            margin: 0 !important;
            padding: 0 !important;
            font-size: 12px !important;
            font-weight: 400 !important;
            line-height: 1 !important;
            color: #990000 !important;
        }

        [class*="st-key-source_row_"] button:hover {
            background: #FFF5F0 !important;
            border-color: #990000 !important;
        }

        [class*="st-key-source_row_"] button:focus-visible {
            outline: 2px solid #FFCC00 !important;
            outline-offset: 2px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def display_source_key(source, position):
    """Use one identity for both citation numbers and visible source chips."""
    if not isinstance(source, dict):
        return None
    source_type = source.get("source_type")
    if source_type == "advisor_email":
        return (
            "advisor_email",
            source.get("document_id") or source.get("id") or position,
        )
    if source_type == "syllabus":
        return (
            "syllabus",
            source.get("document_id") or source.get("source_file") or (
                str(source.get("course_code") or "Syllabus"),
                str(source.get("term_code") or ""),
                str(source.get("title") or "Course syllabus"),
            ),
        )
    url = source.get("url")
    if not isinstance(url, str):
        return None
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return None
    except ValueError:
        return None
    return (
        parsed._replace(fragment="").geturl(),
        str(source.get("title") or "USC source").strip(),
    )


def prepare_display_citations(answer, sources):
    """Map passage citations onto deduplicated document chips.

    Keep uncited retrieved documents visible. This changes presentation only;
    it does not validate claim support. Preserve raw API and chat numbering.
    """
    if not isinstance(sources, list):
        sources = []
    unique_sources = []
    source_numbers = {}
    citation_numbers = {}
    for original_number, source in enumerate(sources, start=1):
        key = display_source_key(source, original_number)
        if key is None:
            continue
        if key not in source_numbers:
            source_numbers[key] = len(unique_sources) + 1
            unique_sources.append(source)
        citation_numbers[original_number] = source_numbers[key]

    def rewrite_group(match):
        mapped = []
        for number in re.findall(r"\[(\d+)\]", match.group()):
            display_number = citation_numbers.get(int(number))
            if display_number is not None and display_number not in mapped:
                mapped.append(display_number)
        return "".join(f"[{number}]" for number in mapped)

    # Protect code and Markdown links; only rewrite numeric citation runs.
    protected = re.compile(
        r"(```[\s\S]*?```|`[^`\n]*`|!?\[[^\]\n]*\]\([^\n)]*\))"
    )
    parts = protected.split(answer)
    for index in range(0, len(parts), 2):
        parts[index] = re.sub(
            r"\[\d+\](?:[ \t]*\[\d+\])*", rewrite_group, parts[index]
        )
    return "".join(parts), unique_sources


def toggle_answer(state_key):
    st.session_state[state_key] = not st.session_state.get(
        state_key, False
    )


def display_assistant_answer(answer: str, state_key: str):
    answer = re.sub(
        r"\*Demo only\s*[-–—]\s*fictional advising notice\.\*",
        "",
        answer,
        flags=re.IGNORECASE,
    ).strip()
    is_long = (
        len(answer) > 1200
        or answer.count("\n") >= 18
    )

    if not is_long:
        st.markdown(answer)
        return

    expanded = st.session_state.get(state_key, False)

    if expanded:
        st.markdown(answer)
    else:
        preview = answer[:400].rsplit(" ", 1)[0]
        st.markdown(preview + "…")

    st.button(
        "Collapse" if expanded else "Expand",
        icon=(
            ":material/expand_less:"
            if expanded
            else ":material/expand_more:"
        ),
        key=f"answer_toggle_{state_key}",
        type="tertiary",
        on_click=toggle_answer,
        args=(state_key,),
    )


# ----------------------------------
# Session State
# ----------------------------------
def make_chat():
    return {
        "title": "New conversation",
        "messages": [],
        "mode": "Fast",
        "advisor_id": None,
        "created_at": datetime.now(APP_TIMEZONE).isoformat(),
    }


if "chats" not in st.session_state:
    first_id = uuid.uuid4().hex
    old_messages = st.session_state.get("messages", [])

    st.session_state.chats = {
        first_id: {
            "title": (
                old_messages[0]["content"][:35]
                if old_messages
                else "New conversation"
            ),
            "messages": list(old_messages),
            "created_at": (
                datetime.now(APP_TIMEZONE).isoformat()
                if not old_messages
                else None
            ),
        }
    }
    st.session_state.active_chat_id = first_id

if (
    "active_chat_id" not in st.session_state
    or st.session_state.active_chat_id
    not in st.session_state.chats
):
    st.session_state.active_chat_id = next(
        iter(st.session_state.chats)
    )


def current_chat():
    return st.session_state.chats[
        st.session_state.active_chat_id
    ]


def new_chat():
    if not current_chat()["messages"]:
        current_chat().update(mode="Fast", advisor_id=None, show_advisors=False)
        st.session_state.pop(f"mode_{st.session_state.active_chat_id}", None)
        return

    chat_id = uuid.uuid4().hex
    st.session_state.chats[chat_id] = make_chat()
    st.session_state.active_chat_id = chat_id


def open_chat(chat_id):
    st.session_state.active_chat_id = chat_id


# ----------------------------------
# FastAPI Integration
# ----------------------------------
API_URL = os.getenv(
    "USC_ADVISOR_API_URL",
    "http://127.0.0.1:8000/ask",
)


def get_api_response(
    question: str,
    advisor_id: str | None = None,
    conversation_history=None,
) -> dict:
    payload = {
        "question": question,
        "include_demo_updates": (
            os.getenv("ALLOW_ADVISOR_EMAIL_DEMO") == "1"
        ),
    }
    if advisor_id:
        payload["advisor_id"] = advisor_id

        from backend.conversation_context import prepare_conversation_context

        payload["conversation_history"] = prepare_conversation_context(
            conversation_history or []
        )
    try:
        response = requests.post(
            API_URL,
            json=payload,
            timeout=130,
        )
        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict) or not isinstance(
            data.get("answer"), str
        ):
            raise ValueError("Invalid API response format")

        sources = data.get("sources", [])

        if not isinstance(sources, list):
            sources = []

        return {
            "answer": data["answer"],
            "sources": sources,
            "status": data.get("status", "unknown"),
            "decision_status": data.get("decision_status"),
            "category": data.get("category"),
            "category_reason": data.get("category_reason"),
            "referrals": data.get("referrals", []),
            "missing_citations": data.get("missing_citations", False),
            "invalid_citations": data.get("invalid_citations", []),
        }

    except (requests.exceptions.RequestException, ValueError) as e:
        return {
            "answer": (
                "⚠️ Unable to get an AI response from the backend.\n\n"
                f"Error: {type(e).__name__}: {e}\n\n"
                "Please check whether FastAPI and Ollama "
                "are running."
            ),
            "sources": [],
            "status": "error",
        }


# ----------------------------------
# Sidebar
# ----------------------------------
with st.sidebar:
    st.markdown("### USC Trojan Guide")
    st.caption("Academic Advising Assistant")
    st.divider()

    st.markdown("**Recent Chats**")

    for chat_id, chat_data in reversed(
        list(st.session_state.chats.items())
    ):
        is_active = (
            chat_id == st.session_state.active_chat_id
        )

        title = chat_data["title"]

        if len(title) > 23:
            title = title[:23] + "..."

        created_at = chat_data.get("created_at")
        date_prefix = ""

        if created_at:
            date_label = (
                datetime.fromisoformat(created_at)
                .astimezone(APP_TIMEZONE)
                .strftime("%m/%d")
            )
            date_prefix = f"{date_label} · "

        if st.button(
            f"💬{date_prefix} {title}",
            key=f"chat_{chat_id}",
            use_container_width=True,
            type="primary" if is_active else "secondary",
        ):
            open_chat(chat_id)
            st.rerun()

    st.divider()
    st.caption("EE542 Final Project · Fall 2026")
    st.caption("Ellie, Jia, Isabel")

    st.divider()


# ----------------------------------
# Main Header and Conversation Mode
# ----------------------------------
chat = current_chat()
chat.setdefault("mode", "Fast")
chat.setdefault("advisor_id", None)
logo_html = ""
if LOGO_PATH.is_file():
    logo_data = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    logo_html = (
        f'<img src="data:image/png;base64,{logo_data}" alt="USC logo" '
        'style="width:64px;height:auto;flex-shrink:0;">'
    )
title_col, mode_col, new_chat_col = st.columns(
    [1.5, 1.1, 0.55],
    gap="medium",
    vertical_alignment="center",
)

with title_col:
    st.html(f"""
        <div style="display:flex;align-items:center;gap:14px;">
            {logo_html}
            <div style="min-width:0;">
                <h1 style="margin:0;color:#990000;
                    font-size:clamp(1.4rem,2.5vw,2rem);line-height:1.2;">
                    USC Trojan Guide
                </h1>
                <p style="margin:8px 0 0;color:#808080;
                    font-size:14px;line-height:1.4;">
                    Your AI-powered Academic Advising Assistant
                </p>
            </div>
        </div>
    """)

with mode_col:
    if chat["messages"]:
        mode = chat["mode"]
        st.html(f'''
            <div class="usc-current-mode" role="status">
                <span class="usc-current-mode-label">Mode:</span>
                <span class="usc-current-mode-value">{escape(mode)}</span>
            </div>
        ''')
    else:
        with st.container(key="chat_mode_switch"):
            mode = st.segmented_control(
                "Chat mode",
                ["Fast", "Personal Advisor"],
                selection_mode="single",
                default=chat["mode"],
                required=True,
                key=f"mode_{st.session_state.active_chat_id}",
                label_visibility="collapsed",
                width="stretch",
            )

with new_chat_col:
    st.button(
        "New Chat",
        icon=":material/add:",
        key="new_chat_button",
        width="stretch",
        type="primary",
        on_click=new_chat,
    )

chat["mode"] = mode
selected_profile = get_profile(chat.get("advisor_id")) if mode == "Personal Advisor" else None
if mode == "Personal Advisor":
    has_personal_answer = bool(
        chat["messages"]
        and chat["messages"][-1].get("role") == "assistant"
        and chat["messages"][-1].get("mode") == "Personal Advisor"
    )
    if selected_profile:
        with st.container(
            horizontal=True,
            vertical_alignment="center",
            gap="small",
            key=f"advisor_identity_initial_{st.session_state.active_chat_id}",
        ):
            advisor_label = (
                f"{selected_profile['name']} · AI assistant · "
                f"{selected_profile['style_label']}"
            )
            st.html(
                '<div style="color:#000000 !important;'
                'font-size:0.875rem;line-height:1.4;'
                'min-height:28px;display:flex;align-items:center;">'
                f'<span><strong>{escape(selected_profile["name"])}</strong>'
                ' · AI assistant · '
                f'{escape(selected_profile["style_label"])}</span></div>',
                width="content",
            )
            if not has_personal_answer and st.button(
                "Change advisor", key="change_initial_advisor", width="content"
            ):
                chat["show_advisors"] = not chat.get("show_advisors", False)

    if selected_profile is None or (
        not has_personal_answer and chat.get("show_advisors")
    ):
        st.subheader("Find your advisor", anchor=False)
        st.caption(
            "Choose the advisor whose AI assistant "
            "you would like to chat with."
        )
        chosen = render_advisor_picker(
            f"chat_{st.session_state.active_chat_id}",
            chat.get("advisor_id"),
        )
        if chosen:
            chat["advisor_id"] = chosen
            chat["show_advisors"] = False
            st.rerun()
else:
    st.caption(
        "Concise, neutral answers. "
        "You can request an advisor's review when needed."
    )

can_send = mode == "Fast" or selected_profile is not None


# ----------------------------------
# Suggested Questions
# ----------------------------------
st.markdown("**Suggested Questions**")

example_questions = [
    (
        "Spring 2027 EE Courses",
        "What EE courses are offered in Spring 2027?",
    ),
    (
        "International Student Enrollment",
        "What is USC's minimum full-time enrollment for "
        "international graduate students?",
    ),
    (
        "D-Clearance Guidance",
        "How does D-Clearance work?",
    ),
]

columns = st.columns(3, gap="small")
selected_question = None

for i, (label, question) in enumerate(example_questions):
    with columns[i]:
        if st.button(
            label,
            key=f"example_{i}",
            disabled=not can_send,
            use_container_width=True,
        ):
            selected_question = question

st.divider()


# ----------------------------------
# Current Conversation
# ----------------------------------
chat = current_chat()
messages = chat["messages"]


# ----------------------------------
# Welcome Message for Empty Chats
# ----------------------------------
if not messages:
    st.subheader(
        "How can I help you today?",
        anchor=False,
    )

    st.write(
        "Explore USC courses, understand academic "
        "requirements, and plan your studies "
        "around your career goals."
    )


# ----------------------------------
# Display Chat History + Source Chips
# ----------------------------------
for message_index, message in enumerate(messages):
    is_latest_answer = (
        message["role"] == "assistant"
        and message_index == len(messages) - 1
    )
    can_change_advisor = mode == "Personal Advisor" and is_latest_answer
    review_prefix = f"review_{st.session_state.active_chat_id}_{message_index}"
    if message["role"] == "assistant":
        avatar = (
            advisor_avatar(message.get("advisor_id"), ASSISTANT_AVATAR)
            if message.get("mode") == "Personal Advisor" else ASSISTANT_AVATAR
        )
    else:
        avatar = USER_AVATAR

    with st.chat_message(
        message["role"],
        avatar=avatar,
    ):
        content = message["content"]

        if message["role"] == "assistant":
            if message.get("mode") == "Personal Advisor":
                speaker = get_profile(message.get("advisor_id"))
                with st.container(
                    horizontal=True,
                    vertical_alignment="center",
                    gap="small",
                    key=f"advisor_identity_{st.session_state.active_chat_id}_{message_index}",
                ):
                    speaker_label = (
                        f"{speaker['name']} · AI assistant"
                        if speaker else "AI assistant"
                    )
                    st.html(
                        '<div style="color:#000000 !important;'
                        'font-size:0.875rem;line-height:1.4;'
                        'min-height:28px;display:flex;align-items:center;">'
                        f'<span style="font-weight:600;">{escape(speaker_label)}</span></div>',
                        width="content",
                    )
                    if can_change_advisor and st.button(
                        "Change advisor",
                        key=f"{review_prefix}_change",
                        width="content",
                    ):
                        message["show_advisor_picker"] = not message.get(
                            "show_advisor_picker", False
                        )
            if message.get("status") == "ui_demo":
                st.caption("Demo conversation")
            content, sources = prepare_display_citations(
                content, message.get("sources")
            )
            display_assistant_answer(
                content,
                state_key=(
                    f"{st.session_state.active_chat_id}"
                    f"_{message_index}"
                ),
            )
        else:
            st.markdown(content)

        if message["role"] == "assistant":
            status = message.get("status", "unknown")

            if not isinstance(sources, list):
                sources = []

            source_chips = []
            advisor_sources = []

            for i, source in enumerate(sources, start=1):
                if not isinstance(source, dict):
                    continue

                if source.get("source_type") == "advisor_email":
                    advisor_sources.append((i, source))
                    source_chips.append(("advisor", (i, source)))
                    continue

                # Syllabi: one non-clickable citation per document.
                if source.get("source_type") == "syllabus":
                    title = str(
                        source.get("title") or "Course syllabus"
                    )
                    course = str(
                        source.get("course_code") or "Syllabus"
                    )
                    term = str(source.get("term_code") or "")
                    instructor = source.get("instructor")

                    seasons = {
                        "1": "Spring",
                        "2": "Summer",
                        "3": "Fall",
                    }

                    if (
                        len(term) == 5
                        and term[:4].isdigit()
                        and term[-1] in seasons
                    ):
                        semester = (
                            f"{seasons[term[-1]]} {term[:4]}"
                        )
                    else:
                        semester = "Semester unknown"


                    label = f"{course} | {semester} Syllabus"

                    if instructor:
                        label += f" | Prof. {instructor}"

                    section = source.get("section_label")

                    if section and section != "Unspecified":
                        label += f" | Section {section}"


                    source_chips.append(("html",
                        f'<span class="usc-source-chip usc-syllabus-chip" '
                        f'title="{escape(title, quote=True)}">'
                        f'{escape(label)}</span>'
                    ))

                    continue

                # Courses and policies: clickable links.
                url = source.get("url")

                if not isinstance(url, str):
                    continue

                try:
                    parsed = urlparse(url)

                    if (
                        parsed.scheme not in ("http", "https")
                        or not parsed.hostname
                    ):
                        continue

                except ValueError:
                    continue

                title = str(
                    source.get("title") or f"Source {i}"
                )

                label = (
                    title[:21] + "..."
                    if len(title) > 22
                    else title
                )

                source_chips.append(("html",
                    f'<a class="usc-source-chip" '
                    f'href="{escape(url, quote=True)}" '
                    f'title="{escape(title, quote=True)}" '
                    f'target="_blank" '
                    f'rel="noopener noreferrer">'
                    f'&#8599; {escape(label)}</a>'
                ))

            if source_chips or advisor_sources:
                row_key = (
                    f"source_row_"
                    f"{st.session_state.active_chat_id}_{message_index}"
                )

                with st.container(
                    key=row_key,
                    horizontal=True,
                    vertical_alignment="center",
                    gap="small",
                ):
                    st.html(
                        '<span class="usc-sources-label">Sources</span>',
                        width="content",
                    )

                    for chip_type, chip in source_chips:
                        if chip_type == "html":
                            st.html(chip, width="content")
                            continue

                        source_index, source = chip
                        state_key = (
                            f"advisor_notice_"
                            f"{st.session_state.active_chat_id}_"
                            f"{message_index}_{source_index}"
                        )

                        is_open = st.session_state.get(state_key, False)

                        st.button(
                            "▴ Advisor update" if is_open else "▾ Advisor update",
                            key=f"{state_key}_button",
                            on_click=toggle_answer,
                            args=(state_key,),
                        )

                # Show notice details BELOW the source row.
                for source_index, source in advisor_sources:
                    state_key = (
                        f"advisor_notice_"
                        f"{st.session_state.active_chat_id}_"
                        f"{message_index}_{source_index}"
                    )

                    if st.session_state.get(state_key, False):
                        title = (
                            source.get("notice_title")
                            or "Advising update"
                        )

                        st.markdown(f"**{escape(str(title))}**")

                        notice_text = (
                            source.get("notice_text")
                            or "Notice content is unavailable."
                        )

                        if source.get("is_demo"):
                            notice_text = re.sub(
                                r"^DEMO ONLY\.\s*",
                                "",
                                notice_text,
                                flags=re.IGNORECASE,
                            )

                        st.write(notice_text)

            elif (
                status not in ("demo", "error")
                and message.get("sources")
            ):
                st.caption(
                    "No supporting sources available yet."
                )

            original_question = next(
                (item["content"] for item in reversed(messages[:message_index]) if item["role"] == "user"),
                "",
            )
            if original_question:
                review_context = [
                    {"role": item["role"], "content": item["content"]}
                    for item in messages[:message_index + 1]
                ]
                render_review_request(
                    message,
                    original_question,
                    review_context,
                    review_prefix,
                    allow_advisor_change=can_change_advisor,
                )

    if can_change_advisor:
        if message.get("show_advisor_picker"):
            with st.container(border=True):
                st.markdown("**Choose your advisor**")
                chosen = render_advisor_picker(
                    f"{review_prefix}_change_picker", chat.get("advisor_id")
                )
                if chosen:
                    chat["advisor_id"] = chosen
                    if message.get("review_open") and not message.get("review_request"):
                        message["review_advisor_id"] = chosen
                    message["show_advisor_picker"] = False
                    st.rerun()

        current_advisor = get_profile(chat.get("advisor_id"))
        if current_advisor:
            st.caption(f"Current advisor: {current_advisor['name']}")


# ----------------------------------
# Chat Input
# ----------------------------------
with st.bottom:
    user_input = st.chat_input(
        "Ask your question..." if can_send else "Choose an advisor above to start chatting...",
        disabled=not can_send,
    )

    st.caption(
        "⚠️ AI responses may be inaccurate. "
        "Please confirm important information with official USC sources."
    )

prompt = (user_input or selected_question) if can_send else None

if prompt:
    chat["show_advisors"] = False
    if not messages:
        chat["title"] = (
            prompt[:35] + "..."
            if len(prompt) > 35
            else prompt
        )

    messages.append({
        "role": "user",
        "content": prompt,
    })

    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(prompt)

    response_advisor_id = chat.get("advisor_id") if mode == "Personal Advisor" else None
    with st.spinner("USC Trojan Guide is thinking..."):
        result = get_api_response(
            prompt,
            response_advisor_id,
            conversation_history=messages[:-1],
        )

    messages.append({
        "role": "assistant",
        "content": result["answer"],
        "sources": result["sources"],
        "status": result["status"],
        "decision_status": result.get("decision_status"),
        "category": result.get("category"),
        "category_reason": result.get("category_reason"),
        "referrals": result.get("referrals", []),
        "missing_citations": result.get("missing_citations", False),
        "invalid_citations": result.get("invalid_citations", []),
        "mode": mode,
        "advisor_id": response_advisor_id,
    })

    st.rerun()