from enum import Enum
from pydantic import BaseModel, Field


class PrimaryIntent(str, Enum):
    investigate = "investigate"
    """调查"""
    play = "play"
    """玩耍"""
    rest = "rest"
    """休息"""
    ignore = "ignore"
    """忽略"""
    flee = "flee"
    """逃跑"""
    greet = "greet"
    """打招呼"""
    alert = "alert"
    """警觉"""
    explore = "explore"
    """探索"""
    eat = "eat"
    """进食"""
    drink = "drink"
    """喝水"""
    sleep = "sleep"
    """睡觉"""
    socialize = "socialize"
    """社交"""
    seekAffection = "seekAffection"
    """寻求关爱"""
    groom = "groom"
    """梳理毛发"""
    hide = "hide"
    """躲藏"""
    curious = "curious"
    """好奇"""
    demandAffection = "demandAffection"
    """要求关爱"""
    hunt = "hunt"
    """捕猎"""
    stretch = "stretch"
    """伸懒腰"""
    yawn = "yawn"
    """打哈欠"""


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
