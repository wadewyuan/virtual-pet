import json
import logging
from openai import AsyncOpenAI

from schemas.inputs import StimulusRequest
from schemas.behaviors import BehaviorResponse, FALLBACK_BEHAVIOR
from llm.prompts import build_prompt

logger = logging.getLogger(__name__)

# Default llama.cpp OpenAI-compatible server endpoint
DEFAULT_BASE_URL = "http://localhost:8080/v1/"
DEFAULT_MODEL = "Gemma-4-E2B"


def _build_client(base_url: str = DEFAULT_BASE_URL) -> AsyncOpenAI:
    return AsyncOpenAI(base_url=base_url, api_key="not-needed")


async def generate_behavior(
    stimulus: StimulusRequest,
    *,
    base_url: str = DEFAULT_BASE_URL,
    model: str = DEFAULT_MODEL,
) -> BehaviorResponse:
    """
    Send a stimulus to the local LLM and return a validated BehaviorResponse.

    On any parsing/validation failure, returns FALLBACK_BEHAVIOR so the caller
    always gets a safe, well-typed response.
    """
    client = _build_client(base_url)
    prompt = build_prompt(stimulus.source, stimulus.content, stimulus.current_state)
    # Log the equivalent curl command for manual testing
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": 512,
    }
    curl_cmd = (
        f"curl -X POST {base_url}chat/completions "
        f"-H 'Content-Type: application/json' "
        f"-d {json.dumps(payload)}"
    )
    logger.debug("LLM curl equivalent:\n%s", curl_cmd)

    try:
        response = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=1024,
        )

        raw = response.choices[0].message.content
        if not raw:
            logger.warning("LLM returned empty response; using fallback.")
            return FALLBACK_BEHAVIOR

        # Strip markdown fences if the model emits them
        stripped = raw.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            stripped = "\n".join(lines[1:-1])

        return BehaviorResponse.model_validate_json(stripped)

    except Exception as exc:
        from pydantic import ValidationError

        if isinstance(exc, ValidationError):
            logger.warning("BehaviorResponse validation failed. raw=%r errors=%s", stripped, exc.errors())
        else:
            logger.warning("LLM call failed: %s [raw=%r]", exc, stripped)
        return FALLBACK_BEHAVIOR
