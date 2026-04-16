from fastapi import APIRouter

from schemas.inputs import StimulusRequest
from schemas.behaviors import BehaviorResponse
from llm import generate_behavior
from llm.client import DEFAULT_BASE_URL, DEFAULT_MODEL
from memory import get_memory_store, get_interaction_logger

router = APIRouter(prefix="/v1", tags=["behavior"])


@router.post("/stimulus", response_model=BehaviorResponse)
async def stimulus_endpoint(request: StimulusRequest) -> BehaviorResponse:
    """
    Receive a stimulus and return the pet's behavioral response.

    The stimulus is processed by the LLM reasoning engine, which outputs
    a structured BehaviorResponse describing the pet's intent, vocalization,
    movement, and internal reasoning.

    Memory is loaded on startup and updated after each successful response.
    """
    return await generate_behavior(
        request,
        base_url=DEFAULT_BASE_URL,
        model=DEFAULT_MODEL,
        memory_store=get_memory_store(),
        interaction_logger=get_interaction_logger(),
    )
