from pydantic import BaseModel, Field


class StimulusRequest(BaseModel):
    """Incoming environmental stimulus or user interaction."""

    source: str = Field(
        ...,
        description="Origin of the stimulus (e.g., 'user_voice', 'sensor_touch', 'system_tick').",
    )
    content: str = Field(..., description="Raw text content of the stimulus.")
    current_state: dict = Field(
        default_factory=dict,
        description="Snapshot of the pet's current stats (e.g., hunger, energy, mood).",
    )
