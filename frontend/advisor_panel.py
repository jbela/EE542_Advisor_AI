"""Advisor selection and review-request UI previews; no messages are sent."""
import base64
import json
import re
from html import escape
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent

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

def render_review_request(
    message, question, context, prefix,
    allow_advisor_change=False,
):
    saved = message.get('review_preview')
    if saved:
        with st.container(border=True):
            st.markdown('**Demo · Waiting for advisor review**')
            st.write(f"**Reviewer:** {saved['advisor_name']}")
            st.write(f"**Question:** {saved['question']}")
            st.caption(f"Email notification: {saved['reply_email']}" if saved['reply_email'] else 'Email notification: off')
            with st.expander('Conversation context'):
                for item in saved['context']:
                    st.write(f"{item['role'].title()}: {item['content']}")
            if st.button('Edit request', key=f'{prefix}_edit'):
                st.session_state[f'{prefix}_route'] = (
                    'Any available advisor' if saved['advisor_id'] == 'any' else 'Choose an advisor'
                )
                st.session_state[f'{prefix}_target'] = saved['advisor_id']
                st.session_state[f'{prefix}_notify'] = bool(saved['reply_email'])
                st.session_state[f'{prefix}_email'] = (saved['reply_email'] or '').removesuffix('@usc.edu')
                message.pop('review_preview', None)
                message['review_open'] = True
                st.rerun()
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
                st.caption('No preference for a specific advisor.')
            else:
                target = st.session_state.get(f'{prefix}_target')
                chosen = render_advisor_picker(f'{prefix}_picker', target)
                if chosen:
                    st.session_state[f'{prefix}_target'] = chosen
                    target = chosen
                selected = get_profile(target)
                target_name = selected['name'] if selected else None
        notify = st.checkbox('Notify me by email', key=f'{prefix}_notify')
        reply_email = None
        if notify:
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
                    )
                with domain_col:
                    st.html(
                        '<div style="height:40px;display:flex;'
                        'align-items:center;white-space:nowrap;">'
                        '@usc.edu</div>'
                    )
            reply_email = build_reply_email(username)
        with st.container(horizontal=True, gap='small'):
            submit = st.button('Request review', key=f'{prefix}_submit', type='primary',
                               disabled=not target_name, width=130)
            cancel = st.button(
                "Cancel", key=f"{prefix}_cancel", width=130
            )
        if submit:
            if notify and reply_email is None:
                st.warning('Enter a valid USC email username, without @usc.edu.')
            else:
                message['review_preview'] = {'advisor_id': target, 'advisor_name': target_name,
                    'question': question, 'context': context, 'reply_email': reply_email if notify else None}
                st.rerun()
        if cancel:
            message['review_open'] = False
            st.rerun()
        if chosen:
            st.rerun()