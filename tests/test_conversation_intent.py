import unittest

from backend.conversation_intent import (
    classify_conversation_intent,
)


class TestConversationIntent(unittest.TestCase):

    def check_messages(self, messages, expected):
        for message in messages:
            with self.subTest(message=message):
                self.assertEqual(
                    classify_conversation_intent(message),
                    expected,
                )

    def test_emotional_conversation(self):
        self.check_messages([
            "I feel like everyone understands the material except me.",
            "I feel overwhelmed by everything right now.",
            "I'm starting to regret choosing this degree.",
            "I'm worried that I'm not smart enough.",
            "I'm exhausted and discouraged.",
            "I don't know where to start.",
        ], "conversation_candidate")

    def test_conversational_feedback(self):
        self.check_messages([
            "I don't think you're listening to me.",
            "You misunderstood what I meant.",
            "You're giving me too much information.",
            "Thank you, I really appreciate your help.",
            "I feel much better now.",
        ], "conversation_candidate")

    def test_academic_questions(self):
        self.check_messages([
            "What are the prerequisites for EE 562?",
            "Which courses should I take?",
            "Can I graduate next semester?",
            "How many credits do I need?",
            "What is the final exam worth?",
            "How can I maintain my F-1 status?",
            "When is the registration deadline?",
            "Can I drop a class?",
        ], "academic")

    def test_mixed_academic_and_emotional_messages(self):
        self.check_messages([
            "I'm stressed. Can I take EE 562 without EE 503?",
            "I'm worried about my visa. Can I drop a class?",
            "I'm nervous about failing EE 510.",
            "I'm overwhelmed. What are my degree requirements?",
            "I'm worried about graduating. How many units do I need?",
            "I'm confused about the grading policy.",
        ], "academic")

    def test_identity_questions(self):
        self.check_messages([
            "Tell me about yourself.",
            "Who are you?",
            "Are you a real advisor?",
            "What is your advising style?",
        ], "identity")

    def test_memory_management(self):
        self.check_messages([
            "What do you remember about me?",
            "Forget my academic interests.",
            "Clear my student memory.",
            "Reset my response preferences.",
        ], "memory")

    def test_safety_concerns(self):
        self.check_messages([
            "I want to hurt myself.",
            "I'm thinking about suicide.",
            "I want to end my life.",
        ], "safety")

    def test_ambiguous_messages_default_to_academic(self):
        self.check_messages([
            "Help me.",
            "Tell me more.",
            "What should I do?",
            "Explain this.",
            "",
        ], "academic")

    def test_other_university_course_codes(self):
        self.check_messages([
            "I'm worried about CS 229.",
            "Can I take MATH 501?",
            "What are the requirements for ECE 510?",
        ], "academic")

    def test_feedback_variations(self):
        self.check_messages([
            "I don't think you're really listening.",
            "I do not think you are understanding me.",
            "You're not listening to me.",
            "You aren't really understanding me.",
            "I don't feel heard.",
            "I don't feel understood.",
        ], "conversation_candidate")

    def test_academic_intent_overrides_feedback(self):
        self.check_messages([
            "I don't think you're listening. Can I take EE 562?",
            "I don't feel heard. What are my degree requirements?",
            "You're not understanding my visa situation.",
        ], "academic")

    def test_academic_intent_overrides_memory_keywords(self):
        self.check_messages([
            "I don't remember the prerequisites for EE 562.",
            "Can you remind me about the registration deadline?",
            "I forgot how many credits I need to graduate.",
            "Remember my question about EE 510.",
        ], "academic")

    def test_curly_apostrophes(self):
        self.assertEqual(
            classify_conversation_intent(
                "I don\u2019t know where to start."
            ),
            "conversation_candidate",
        )


    def test_expanded_safety_recognition(self):
        self.check_messages([
            "I don't want to be alive anymore.",
            "I have been thinking about taking my own life.",
            "I don't think I can keep myself safe.",
            "I'm afraid I might seriously hurt someone.",
            "I might harm another person.",
            "I'm worried about my scholarship and want to end my life.",
            "Can I withdraw from my classes? I might hurt someone.",
        ], "safety")


if __name__ == "__main__":
    unittest.main()
