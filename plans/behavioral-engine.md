# Context and Objective
You are an expert backend engineer. Your objective is to build Phase 1 of a "Virtual Pet Behavioral Engine." This is a purely decoupled abstraction layer. 
The system receives environmental stimuli or user interactions, processes them through a local LLM, and outputs a highly structured JSON behavioral packet that any client (game engine, terminal, or hardware robot) can execute.

We will use Python, FastAPI, and Pydantic to enforce the schema. The LLM inference is handled externally via a **bare llama.cpp server** running in OpenAI-compatible mode on `localhost:8080/v1/` (WSL2/Linux).

# Tech Stack
* **Language:** Python 3.11+
* **Framework:** FastAPI
* **Validation:** Pydantic (v2)
* **LLM Integration:** `openai` Python package (`AsyncOpenAI`) targeting the llama.cpp OpenAI-compatible endpoint at `http://localhost:8080/v1/`
* **Server:** Uvicorn

# Task 1: Project Setup and File Structure
Initialize a standard FastAPI project structure:
```text
pet_brain/
├── main.py
├── schemas/
│   ├── __init__.py
│   ├── inputs.py       # Pydantic models for incoming stimuli
│   └── behaviors.py    # Pydantic models for outgoing actions
├── llm/
│   ├── __init__.py
│   ├── client.py       # Wrapper for the Ollama API call
│   └── prompts.py      # System prompts and few-shot examples
├── api/
│   ├── __init__.py
│   └── routes.py       # FastAPI endpoints
└── requirements.txt
```

# Task 2: Define the Pydantic Schemas
In schemas/inputs.py, define the incoming stimulus:

- StimulusRequest: Contains source (e.g., "user_voice", "sensor_touch", "system_tick"), content (string), and current_state (a dictionary of basic stats like hunger, energy, mood).

In schemas/behaviors.py, define the strict output schema that the LLM must generate. It must include:

- `primary_intent`: Enum (e.g., "investigate", "play", "rest", "ignore", "flee").
- `intensity`: Float between 0.0 and 1.0.
- `vocal_expression`: String (e.g., "happy_bark", "low_growl", "silence").
- `movement_target`: String (e.g., "user", "food_bowl", "random_wander", "none").
- `internal_thoughts`: String (A brief explanation of why the pet chose this action, useful for debugging).

**Fallback behavior** (used when LLM output fails Pydantic validation):

| Field | Value |
|---|---|
| `primary_intent` | `"ignore"` |
| `intensity` | `0.0` |
| `vocal_expression` | `"silence"` |
| `movement_target` | `"none"` |
| `internal_thoughts` | `"Behavior validation failed; defaulting to safe idle state."` |

# Task 3: The LLM Client Wrapper
In `llm/client.py`, create an async function `generate_behavior`(stimulus: StimulusRequest) -> BehaviorResponse.

Connect to a local llama.cpp instance (OpenAI compatibel), defaulting to http://localhost:8080/v1/.

Target model: `Gemma-4-E2B` (custom local name for a quantized Gemma 4 2B parameter model served via llama.cpp).

Construct the prompt using llm/prompts.py. The prompt must instruct the model to act as the behavioral reasoning engine of a pet.

Crucial: Enforce JSON output. Use `AsyncOpenAI` with `temperature` and `max_tokens` to constrain output. Strip any markdown fences (` ```json ... ``` `) before parsing with `BehaviorResponse.model_validate_json()`. Handle validation errors gracefully by returning `FALLBACK_BEHAVIOR` — a module-level constant so no per-request allocation occurs on the failure path.

# Task 4: API Routing
In `api/routes.py`, create a `POST` endpoint `/v1/stimulus`.

It should accept the StimulusRequest.

Pass the request to the `generate_behavior` function.

Return the validated BehaviorResponse directly to the client.

# Task 5: Testing & Execution
In `main.py`, wire up the FastAPI app and include the router.
Provide a clear command to run the server (e.g., uvicorn main:app --reload) and write a sample curl command in a comment that sends a test payload to the `/v1/stimulus` endpoint so I can verify the end-to-end flow.