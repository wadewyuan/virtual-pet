import logging
from fastapi import FastAPI

from api import router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

app = FastAPI(
    title="Virtual Pet Behavioral Engine",
    description="LLM-driven behavioral reasoning for a virtual pet.",
    version="1.0.0",
)

app.include_router(router)

# curl -X POST http://localhost:8000/v1/stimulus \
#   -H "Content-Type: application/json" \
#   -d '{"source": "user_voice", "content": "good morning", "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "happy"}}'
