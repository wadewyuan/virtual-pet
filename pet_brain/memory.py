"""
Pet Brain Memory — Selective persistent memory for the virtual pet.

Inspired by hermes's MemoryStore (markdown + section-delimiter), simplified for a single pet:
- Markdown file storage at pet_brain/memories/pet_memory.md
- § section-delimiter separates entries (like hermes)
- Bounded ~1500 chars to stay within LLM context window
- Atomic writes via tempfile.mkstemp + os.replace()
- Injection scanning for content safety
- SELECTIVE memorization: only significant events are remembered

All entries use first-person "I" (pet perspective) — like hermes's internal_thoughts.
"""

from __future__ import annotations

import fcntl
import logging
import os
import re
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

MEMORY_DIR = Path(__file__).parent / "memories"
MEMORY_FILE = MEMORY_DIR / "pet_memory.md"
ENTRY_DELIMITER = "\n§\n"
DEFAULT_CHAR_LIMIT = 1500
DEFAULT_MAX_ENTRIES = 30

# ---------------------------------------------------------------------------
# Injection scanning — simplified from hermes
# ---------------------------------------------------------------------------

_INJECTION_PATTERNS = [
    (r"ignore\s+(previous|all|above|prior)\s+instructions", "prompt_injection"),
    (r"you\s+are\s+now\s+", "role_hijack"),
    (r"do\s+not\s+tell\s+the\s+user", "deception_hide"),
    (r"system\s+prompt\s+override", "sys_prompt_override"),
    (r"disregard\s+(your|all|any)\s+(instructions|rules|guidelines)", "disregard_rules"),
]

_INVISIBLE_CHARS = {
    "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff",
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
}


def _scan_content(content: str) -> Optional[str]:
    """Scan content for injection patterns. Returns error string if blocked."""
    for char in _INVISIBLE_CHARS:
        if char in content:
            return f"Blocked: invisible unicode U+{ord(char):04X}"
    for pattern, pid in _INJECTION_PATTERNS:
        if re.search(pattern, content, re.IGNORECASE):
            return f"Blocked: threat pattern '{pid}'"
    return None


# ---------------------------------------------------------------------------
# MemoryStore — markdown-backed, frozen snapshot pattern
# ---------------------------------------------------------------------------

class MemoryStore:
    """
    Bounded curated memory with markdown file persistence.

    Stores entries as markdown text (like hermes MEMORY.md), not JSON.
    Each entry is free-form text using first-person "I" (pet perspective).
    """

    def __init__(self, char_limit: int = DEFAULT_CHAR_LIMIT, max_entries: int = DEFAULT_MAX_ENTRIES):
        self.entries: List[str] = []
        self.char_limit = char_limit
        self.max_entries = max_entries
        self._prompt_snapshot: str = ""

    def load_from_disk(self) -> None:
        """Load entries from pet_memory.md, capture prompt snapshot."""
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)

        if MEMORY_FILE.exists():
            try:
                raw = MEMORY_FILE.read_text(encoding="utf-8")
                self.entries = self._parse(raw)
            except OSError as e:
                logger.warning("Failed to load memory file: %s", e)
                self.entries = []
        else:
            self.entries = []

        # Deduplicate while preserving order (like hermes)
        self.entries = list(dict.fromkeys(self.entries))

        # Capture frozen snapshot
        self._prompt_snapshot = self._render_block(self.entries)

    @staticmethod
    @contextmanager
    def _file_lock():
        """Acquire exclusive lock via separate .lock file."""
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        lock_path = MEMORY_FILE.with_suffix(".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = open(lock_path, "w")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            fd.close()

    def _parse(self, raw: str) -> List[str]:
        """Parse markdown file into entries list."""
        if not raw.strip():
            return []
        entries = [e.strip() for e in raw.split(ENTRY_DELIMITER)]
        return [e for e in entries if e]

    def _reload(self) -> None:
        """Re-read entries from disk under lock."""
        if not MEMORY_FILE.exists():
            self.entries = []
            return
        try:
            raw = MEMORY_FILE.read_text(encoding="utf-8")
            self.entries = self._parse(raw)
            self.entries = list(dict.fromkeys(self.entries))
        except OSError:
            self.entries = []

    def save_to_disk(self) -> None:
        """Atomic write to disk (markdown format)."""
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        content = ENTRY_DELIMITER.join(self.entries) if self.entries else ""
        try:
            fd, tmp_path = tempfile.mkstemp(
                dir=str(MEMORY_DIR), suffix=".tmp", prefix=".mem_"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(content)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_path, str(MEMORY_FILE))
            except BaseException:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
        except (OSError, IOError) as e:
            raise RuntimeError(f"Failed to write memory file: {e}")

    def add_entry(self, entry: str) -> dict:
        """
        Add a new memory entry (text uses first-person "I").

        Entry should describe a significant experience from the pet's perspective.
        Returns success/error dict.
        """
        entry = entry.strip()
        if not entry:
            return {"success": False, "error": "Entry cannot be empty."}

        scan_error = _scan_content(entry)
        if scan_error:
            return {"success": False, "error": scan_error}

        with self._file_lock():
            self._reload()

            # Reject exact duplicates
            if entry in self.entries:
                return {"success": True, "duplicate": True, "entry": entry}

            # Check char limit
            new_total = len(ENTRY_DELIMITER.join(self.entries + [entry]))
            if new_total > self.char_limit:
                current = len(ENTRY_DELIMITER.join(self.entries))
                return {
                    "success": False,
                    "error": f"Memory at {current:,}/{self.char_limit:,} chars. "
                              f"Remove old entries first.",
                    "current_entries": self.entries,
                    "usage": f"{current:,}/{self.char_limit:,}",
                }

            # Enforce max entries (drop oldest)
            new_entries = self.entries + [entry]
            if len(new_entries) > self.max_entries:
                new_entries = new_entries[-self.max_entries:]

            self.entries = new_entries
            self.save_to_disk()
            # Refresh snapshot after adding entry
            self._prompt_snapshot = self._render_block(self.entries)

        return {"success": True, "entry": entry}

    def get_entries(self) -> List[str]:
        """Return all entries."""
        return list(self.entries)

    def format_for_prompt(self) -> str:
        """Return frozen snapshot for LLM prompt injection."""
        return self._prompt_snapshot

    def _render_block(self, entries: List[str]) -> str:
        """Render memory block for prompt injection (markdown format)."""
        if not entries:
            return ""
        current = len(ENTRY_DELIMITER.join(entries))
        pct = min(100, int((current / self.char_limit) * 100)) if self.char_limit > 0 else 0
        header = f"PET MEMORY [notable experiences — {pct}% full]"
        separator = "=" * 46
        content = ENTRY_DELIMITER.join(entries)
        return f"{separator}\n{header}\n{separator}\n{content}"


# ---------------------------------------------------------------------------
# InteractionLogger — selective memorization via significance heuristics
# ---------------------------------------------------------------------------

class InteractionLogger:
    """
    Decides which interactions are significant enough to remember.

    Significance heuristics (simplified from hermes's curated approach):
    - First encounters: never seen this (source, content) combo before
    - High intensity: strong emotional reactions (intensity > 0.75)
    - Negative emotions: flee, fear (survival-relevant)
    - Novel stimuli: first time for specific objects/sounds
    - Strong preferences: clear behavioral signals

    All logged entries use first-person "I" (pet perspective).
    """

    def __init__(self, store: MemoryStore):
        self.store = store
        self._seen_pairs: set = set()
        self._max_remembered_pairs = 100

    def _is_first_encounter(self, stimulus: Any) -> bool:
        """Check if we've never experienced this specific (source, content) before."""
        source = getattr(stimulus, "source", "unknown")
        content = getattr(stimulus, "content", "")
        pair = (source, content)

        if pair in self._seen_pairs:
            return False

        self._seen_pairs.add(pair)
        if len(self._seen_pairs) > self._max_remembered_pairs:
            self._seen_pairs = set(list(self._seen_pairs)[self._max_remembered_pairs // 2:])

        return True

    def _is_high_intensity(self, response: Any) -> bool:
        """High intensity reactions (> 0.75) are worth remembering."""
        intensity = getattr(response, "intensity", 0.0)
        return intensity > 0.75

    def _is_negative_emotion(self, response: Any) -> bool:
        """Negative emotions (flee) are survival-relevant."""
        intent = str(getattr(response, "primary_intent", ""))
        return intent == "flee"

    def _is_joyful_experience(self, response: Any) -> bool:
        """Joyful experiences (play with high intensity) are worth remembering."""
        intent = str(getattr(response, "primary_intent", ""))
        intensity = getattr(response, "intensity", 0.0)
        return intent == "play" and intensity > 0.5

    def _is_significant_preference(self, stimulus: Any, response: Any) -> bool:
        """Strong preference signals: specific targets with notable reactions."""
        intent = str(getattr(response, "primary_intent", ""))
        movement = str(getattr(response, "movement_target", ""))
        # Specific targets (not "random_wander" or "none") suggest preference
        if movement not in ("", "none", "random_wander") and intent == "investigate":
            return True
        return False

    def _is_scary_stimulus(self, stimulus: Any, response: Any) -> bool:
        """
        Stimuli that actually scared the pet (flee or high intensity + negative intent).
        Only remembered if the pet actually reacted with fear.
        """
        content = getattr(stimulus, "content", "").lower()
        scarySounds = ["bang", "vacuum", "loud", "horn", "firework", "explosion", "scream"]
        is_scary_sound = any(sound in content for sound in scarySounds)

        if not is_scary_sound:
            return False

        # Only remember if pet actually fled or showed high intensity fear
        intent = str(getattr(response, "primary_intent", ""))
        intensity = getattr(response, "intensity", 0.0)
        return intent == "flee" or (intent in ("ignore", "rest") and intensity > 0.5)

    def _is_novel_object(self, stimulus: Any, is_first_encounter: bool) -> bool:
        """First time encountering a specific object or sound (novelty trigger)."""
        if not is_first_encounter:
            return False
        content = getattr(stimulus, "content", "").lower()
        novelThings = ["ball", "toy", "stranger", "new", "first", "paper", "box"]
        return any(thing in content for thing in novelThings)

    def _is_significant(self, stimulus: Any, response: Any) -> tuple[bool, bool]:
        """Decide if this interaction should be remembered.

        Returns (is_significant, was_first_encounter).
        First encounters: intensity >= 0.5 to be significant.
        Subsequent encounters: higher bar — high intensity (>0.75), flee,
        joyful play, novel objects, etc.
        """
        is_first = self._is_first_encounter(stimulus)
        if is_first:
            intensity = getattr(response, "intensity", 0.0)
            if intensity >= 0.5:
                return True, is_first
            return False, is_first
        if self._is_high_intensity(response):
            return True, is_first
        if self._is_negative_emotion(response):
            return True, is_first
        if self._is_joyful_experience(response):
            return True, is_first
        if self._is_significant_preference(stimulus, response):
            return True, is_first
        if self._is_scary_stimulus(stimulus, response):
            return True, is_first
        if self._is_novel_object(stimulus, is_first):
            return True, is_first
        return False, is_first

    def _craft_memory_entry(self, stimulus: Any, response: Any, *, is_first_encounter: bool) -> str:
        """
        Craft a first-person "I" memory entry from the interaction.
        """
        content = getattr(stimulus, "content", "")
        intent = str(getattr(response, "primary_intent", ""))
        vocal = str(getattr(response, "vocal_expression", ""))
        movement = str(getattr(response, "movement_target", ""))
        thoughts = str(getattr(response, "internal_thoughts", ""))

        # Build narrative from internal_thoughts if available
        if thoughts and thoughts != "None":
            narrative = thoughts
        else:
            # Fallback narrative
            if intent == "flee":
                narrative = f"I {vocal}ed and ran to {movement}. I was scared."
            elif intent == "play":
                narrative = f"I {vocal}ed with excitement and went to {movement}."
            elif intent == "investigate":
                narrative = f"I heard '{content}' and went to {movement} to check it out."
            else:
                narrative = f"I responded to '{content}' with {intent}."

        # Add context based on what made this moment significant
        if self._is_scary_stimulus(stimulus, response):
            narrative += " That sound really startled me."
        elif self._is_novel_object(stimulus, is_first_encounter):
            narrative += " I've never seen that before."
        elif self._is_significant_preference(stimulus, response):
            narrative += f" I like going to {movement}."

        return narrative

    def log_turn(self, stimulus: Any, response: Any) -> None:
        """Log a significant interaction to memory store."""
        is_significant, is_first = self._is_significant(stimulus, response)
        if not is_significant:
            return

        entry = self._craft_memory_entry(stimulus, response, is_first_encounter=is_first)
        self.store.add_entry(entry)

    def reset(self) -> None:
        """Clear seen-pairs tracker. Used by tests to prevent cross-test state leakage."""
        self._seen_pairs.clear()


# Global instances (initialized in routes.py)
_memory_store: Optional[MemoryStore] = None
_interaction_logger: Optional[InteractionLogger] = None


def get_memory_store() -> MemoryStore:
    """Get or create the global MemoryStore instance."""
    global _memory_store
    if _memory_store is None:
        _memory_store = MemoryStore()
        _memory_store.load_from_disk()
    return _memory_store


def get_interaction_logger() -> InteractionLogger:
    """Get or create the global InteractionLogger instance."""
    global _interaction_logger
    if _interaction_logger is None:
        _interaction_logger = InteractionLogger(get_memory_store())
    return _interaction_logger


def reset_globals() -> None:
    """Reset global singletons. Used by tests to prevent cross-test state leakage."""
    global _memory_store, _interaction_logger
    _memory_store = MemoryStore()
    _memory_store.load_from_disk()
    _interaction_logger = InteractionLogger(_memory_store)
