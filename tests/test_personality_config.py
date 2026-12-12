import unittest
from copy import deepcopy

from backend.personality_config import (
    load_personality_config,
    validate_config,
    get_personality,
    get_shared_constraints,
    list_personalities,
)


class TestPersonalityConfig(unittest.TestCase):

    def test_configuration_is_valid(self):
        config = load_personality_config()
        self.assertEqual(validate_config(config), config)

    def test_existing_advisors(self):
        self.assertTrue({
            "daniel-brooks",
            "jennie-park",
            "arjun-patel",
        }.issubset(list_personalities()))

    def test_distinct_archetypes(self):
        archetypes = [
            get_personality(advisor)["archetype"]
            for advisor in list_personalities()
        ]
        self.assertEqual(len(archetypes), len(set(archetypes)))

    def test_unknown_advisor(self):
        self.assertIsNone(get_personality("unknown-advisor"))

    def test_profile_mutation_isolated(self):
        profile = get_personality("daniel-brooks")
        profile["traits"].clear()
        self.assertTrue(get_personality("daniel-brooks")["traits"])

    def test_config_mutation_isolated(self):
        config = load_personality_config()
        config["profiles"].clear()
        self.assertTrue(load_personality_config()["profiles"])

    def test_constraints_mutation_isolated(self):
        constraints = get_shared_constraints()
        constraints.clear()
        self.assertTrue(get_shared_constraints())

    def test_invalid_schema(self):
        config = load_personality_config()
        config["schema_version"] = 999
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_missing_traits(self):
        config = load_personality_config()
        del config["profiles"]["daniel-brooks"]["traits"]
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_invalid_communication(self):
        config = load_personality_config()
        config["profiles"]["daniel-brooks"]["communication"] = {}
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_empty_profiles(self):
        config = load_personality_config()
        config["profiles"] = {}
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_additional_advisor_supported(self):
        config = load_personality_config()
        profile = deepcopy(config["profiles"]["daniel-brooks"])
        profile["archetype"] = "Reflective guide"
        config["profiles"]["new-advisor"] = profile
        validated = validate_config(config)
        self.assertIn("new-advisor", validated["profiles"])


if __name__ == "__main__":
    unittest.main()
