"""Load configurable advisor personality profiles."""

import json
from functools import lru_cache
from pathlib import Path
from copy import deepcopy


CONFIG_PATH = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "advisor_personalities.json"
)

LIST_FIELDS = (
    "traits",
    "advising_approach",
    "emotional_approach",
    "avoid",
)

COMMUNICATION_FIELDS = (
    "formality",
    "warmth",
    "directness",
    "structure",
    "verbosity",
)


def _valid_string(value):
    return isinstance(value, str) and bool(value.strip())


def _valid_list(value):
    return (
        isinstance(value, list)
        and bool(value)
        and all(_valid_string(item) for item in value)
    )


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError("Personality configuration must be an object.")

    if config.get("schema_version") != 1:
        raise ValueError("Unsupported personality schema version.")

    if not _valid_list(config.get("shared_constraints")):
        raise ValueError("Invalid shared personality constraints.")

    profiles = config.get("profiles")

    if not isinstance(profiles, dict) or not profiles:
        raise ValueError("No personality profiles configured.")

    for advisor_id, profile in profiles.items():
        if not _valid_string(advisor_id):
            raise ValueError("Invalid advisor ID.")

        if not isinstance(profile, dict):
            raise ValueError(f"Invalid profile: {advisor_id}")

        if not _valid_string(profile.get("archetype")):
            raise ValueError(f"Missing archetype: {advisor_id}")

        for field in LIST_FIELDS:
            if not _valid_list(profile.get(field)):
                raise ValueError(f"Invalid {field}: {advisor_id}")

        communication = profile.get("communication")

        if not isinstance(communication, dict):
            raise ValueError(f"Invalid communication: {advisor_id}")

        for field in COMMUNICATION_FIELDS:
            if not _valid_string(communication.get(field)):
                raise ValueError(
                    f"Invalid communication field {field}: {advisor_id}"
                )

        strategy = profile.get("behavioral_strategy")

        if strategy is not None:
            if not isinstance(strategy, dict):
                raise ValueError(
                    f"Invalid behavioral strategy: {advisor_id}"
                )

            if not _valid_string(strategy.get("primary_strategy")):
                raise ValueError(
                    f"Invalid primary strategy: {advisor_id}"
                )

            for field in (
                "response_pattern",
                "distinctive_behavior",
                "avoid_behavior",
            ):
                if not _valid_list(strategy.get(field)):
                    raise ValueError(
                        f"Invalid behavioral field {field}: {advisor_id}"
                    )

        presentation = profile.get("academic_presentation")

        if presentation is not None:
            if not isinstance(presentation, dict):
                raise ValueError(
                    f"Invalid academic presentation: {advisor_id}"
                )

            for context, style in presentation.items():
                if context not in (
                    "found",
                    "planning",
                    "stressed",
                    "satisfied",
                    "not_satisfied",
                    "clarification",
                    "unverified",
                    "escalation",
                ):
                    raise ValueError(
                        f"Invalid academic context: {context}"
                    )

                if not isinstance(style, dict):
                    raise ValueError(
                        f"Invalid academic style: {advisor_id}"
                    )

                position = style.get("position")
                phrases = style.get("phrases")

                if position not in ("before", "after", "none"):
                    raise ValueError(
                        f"Invalid presentation position: {advisor_id}"
                    )

                if not isinstance(phrases, list):
                    raise ValueError(
                        f"Invalid presentation phrases: {advisor_id}"
                    )

                if position == "none":
                    if phrases:
                        raise ValueError(
                            f"Unexpected presentation phrases: {advisor_id}"
                        )

                elif not _valid_list(phrases):
                    raise ValueError(
                        f"Missing presentation phrases: {advisor_id}"
                    )

    return config


@lru_cache(maxsize=1)
def _load_config():
    config = json.loads(
        CONFIG_PATH.read_text(encoding="utf-8")
    )
    return validate_config(config)


def load_personality_config():
    return deepcopy(_load_config())


def get_personality(advisor_id):
    profile = _load_config()["profiles"].get(advisor_id)
    return deepcopy(profile) if profile is not None else None


def get_shared_constraints():
    return list(_load_config()["shared_constraints"])


def list_personalities():
    return tuple(_load_config()["profiles"])


def clear_personality_cache():
    _load_config.cache_clear()
