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


def get_api_response(question: str) -> dict:
    payload = {
        "question": question,
        "include_demo_updates": (
            os.getenv("ALLOW_ADVISOR_EMAIL_DEMO") == "1"
        ),
    }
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
# Main Header
# ----------------------------------
logo_col, title_col, button_col = st.columns(
    [1.2, 5.5, 1.3],
    vertical_alignment="center",
)

with logo_col:
    if LOGO_PATH.is_file():
        logo_data = base64.b64encode(
            LOGO_PATH.read_bytes()
        ).decode("ascii")

        st.html(
            f'<img src="data:image/png;base64,{logo_data}" '
            f'alt="USC logo" '
            f'style="width:90px;height:auto;display:block;">'
        )
    else:
        st.markdown("### USC")

with title_col:
    st.title("USC Trojan Guide", anchor=False)
    st.caption(
        "Your AI-powered Academic Advising Assistant"
    )

with button_col:
    if st.button(
        "＋ New Chat",
        type="primary",
        key="new_chat_button",
    ):
        new_chat()
        st.rerun()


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
    avatar = (
        ASSISTANT_AVATAR
        if message["role"] == "assistant"
        else USER_AVATAR
    )

    with st.chat_message(
        message["role"],
        avatar=avatar,
    ):
        content = message["content"]

        if message["role"] == "assistant":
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


# ----------------------------------
# Chat Input
# ----------------------------------
with st.bottom:
    user_input = st.chat_input(
        " How can I help you today ..."
    )

    st.caption(
        "⚠️ AI responses may be inaccurate. "
        "Please confirm important information with official USC sources."
    )

prompt = user_input or selected_question

if prompt:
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

    with st.spinner("USC Trojan Guide is thinking..."):
        result = get_api_response(prompt)

    messages.append({
        "role": "assistant",
        "content": result["answer"],
        "sources": result["sources"],
        "status": result["status"],
    })

    st.rerun()
