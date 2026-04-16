import sys
from pathlib import Path

# Ensure pet_brain/ is on sys.path for imports like `from main import app`
PET_BRAIN_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(PET_BRAIN_DIR))

import pytest
from fastapi.testclient import TestClient

from main import app
from memory import MEMORY_FILE, get_memory_store, reset_globals


@pytest.fixture
def client():
    """Yield a TestClient with clean memory and interaction logger."""
    # Full reset: clear file + reset global singletons (including _seen_pairs)
    reset_globals()
    if MEMORY_FILE.exists():
        MEMORY_FILE.unlink()
    store = get_memory_store()
    store.load_from_disk()  # resets to empty
    yield TestClient(app)
    if MEMORY_FILE.exists():
        MEMORY_FILE.unlink()


@pytest.fixture
def memory_store():
    """Get a fresh memory store with clean file."""
    reset_globals()
    if MEMORY_FILE.exists():
        MEMORY_FILE.unlink()
    store = get_memory_store()
    store.load_from_disk()
    return store
