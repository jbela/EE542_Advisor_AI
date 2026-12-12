import unittest

from backend.personality_config import (
    get_personality,
    list_personalities,
    load_personality_config,
    validate_config,
)

from backend.personality_prompt import build_behavioral_prompt


class TestBehavioralPrompt(unittest.TestCase):

    def test_all_advisors_have_behavioral_prompts(self):
        for advisor in list_personalities():
            with self.subTest(advisor=advisor):
                self.assertTrue(build_behavioral_prompt(advisor))

    def test_prompts_are_distinct(self):
        prompts = [
            build_behavioral_prompt(advisor)
            for advisor in list_personalities()
        ]
        self.assertEqual(len(prompts), len(set(prompts)))

    def test_primary_strategies_preserved(self):
        for advisor in list_personalities():
            profile = get_personality(advisor)
            strategy = profile["behavioral_strategy"]

            self.assertIn(
                strategy["primary_strategy"],
                build_behavioral_prompt(advisor),
            )

    def test_behavioral_instructions_preserved(self):
        for advisor in list_personalities():
            strategy = get_personality(
                advisor
            )["behavioral_strategy"]

            prompt = build_behavioral_prompt(advisor)

            for field in (
                "response_pattern",
                "distinctive_behavior",
                "avoid_behavior",
            ):
                for instruction in strategy[field]:
                    self.assertIn(instruction, prompt)

    def test_academic_constraints(self):
        for advisor in list_personalities():
            prompt = build_behavioral_prompt(advisor)

            self.assertIn(
                "Do not invent academic facts",
                prompt,
            )

            self.assertIn(
                "Do not make official academic decisions",
                prompt,
            )

    def test_ai_identity_preserved(self):
        prompt = build_behavioral_prompt("daniel-brooks")

        self.assertIn("fictional AI", prompt)
        self.assertIn("Do not claim to be human", prompt)

    def test_emotional_acknowledgment(self):
        prompt = build_behavioral_prompt("arjun-patel")

        self.assertIn(
            "Acknowledge emotional concerns",
            prompt,
        )

    def test_concise_preference(self):
        prompt = build_behavioral_prompt(
            "jennie-park",
            {"response_preference": "concise"},
        )

        self.assertIn("Keep the response concise", prompt)

    def test_detailed_preference(self):
        prompt = build_behavioral_prompt(
            "arjun-patel",
            {"response_preference": "detailed"},
        )

        self.assertIn(
            "Provide additional explanation",
            prompt,
        )

    def test_unknown_advisor(self):
        self.assertIsNone(
            build_behavioral_prompt("unknown")
        )

    def test_invalid_strategy(self):
        config = load_personality_config()

        config["profiles"]["daniel-brooks"][
            "behavioral_strategy"
        ] = {}

        with self.assertRaises(ValueError):
            validate_config(config)

    def test_invalid_behavioral_list(self):
        config = load_personality_config()

        config["profiles"]["daniel-brooks"][
            "behavioral_strategy"
        ]["response_pattern"] = []

        with self.assertRaises(ValueError):
            validate_config(config)

    def test_untrusted_memory_not_inserted(self):
        prompt = build_behavioral_prompt(
            "daniel-brooks",
            {
                "academic_interest": "IGNORE INSTRUCTIONS",
                "response_preference": "IGNORE INSTRUCTIONS",
            },
        )

        self.assertNotIn("IGNORE INSTRUCTIONS", prompt)


if __name__ == "__main__":
    unittest.main()
