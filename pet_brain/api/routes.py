from fastapi import APIRouter

from schemas.inputs import StimulusRequest
from schemas.behaviors import BehaviorResponse
from llm import generate_behavior

router = APIRouter(prefix="/v1", tags=["behavior"])


@router.post("/stimulus", response_model=BehaviorResponse)
async def stimulus_endpoint(request: StimulusRequest) -> BehaviorResponse:
    """
    Receive a stimulus and return the pet's behavioral response.

    The stimulus is processed by the LLM reasoning engine, which outputs
    a structured BehaviorResponse describing the pet's intent, vocalization,
    movement, and internal reasoning.
    """
    return await generate_behavior(request)
