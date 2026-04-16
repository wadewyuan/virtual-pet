"""
Unit tests for the /stimulus endpoint — using mocked LLM client.

These tests verify schema handling, fallback behavior, and that the endpoint
wires memory correctly, without requiring a real LLM server.
"""

import json
from unittest.mock import AsyncMock, patch

from schemas.behaviors import BehaviorResponse, PrimaryIntent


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
    return BehaviorResponse(**defaults)


def _json_for(resp: BehaviorResponse) -> str:
    return resp.model_dump_json()


class TestStimulusEndpointUnit:
    """Fast, deterministic tests with a fake LLM client."""

    def test_positive_stimulus_returns_play(self, client):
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
        data = response.json()
        assert data["primary_intent"] == "play"
        assert data["intensity"] == 0.9
        assert data["vocal_expression"] == "excited_whine"
        assert data["movement_target"] == "user"
        assert "excited" in data["internal_thoughts"]

    def test_negative_stimulus_returns_flee(self, client):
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
        data = response.json()
        assert data["primary_intent"] == "flee"
        assert data["movement_target"] == "corner"

    def test_moderate_stimulus_returns_ignore(self, client):
        resp = _make_response(
            primary_intent=PrimaryIntent.ignore,
            intensity=0.2,
            vocal_expression="silence",
            movement_target="none",
            internal_thoughts="Nothing interesting is happening.",
        )
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            response = client.post("/v1/stimulus", json={
                "source": "system_tick",
                "content": "no_interaction_30min",
                "current_state": {"hunger": 0.5, "energy": 0.4, "mood": "bored"},
            })
        assert response.status_code == 200
        data = response.json()
        assert data["primary_intent"] == "ignore"
        assert data["intensity"] == 0.2

    def test_different_states_affect_prompt_but_not_mocked_output(self, client):
        """Verify the endpoint accepts various state combinations."""
        resp = _make_response()
        with patch("llm.client._build_client", return_value=_mock_llm_client(_json_for(resp))):
            for state in [
                {"hunger": 0.9, "energy": 0.2, "mood": "sad"},
                {"hunger": 0.1, "energy": 0.9, "mood": "hyper"},
                {"hunger": 0.5, "energy": 0.5, "mood": "grumpy"},
            ]:
                response = client.post("/v1/stimulus", json={
                    "source": "user_voice",
                    "content": "hello",
                    "current_state": state,
                })
                assert response.status_code == 200

    def test_llm_failure_returns_fallback(self, client):
        mock_client = _mock_llm_client('{"primary_intent": "investigate"}')
        mock_client.chat.completions.create = AsyncMock(
            side_effect=Exception("LLM down")
        )
        with patch("llm.client._build_client", return_value=mock_client):
            response = client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "hello",
                "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "happy"},
            })
        assert response.status_code == 200
        data = response.json()
        assert data["primary_intent"] == "ignore"
        assert data["intensity"] == 0.0
        assert data["vocal_expression"] == "silence"
        assert data["movement_target"] == "none"

    def test_invalid_request_schema_returns_422(self, client):
        response = client.post("/v1/stimulus", json={
            "source": "user_voice",
            # missing "content"
            "current_state": {"hunger": 0.3},
        })
        assert response.status_code == 422

    def test_memory_context_passed_to_generate_behavior(self, client):
        from memory import get_memory_store
        store = get_memory_store()
        store.add_entry("I remember the user likes to play with me.")

        resp = _make_response()
        captured_prompts = []

        def capturing_client(*args, **kwargs):
            mock_client = _mock_llm_client(_json_for(resp))
            original_create = mock_client.chat.completions.create

            async def wrapped_create(*create_args, **create_kwargs):
                captured_prompts.append(create_kwargs.get("messages", []))
                return await original_create(*create_args, **create_kwargs)

            mock_client.chat.completions.create = wrapped_create
            return mock_client

        with patch("llm.client._build_client", side_effect=capturing_client):
            client.post("/v1/stimulus", json={
                "source": "user_voice",
                "content": "hello",
                "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "happy"},
            })

        assert len(captured_prompts) == 1
        prompt_text = captured_prompts[0][0]["content"]
        assert "PET MEMORY" in prompt_text
        assert "I remember the user likes to play with me." in prompt_text
