from enum import Enum
from pydantic import BaseModel, Field


class PrimaryIntent(str, Enum):
    investigate = "investigate"
    play = "play"
    rest = "rest"
    ignore = "ignore"
    flee = "flee"


class BehaviorResponse(BaseModel):
    """Structured behavioral packet produced by the LLM reasoning engine."""

    primary_intent: PrimaryIntent = Field(
        ...,
        description="High-level intent driving the pet's response.",
    )
    intensity: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Strength or urgency of the behavior, ranging from 0.0 (passive) to 1.0 (maximum).",
    )
    vocal_expression: str = Field(
        ...,
        description="Named vocalization to execute (e.g., 'happy_bark', 'low_growl', 'silence').",
    )
    movement_target: str = Field(
        ...,
        description="Where the pet should move next (e.g., 'user', 'food_bowl', 'random_wander', 'none').",
    )
    internal_thoughts: str = Field(
        ...,
        description="Debug explanation of why the pet chose this action.",
    )


# -----------------------------------------------------------------------------
# Fallback used when LLM output fails validation
# -----------------------------------------------------------------------------
FALLBACK_BEHAVIOR = BehaviorResponse(
    primary_intent=PrimaryIntent.ignore,
    intensity=0.0,
    vocal_expression="silence",
    movement_target="none",
    internal_thoughts="Behavior validation failed; defaulting to safe idle state.",
)
