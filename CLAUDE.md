# Virtual Pet — Claude Context

## Project Overview

A FastAPI-based **behavioral engine** for a virtual pet. It receives environmental stimuli (user voice, sensor touch, sounds) and uses a local LLM (llama.cpp via OpenAI-compatible API) to decide the pet's behavioral response.

## Architecture

```
pet_brain/
├── main.py              # FastAPI app entry point
├── api/
│   ├── __init__.py      # Exports router
│   └── routes.py        # POST /v1/stimulus endpoint
├── schemas/
│   ├── inputs.py        # StimulusRequest schema
│   └── behaviors.py     # BehaviorResponse schema + FALLBACK_BEHAVIOR
├── llm/
│   ├── __init__.py      # Exports generate_behavior
│   ├── client.py        # AsyncOpenAI wrapper, calls local LLM
│   └── prompts.py       # System prompt + build_prompt()
└── memory.py            # Persistent selective memory (markdown-based)
```

## Key Behaviors

- **Endpoint**: `POST /v1/stimulus` accepts `StimulusRequest` and returns `BehaviorResponse`
- **LLM**: Connects to `http://localhost:8080/v1/` (llama.cpp), model `Gemma-4-E2B`
- **Prompt**: System prompt + few-shot examples + optional `PET MEMORY` block + input block
- **Memory**: Markdown file (`pet_brain/memories/pet_memory.md`) with `§` delimiter
  - Only **significant** events are remembered (first encounters, high intensity, flee, joyful play, novel objects)
  - All entries use first-person **"I"** (pet perspective)
  - Frozen snapshot pattern: prompt gets snapshot at load time; mid-session writes persist but snapshot refreshes after each new entry

## Running the App

```bash
cd pet_brain
uv run python main.py
```

Test with curl:
```bash
curl -X POST http://localhost:8000/v1/stimulus \
  -H "Content-Type: application/json" \
  -d '{"source": "user_voice", "content": "good morning", "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "happy"}}'
```

## Dependencies

Managed via `uv`. See `pet_brain/pyproject.toml`.

## Important Files

| File | Why it matters |
|------|----------------|
| `pet_brain/llm/prompts.py` | System prompt rules, few-shot examples, memory injection |
| `pet_brain/memory.py` | `MemoryStore` (markdown persistence) + `InteractionLogger` (selective memorization heuristics) |
| `pet_brain/llm/client.py` | LLM client, validation fallback, logs significant turns to memory |
| `pet_brain/schemas/behaviors.py` | `PrimaryIntent` enum, `BehaviorResponse` Pydantic model |

## Conventions

- Use **first-person "I"** for anything the pet "thinks" or "remembers"
- Memory is **curated**, not exhaustive — skip routine/repeated interactions
- Memory file is **ignored by git** (see `.gitignore`)
