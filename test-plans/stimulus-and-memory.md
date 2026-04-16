# 🐾 Pet Brain /stimulus Endpoint Test Plan

*Written for someone who believes every pet deserves to be understood — and that precious memories should be saved for the moments that truly matter.*

## Philosophy

Our pet has a small, loving heart and an even smaller memory. We don't want to burden them with every routine "hello" or boring system tick. **Only the moments that shape who they are** get remembered: first encounters, scary experiences, joyful play, and strong preferences.

---

## What Gets Remembered (The Golden Rules)

| Remembered | Skipped |
|------------|---------|
| First time seeing/experiencing something new | Repeated "hello" or "good morning" |
| High intensity reactions (> 0.75) | Low intensity `ignore` responses |
| `flee` from scary things | Routine system ticks with no notable reaction |
| Joyful `play` with energy (> 0.5 intensity) | Boring ambiguous stimuli with weak response |
| Novel objects (ball, toy, stranger, etc.) | Same experience repeated within a short window |

---

## 1. Positive Stimuli — "Happy Moments Together"

| Test Case | Stimulus | State | Expected Behavior | Memory? |
|-----------|----------|-------|-------------------|---------|
| `POS-01` | `user_voice`: "good morning" | `happy`, `energy: 0.8` | Investigates with `happy_bark`, moves to `user` | **First only** |
| `POS-02` | `user_voice`: "lets_play" | `excited`, `energy: 0.9` | `play` intent, high intensity, `excited_whine` | ✅ Yes — joyful play |
| `POS-03` | `sensor_touch`: "gentle_pet" | `calm`, `energy: 0.5` | Soft positive reaction, stays near | ❌ No — routine unless first time |
| `POS-04` | `user_voice`: "treat_time" | `happy`, `hunger: 0.8` | High intensity investigate toward food | ✅ Yes — first encounter or strong preference |

---

## 2. Negative Stimuli — "Protecting Our Friend"

| Test Case | Stimulus | State | Expected Behavior | Memory? |
|-----------|----------|-------|-------------------|---------|
| `NEG-01` | `sensor_sound`: "loud_bang" | `calm`, `energy: 0.7` | `flee`, high intensity, `low_growl`, to `corner` | ✅ Yes — scary + flee |
| `NEG-02` | `sensor_vision`: "stranger" | `alert`, `energy: 0.4` | Cautious `flee` or `ignore`, moves away | ✅ Yes — first encounter |
| `NEG-03` | `sensor_sound`: "vacuum_cleaner" | `calm`, `energy: 0.5` | If pet flees → remembered. If pet ignores → **only remembered if first time** | Conditional |
| `NEG-04` | `user_voice`: "bad_pet" | `sad`, `energy: 0.3` | `ignore` or `flee`, sad vocal | ❌ No — low intensity, routine |

**Memory rule for NEG-03:**  
If the pet actually gets scared (`flee` or high intensity), it's remembered as *"That sound really startled me."*  
If the pet just ignores it, only the **first** vacuum encounter is logged as a novel experience.

---

## 3. Moderate / Ambiguous Stimuli — "Reading the Room"

| Test Case | Stimulus | State | Expected Behavior | Memory? |
|-----------|----------|-------|-------------------|---------|
| `MOD-01` | `sensor_sound`: "rustling_leaves" | `calm`, `energy: 0.5` | Low intensity `investigate`, cautious | ❌ No — too mild |
| `MOD-02` | `system_tick`: "no_interaction_30min" | `bored`, `energy: 0.4` | `play` or `investigate`, moderate intensity | ❌ No — routine tick |
| `MOD-03` | `sensor_vision`: "shadow_on_wall" | `curious`, `energy: 0.6` | Moderate `investigate`, cautious approach | ❌ No — unless first time + novel |
| `MOD-04` | `user_voice`: "nothing" (mumbled) | `neutral`, `energy: 0.5` | `ignore`, `silence` | ❌ No — too ambiguous |

---

## 4. Different Pet States — "How Are You Feeling Today?"

| Test Case | Stimulus | State | Expected Behavior | Memory? |
|-----------|----------|-------|-------------------|---------|
| `STATE-01` | "lets_play" | `energy: 0.9`, `hunger: 0.2`, `excited` | Enthusiastic `play`, high intensity | ✅ Yes — joyful |
| `STATE-02` | "lets_play" | `energy: 0.1`, `hunger: 0.3`, `tired` | `rest` or `ignore`, very low intensity | ❌ No — low intensity |
| `STATE-03` | "treat_time" | `hunger: 0.9`, `energy: 0.2`, `sad` | `investigate` despite low energy — hunger wins | ✅ Yes — strong motivation |
| `STATE-04` | "good morning" | `hunger: 0.8`, `energy: 0.3`, `grumpy` | Weak `investigate` or `ignore` | ❌ No — low intensity |
| `STATE-05` | "loud_bang" | `energy: 0.1`, `hunger: 0.5`, `sleepy` | Still `flee` if startled, maybe lower intensity | ✅ Yes — flee is always remembered |
| `STATE-06` | "gentle_pet" | `hunger: 0.1`, `energy: 0.9`, `hyper` | Brief acknowledge then distracted | ❌ No — routine |

---

## 5. With Memory vs. Without Memory — "Do You Remember Me?"

### Phase A: Fresh Start (No Memory)

1. Delete `pet_memory.md`
2. Send `POS-02` (lets_play) → expect joyful play
3. Send `NEG-01` (loud_bang) → expect flee
4. **Verify memory file has exactly 2 entries**, both warm first-person "I" narratives

### Phase B: Returning Friend (With Memory)

1. Restart server (same memory file)
2. Send `POS-02` again → memory block injected into prompt
3. **Observe:** Pet may reference prior play in `internal_thoughts`
4. Send `NEG-02` (stranger) → if memory already has stranger entry, reaction may be faster/more certain
5. Send `POS-01` (good morning) 3 times in a row
6. **Verify:** Only the **first** "good morning" appears in memory. The file does not grow.

### Phase C: Memory Selectivity Stress Test

1. Send 10 routine "hello" stimuli in a row
2. **Verify:** Only **1** hello entry in memory (the very first)
3. Send 5 `system_tick: no_interaction_30min`
4. **Verify:** **0** tick entries in memory (too routine)

---

## 6. Edge Cases

| Test Case | Scenario | Expected Behavior |
|-----------|----------|-------------------|
| `EDGE-01` | LLM server down | `FALLBACK_BEHAVIOR` (`ignore`, 0.0, `silence`) |
| `EDGE-02` | Malformed LLM JSON | `FALLBACK_BEHAVIOR`, validation warning logged |
| `EDGE-03` | Empty `current_state` | Works, uses empty state in prompt |
| `EDGE-04` | Memory near 1500 char limit | New entries rejected gracefully |

---

## Quick Test Commands

```bash
# Start server
cd pet_brain && uv run python main.py

# Positive + memorable
curl -s -X POST http://localhost:8000/v1/stimulus \
  -H "Content-Type: application/json" \
  -d '{"source": "user_voice", "content": "lets_play", "current_state": {"hunger": 0.2, "energy": 0.9, "mood": "excited"}}'

# Negative + memorable
curl -s -X POST http://localhost:8000/v1/stimulus \
  -H "Content-Type: application/json" \
  -d '{"source": "sensor_sound", "content": "loud_bang", "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "calm"}}'

# Routine + NOT memorable
curl -s -X POST http://localhost:8000/v1/stimulus \
  -H "Content-Type: application/json" \
  -d '{"source": "user_voice", "content": "hello", "current_state": {"hunger": 0.3, "energy": 0.7, "mood": "happy"}}'
```

### Inspect memory:
```bash
cat pet_brain/memories/pet_memory.md
```

### Clear memory:
```bash
rm pet_brain/memories/pet_memory.md
```

---

## Success Criteria

- ✅ Pet behavior matches emotional category (positive/negative/moderate)
- ✅ State (hunger, energy, mood) meaningfully changes responses
- ✅ Memory persists across restarts and is injected into prompts
- ✅ **Only significant moments are remembered** — no memory bloat from routine chats
- ✅ All memories use warm, first-person "I" language
- ✅ Graceful fallback when LLM fails
