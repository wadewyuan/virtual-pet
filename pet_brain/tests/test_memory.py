"""
Memory tests — deterministic, using mocked LLM client.

We patch llm.client._build_client so that generate_behavior() runs its full
logic (including interaction_logger.log_turn) but talks to a fake client.
"""

import json
from unittest.mock import AsyncMock, patch

from schemas.behaviors import BehaviorResponse, PrimaryIntent
from memory import get_memory_store


def _mock_llm_client(content: str):
    """Return a mock AsyncOpenAI client that yields the given raw content."""
    mock_client = AsyncMock()
    mock_response = AsyncMock()
    mock_response.choices = [AsyncMock()]
    mock_response.choices[0].message.content = content
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
    return mock_client


def _make_response(**kwargs):
    defaults = dict(
        primary_intent=PrimaryIntent.investigate,
        intensity=0.5,
        vocal_expression="soft_whine",
        movement_target="user",
        internal_thoughts="I am curious.",
    )
    defaults.update(kwargs)
    return BehaviorResponse(**defaults) # type: ignore


def _json_for(resp: BehaviorResponse) -> str:
    return resp.model_dump_json()


class TestMemorySelectivity:
    """Only significant moments should be remembered."""

    def test_joyful_play_is_remembered(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.play,
            intensity=0.9,
            vocal_expression="excited_whine",
            movement_target="user",
            internal_thoughts="The user wants to play! I feel so excited!",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            response = client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "lets_play",
                "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"},
            })
        assert response.status_code == 200

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        assert len(entries) == 1
        assert "so excited" in entries[0]

    def test_flee_is_always_remembered(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.flee,
            intensity=0.9,
            vocal_expression="low_growl",
            movement_target="corner",
            internal_thoughts="That sudden loud noise startled me!",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            response = client.post("/v1/stimulus", json={
                "source": "sensor_sound",
                "content": "loud_bang",
                "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "calm"},
            })
        assert response.status_code == 200

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        assert len(entries) == 1
        assert "startled me" in entries[0]

    def test_tired_ignore_is_not_remembered(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.ignore,
            intensity=0.1,
            vocal_expression="silence",
            movement_target="none",
            internal_thoughts="I'm too tired to play right now.",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            response = client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "lets_play",
                "current_state": {"hunger": 0.3, "energy": 0.1, "mood": "tired"},
            })
        assert response.status_code == 200

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        assert len(entries) == 0

    def test_only_first_hello_is_remembered(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.investigate,
            intensity=0.5,
            vocal_expression="happy_bark",
            movement_target="user",
            internal_thoughts="I heard a friendly voice — it made me happy.",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            for _ in range(10):
                client.post("/v1/stimulus", json={
                    "source": "user_voice",
                    "content": "hello",
                    "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "happy"},
                })

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        assert len(entries) == 1
        assert "friendly voice" in entries[0]

    def test_first_encounter_with_ball_is_remembered(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.investigate,
            intensity=0.6,
            vocal_expression="excited_whine",
            movement_target="red_ball",
            internal_thoughts="I see that red ball! It looks interesting.",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            response = client.post("/v1/stimulus", json={
                "source": "sensor_vision",
                "content": "red_ball",
                "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "curious"},
            })
        assert response.status_code == 200

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        assert len(entries) == 1
        assert "red ball" in entries[0]
        assert "never seen that before" in entries[0]

    def test_routine_system_tick_is_not_remembered(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.ignore,
            intensity=0.2,
            vocal_expression="silence",
            movement_target="none",
            internal_thoughts="Nothing interesting is happening.",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            for _ in range(5):
                client.post("/v1/stimulus", json={
                    "source": "system_tick",
                    "content": "no_interaction_30min",
                    "current_state": {"hunger": 0.5, "energy": 0.4, "mood": "bored"},
                })

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        assert len(entries) == 0

    def test_high_intensity_is_remembered_even_if_not_first(self, client):
        # First call — moderate intensity, remembered as first encounter (>= 0.5 threshold)
        resp_low = _make_response(
            primary_intent=PrimaryIntent.investigate,
            intensity=0.5,
            internal_thoughts="I hear the vacuum humming.",
        )
        # Second call — high intensity flee, should ALSO be remembered
        resp_high = _make_response(
            primary_intent=PrimaryIntent.flee,
            intensity=0.9,
            internal_thoughts="The vacuum got louder! I need to run!",
        )

        with patch("llm.client._build_client", side_effect=[
            _mock_llm_client(_json_for(resp_low)),
            _mock_llm_client(_json_for(resp_high)),
        ]):
            client.post("/v1/stimulus", json={
                "source": "sensor_sound",
                "content": "vacuum_cleaner",
                "current_state": {"hunger": 0.3, "energy": 0.5, "mood": "calm"},
            })
            client.post("/v1/stimulus", json={
                "source": "sensor_sound",
                "content": "vacuum_cleaner",
                "current_state": {"hunger": 0.3, "energy": 0.5, "mood": "calm"},
            })

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        assert len(entries) == 2


class TestMemoryPersistence:
    """Memory should survive restarts."""

    def test_memory_persists_after_disk_reload(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.play,
            intensity=0.9,
            internal_thoughts="I love playing with the user!",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "lets_play",
                "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"},
            })

        # Simulate restart: reload from disk
        store = get_memory_store()
        store.load_from_disk()

        entries = store.get_entries()
        assert len(entries) == 1
        assert "love playing" in entries[0]

    def test_memory_injected_into_prompt(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.play,
            intensity=0.9,
            internal_thoughts="Play time!",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "lets_play",
                "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"},
            })

        store = get_memory_store()
        prompt_block = store.format_for_prompt()
        assert "PET MEMORY" in prompt_block
        assert "Play time!" in prompt_block

    def test_duplicate_entries_are_rejected(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.play,
            intensity=0.9,
            internal_thoughts="Play time!",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "lets_play",
                "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"},
            })
            client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "lets_play",
                "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"},
            })

        store = get_memory_store()
        store.load_from_disk()
        entries = store.get_entries()
        # First one remembered as first encounter, second has identical content
        # so add_entry dedupes it
        assert len(entries) == 1
