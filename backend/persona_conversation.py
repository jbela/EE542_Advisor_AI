"""Handle standalone student context updates without academic retrieval."""

import re

from backend.student_memory import extract_student_memory


ACKNOWLEDGMENTS = {
    "daniel-brooks": {
        "academic_level": "Thanks for sharing! I'll keep your academic level in mind.",
        "academic_interest": "That's helpful to know! We can explore courses related to your interests.",
        "career_goal": "Thanks for telling me about your career goals! We can keep them in mind as we explore your options.",
        "concise": "Sure thing! I'll keep the extra commentary short.",
        "detailed": "Absolutely! I'll keep your preference for detailed explanations in mind.",
        "clear": "Sure! I'll stop using the requested information from our recent conversation.",
        "greeting": "Hi there! What can I help you with today?",
        "thanks": "You're welcome! Happy to help.",
    },
    "jennie-park": {
        "academic_level": "Thank you for sharing that. We can keep your academic level in mind as we work through your options.",
        "academic_interest": "That's helpful to know. We can organize your course exploration around your stated interests.",
        "career_goal": "Thank you for sharing your career goal. We can keep it in mind when discussing your academic options.",
        "concise": "Of course. I'll keep the extra commentary concise while preserving important academic details.",
        "detailed": "Of course. I'll keep your preference for detailed explanations in mind.",
        "clear": "Of course. I'll stop using the requested information from our recent conversation.",
        "greeting": "Hello! How can I help you with your academic questions today?",
        "thanks": "You're very welcome. I'm happy to help.",
    },
    "arjun-patel": {
        "academic_level": "Understood. We'll use your stated academic level when exploring relevant courses.",
        "academic_interest": "Understood. We can focus course exploration on your stated interests.",
        "career_goal": "Understood. We can keep your career objective in mind when exploring academic options.",
        "concise": "Understood. I'll keep the extra commentary brief.",
        "detailed": "Understood. I'll keep your preference for detailed explanations in mind.",
        "clear": "Understood. I won't use the requested information from our recent conversation.",
        "greeting": "Hi! What academic question can I help you with?",
        "thanks": "You're welcome. Happy to help you move forward.",
    },
}


SOCIAL_RESPONSES = {
    "daniel-brooks": {
        "frustration": "Sorry I missed what you meant. What should we focus on instead?",
        "overwhelmed": "That sounds like a lot to juggle. What's been the toughest part lately? We can figure out where to start together.",
        "self_doubt": "Graduate school can be tough, and struggling doesn't mean you don't belong. What's been making you doubt yourself?",
        "uncertainty": "You don't have to have everything figured out yet! What kinds of projects or subjects have you enjoyed most?",
        "interest": "Nice! We can explore {interest} together.",
        "correction": "Absolutely! Let's shift our focus to {interest}.",
        "memory": "Here's what you've shared with me so far:",
    },
    "jennie-park": {
        "frustration": "I'm sorry I misunderstood. Could you tell me which part I missed? We can work through it together.",
        "overwhelmed": "That sounds challenging. We can break things into manageable steps. Which responsibility is causing you the most stress right now?",
        "self_doubt": "I'm sorry you're feeling this way. Academic challenges do not define your abilities. Would you like to talk through what has been difficult?",
        "uncertainty": "It's okay to be uncertain. We can begin by identifying your interests, strengths, and preferred career paths.",
        "interest": "Thank you for sharing that. We can organize your course exploration around {interest}.",
        "correction": "Of course. We can adjust your academic exploration to focus on {interest}.",
        "memory": "Here is a summary of the information you've shared:",
    },
    "arjun-patel": {
        "frustration": "Thanks for telling me. What is the main issue you want me to address?",
        "overwhelmed": "Let's identify your biggest pressure point first. Is it coursework, deadlines, or something else?",
        "self_doubt": "Struggling with difficult material doesn't establish that you lack ability. Let's identify the specific challenge and work on it.",
        "uncertainty": "Start with your interests and strengths. Which technical problems do you most enjoy solving?",
        "interest": "Great. We'll focus on {interest} when exploring your options.",
        "correction": "Understood. We'll shift our focus to {interest}.",
        "memory": "Here's the student context I'm currently using:",
    },
}


CLEAR_COMMANDS = {
    "forget my preferences",
    "forget everything i told you",
    "clear my student memory",
    "forget my academic interests",
    "forget my academic interest",
    "clear my academic interests",
    "forget my career goal",
    "forget my career goals",
    "forget my academic level",
    "forget my response preference",
    "reset my response preferences",
}


def answer_conversation_message(advisor_id, question, history=None):
    voice = ACKNOWLEDGMENTS.get(advisor_id)

    if voice is None:
        return None

    normalized = question.strip().lower()
    normalized = normalized.replace("\u2019", "'")
    normalized = normalized.rstrip(".!").strip()
    normalized = " ".join(normalized.split())

    if normalized in {"hi", "hello", "hey", "good morning", "good afternoon"}:
        return voice["greeting"]

    social = SOCIAL_RESPONSES[advisor_id]

    if normalized in {
        "thanks",
        "thank you",
        "thank you so much",
        "thank you, i really appreciate your help",
        "thanks, i really appreciate your help",
    }:
        return voice["thanks"]

    if normalized in {
        "i feel like you're not really understanding me",
        "you're not understanding me",
        "you misunderstood me",
    }:
        return social["frustration"]

    if normalized in {
        "honestly, i'm feeling overwhelmed with graduate school",
        "i'm feeling overwhelmed with graduate school",
        "i'm feeling overwhelmed",
        "i feel overwhelmed",
    }:
        return social["overwhelmed"]

    if normalized in {
        "i'm worried that i'm not smart enough for this program",
        "i don't think i'm smart enough for this program",
    }:
        return social["self_doubt"]

    if normalized in {
        "i don't know what i want to do after graduation",
        "i'm not sure what i want to do after graduation",
    }:
        return social["uncertainty"]

    if re.fullmatch(
        r"what do you (?:still )?(?:remember|know) about me"
        r"(?: (?:now|so far|currently|at this point))?",
        normalized.rstrip("?"),
    ):
        memory = extract_student_memory(history or [])
        labels = {
            "academic_level": "Academic level",
            "academic_interest": "Academic interest",
            "career_goal": "Career goal",
            "response_preference": "Response preference",
        }
        details = [
            f"- {labels[key]}: {value}"
            for key, value in memory.items()
            if value
        ]

        if not details:
            return "I don't have any student preferences recorded in our recent conversation."

        return social["memory"] + "\n\n" + "\n".join(details)

    if normalized in CLEAR_COMMANDS:
        return (
            voice["clear"]
            + " This does not delete the original chat messages."
        )

    current = extract_student_memory([], question)

    if current["academic_level"]:
        return voice["academic_level"]

    if current["academic_interest"]:
        previous = extract_student_memory(history or [])
        interest = current["academic_interest"]
        old_interest = previous["academic_interest"]

        kind = (
            "correction"
            if old_interest and old_interest.lower() != interest.lower()
            else "interest"
        )

        return social[kind].format(interest=interest)

    if current["career_goal"]:
        return voice["career_goal"]

    preference = current["response_preference"]

    if preference in ("concise", "detailed"):
        return voice[preference]

    previous = extract_student_memory(history or [])
    updated = extract_student_memory(history or [], question)

    if previous != updated:
        return voice["clear"]

    return None
