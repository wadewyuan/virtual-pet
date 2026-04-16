"""
Integration tests for the /stimulus endpoint — real LLM.

These tests validate prompt quality, intent correctness, and first-person
perspective using the actual local llama.cpp server.

Run these manually when tweaking prompts:
    cd pet_brain && uv run pytest tests/test_stimulus_integration.py -v

They auto-skip if localhost:8080 is not available.

Each test runs 3 rounds and requires 2/3 successes to pass, since LLM
responses are non-deterministic. Every round is validated for response
integrity (no truncation, no validation errors).
"""

import httpx
import pytest

LLM_BASE_URL = "http://localhost:8080/v1"
ROUNDS = 3
REQUIRED_SUCCESSES = 2


def _llm_is_available() -> bool:
    try:
        resp = httpx.get(f"{LLM_BASE_URL}/models", timeout=3.0)
        return resp.status_code == 200
    except Exception:
        return False


def _is_response_intact(data: dict) -> bool:
    """
    Verify the response has all required fields with valid types and no
    sign of truncation (e.g., incomplete JSON, cut-off strings).
    """
    try:
        required_str_fields = ["primary_intent", "vocal_expression", "movement_target", "internal_thoughts"]
        for field in required_str_fields:
            if field not in data:
                return False
            val = data[field]
            if not isinstance(val, str):
                return False
            # Empty or single-char strings suggest truncation
            if len(val) < 1:
                return False

        if "intensity" not in data:
            return False
        intensity = data["intensity"]
        if not isinstance(intensity, (int, float)):
            return False
        if not (0.0 <= intensity <= 1.0):
            return False

        # internal_thoughts should have some content
        if len(data["internal_thoughts"].strip()) < 3:
            return False

        return True
    except Exception:
        return False


def _check_positive_stimulus(data: dict) -> bool:
    return (
        data["primary_intent"] in ("play", "investigate")
        and data["intensity"] > 0.5
        and ("user" in data["movement_target"].lower() or data["movement_target"] == "random_wander")
        and "I" in data["internal_thoughts"]
    )


def _check_negative_stimulus(data: dict) -> bool:
    return (
        data["primary_intent"] in ("flee", "ignore")
        and data["intensity"] > 0.5
        and "I" in data["internal_thoughts"]
    )


def _check_moderate_stimulus(data: dict) -> bool:
    return (
        data["primary_intent"] in ("play", "investigate", "ignore")
        and "I" in data["internal_thoughts"]
    )


def _check_tired_pet(data: dict) -> bool:
    return (
        data["primary_intent"] in ("rest", "ignore")
        and data["intensity"] < 0.5
        and "I" in data["internal_thoughts"]
    )


def _check_hungry_pet(data: dict) -> bool:
    return (
        data["primary_intent"] in ("investigate", "play")
        and "I" in data["internal_thoughts"]
    )


def _check_first_person(data: dict) -> bool:
    thoughts = data["internal_thoughts"]
    return (
        ("I" in thoughts or "i" in thoughts.lower())
        and "the pet" not in thoughts.lower()
        and "pet is" not in thoughts.lower()
    )


def _check_memory_injected(data: dict) -> bool:
    return (
        data["primary_intent"] in ("play", "investigate")
        and data["intensity"] > 0.5
        and "I" in data["internal_thoughts"]
    )


def _run_rounds(client, payload, checker_fn, rounds=ROUNDS):
    """
    Run `rounds` POST requests and return (total, successes, intact_responses).
    A round is 'intact' when the response is structurally valid.
    A round is 'success' when it's intact AND `checker_fn` returns True.
    """
    total = 0
    successes = 0
    intact = 0
    for _ in range(rounds):
        response = client.post("/v1/stimulus", json=payload)
        total += 1
        if response.status_code != 200:
            continue
        data = response.json()
        if not _is_response_intact(data):
            continue
        intact += 1
        if checker_fn(data):
            successes += 1
    return total, successes, intact


@pytest.mark.skipif(not _llm_is_available(), reason="llama.cpp server not running at localhost:8080")
class TestStimulusIntegration:
    """Real LLM integration tests — slow but validates prompt engineering."""

    def test_positive_stimulus_real_llm(self, client):
        """Excited pet invited to play → should be playful or investigate, high intensity."""
        payload = {
            "source": "user_voice",
            "content": "lets_play",
            "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"},
        }
        total, successes, intact = _run_rounds(client, payload, _check_positive_stimulus)
        assert intact == total, f"Only {intact}/{total} responses were intact (check for truncation)"
        assert successes >= REQUIRED_SUCCESSES, (
            f"Expected {REQUIRED_SUCCESSES}/{total} successes, got {successes}"
        )

    def test_negative_stimulus_real_llm(self, client):
        """Loud bang → should show fear or caution, high intensity."""
        payload = {
            "source": "sensor_sound",
            "content": "loud_bang",
            "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "calm"},
        }
        total, successes, intact = _run_rounds(client, payload, _check_negative_stimulus)
        assert intact == total, f"Only {intact}/{total} responses were intact"
        assert successes >= REQUIRED_SUCCESSES, (
            f"Expected {REQUIRED_SUCCESSES}/{total} successes, got {successes}"
        )

    def test_moderate_stimulus_real_llm(self, client):
        """Bored pet, no interaction → should seek stimulation or ignore."""
        payload = {
            "source": "system_tick",
            "content": "no_interaction_30min",
            "current_state": {"hunger": 0.5, "energy": 0.4, "mood": "bored"},
        }
        total, successes, intact = _run_rounds(client, payload, _check_moderate_stimulus)
        assert intact == total, f"Only {intact}/{total} responses were intact"
        assert successes >= REQUIRED_SUCCESSES, (
            f"Expected {REQUIRED_SUCCESSES}/{total} successes, got {successes}"
        )

    def test_tired_pet_refuses_play(self, client):
        """Tired pet invited to play → should rest or ignore, low intensity."""
        payload = {
            "source": "user_voice",
            "content": "lets_play",
            "current_state": {"hunger": 0.3, "energy": 0.1, "mood": "tired"},
        }
        total, successes, intact = _run_rounds(client, payload, _check_tired_pet)
        assert intact == total, f"Only {intact}/{total} responses were intact"
        assert successes >= REQUIRED_SUCCESSES, (
            f"Expected {REQUIRED_SUCCESSES}/{total} successes, got {successes}"
        )

    def test_hungry_pet_prioritizes_food(self, client):
        """Hungry pet offered treat → should show interest despite low energy."""
        payload = {
            "source": "user_voice",
            "content": "treat_time",
            "current_state": {"hunger": 0.9, "energy": 0.2, "mood": "sad"},
        }
        total, successes, intact = _run_rounds(client, payload, _check_hungry_pet)
        assert intact == total, f"Only {intact}/{total} responses were intact"
        assert successes >= REQUIRED_SUCCESSES, (
            f"Expected {REQUIRED_SUCCESSES}/{total} successes, got {successes}"
        )

    def test_first_person_perspective_in_thoughts(self, client):
        """Internal thoughts must use first-person 'I', never third-person."""
        payload = {
            "source": "user_voice",
            "content": "good morning",
            "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "happy"},
        }
        total, successes, intact = _run_rounds(client, payload, _check_first_person)
        assert intact == total, f"Only {intact}/{total} responses were intact"
        assert successes >= REQUIRED_SUCCESSES, (
            f"Expected {REQUIRED_SUCCESSES}/{total} successes, got {successes}"
        )

    def test_memory_injected_prompt_affects_response(self, client):
        """With a positive memory of play, the pet should be enthusiastic."""
        from memory import get_memory_store
        store = get_memory_store()
        store.add_entry("I love when the user says 'lets_play' — it's my favorite thing.")

        try:
            payload = {
                "source": "user_voice",
                "content": "lets_play",
                "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"},
            }
            total, successes, intact = _run_rounds(client, payload, _check_memory_injected)
            assert intact == total, f"Only {intact}/{total} responses were intact"
            assert successes >= REQUIRED_SUCCESSES, (
                f"Expected {REQUIRED_SUCCESSES}/{total} successes, got {successes}"
            )
        finally:
            # Clean up memory entry
            store.load_from_disk()
            store.entries = []
            store.save_to_disk()
