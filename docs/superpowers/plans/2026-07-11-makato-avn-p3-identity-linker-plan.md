# Makato AVN P3 Identity Linker (Malibu dogfood) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run live IdentityLinker on Malibu full-film Transcribe + catalog face evidence; emit `spk→character` bindings and `voice_by_scene` for P4; pointer + docs under Makato AVN plane.

**Architecture:** Build face-event timeline from catalog (`face_match` only at scene mid-time). Load P2 Transcribe segments. `link_speakers_to_characters` binds unique co-temporal faces. Map bound speakers onto scene TC windows → `voice_by_scene`. No SageMaker enroll required for this dogfood (embeddings deferred).

**Tech Stack:** Python, fan-catalog JSON, Transcribe JSON, existing `identity_linker` + `asr_transcribe.parse_speaker_segments`, green S3 optional re-fetch.

**Spec:** `docs/superpowers/specs/2026-07-11-makato-agentic-perception-plane-design.md`  
**Channel:** `docs/superpowers/specs/2026-07-11-identity-face-voice-plane-design.md`

---

## File map

| File | Responsibility |
|------|----------------|
| `services/api/app/agent_curation/identity_linker.py` | Add pure helpers: face timeline from catalog; voice_by_scene from bindings+speech+scenes |
| `services/api/tests/test_identity_linker.py` | Tests for helpers |
| `scripts/run-identity-linker.py` | CLI: `--catalog`, download transcript path, write bindings + voice_by_scene |
| `infra/green/LATEST-IDENTITY-BINDINGS.json` | Pointer (commit) |
| `infra/green/LATEST-VOICE-BY-SCENE.json` | Pointer / map (commit if small; else summary only) |
| `infra/green/LATEST-FACE-EVENTS.json` | Optional compact count pointer |

---

## Task 1: Pure helpers + tests

**Files:**
- Modify: `services/api/app/agent_curation/identity_linker.py`
- Modify: `services/api/tests/test_identity_linker.py`

- [ ] **Step 1: Failing tests**

```python
from app.agent_curation.identity_linker import (
    face_events_from_catalog_scenes,
    voice_by_scene_from_bindings,
    parse_tc_seconds,
)

def test_face_events_from_face_match_only():
    scenes = [
        {
            "id": "scene-054",
            "start_tc": "00:04:33",
            "duration_sec": 15,
            "metadata": {
                "character_evidence": {
                    "Dorothy Crowder": ["face_match"],
                    "Raymond Forrester": ["continuity_cluster"],
                }
            },
        }
    ]
    events = face_events_from_catalog_scenes(scenes)
    assert len(events) == 1
    assert events[0]["characters"] == ["Dorothy Crowder"]
    assert abs(events[0]["t"] - (4 * 60 + 33 + 7.5)) < 0.1  # mid of 15s

def test_voice_by_scene_overlap():
    scenes = [
        {"id": "s1", "start_tc": "00:00:10", "duration_sec": 10},
        {"id": "s2", "start_tc": "00:00:30", "duration_sec": 10},
    ]
    speech = [
        {"speaker": "spk_0", "start": 12.0, "end": 14.0},
        {"speaker": "spk_1", "start": 35.0, "end": 36.0},
    ]
    bindings = {"spk_0": "raymond-forrester", "spk_1": "sally-dorsey"}
    slug_to_name = {
        "raymond-forrester": "Raymond Forrester",
        "sally-dorsey": "Sally Dorsey",
    }
    by = voice_by_scene_from_bindings(scenes, speech, bindings, slug_to_name)
    assert by["s1"] == ["Raymond Forrester"]
    assert by["s2"] == ["Sally Dorsey"]
```

- [ ] **Step 2: Implement helpers in `identity_linker.py`**

```python
def parse_tc_seconds(tc: str) -> float:
    """HH:MM:SS or HH:MM:SS.mmm → seconds."""
    ...

def face_events_from_catalog_scenes(scenes: list[dict]) -> list[dict]:
    """One event per scene with face_match names at start_tc + duration/2."""
    ...

def voice_by_scene_from_bindings(
    scenes, speech_segments, bindings, slug_to_display
) -> dict[str, list[str]]:
    """scene_id → sorted display names for bound speakers overlapping scene span."""
    ...
```

- [ ] **Step 3: pytest green**

```bash
cd services/api && python -m pytest tests/test_identity_linker.py -q
```

- [ ] **Step 4: Commit**

```bash
git commit -m "feat(identity): face timeline + voice_by_scene helpers for P3"
```

---

## Task 2: CLI live path

**Files:**
- Modify: `scripts/run-identity-linker.py`

- [ ] **Step 1: Args**

- `--catalog` default `hub/data/fan-catalog.json`  
- `--transcript` can be Transcribe JSON **or** `LATEST-TRANSCRIPT.json` pointer (resolve `output_key` via local cache or require `--transcript-json`)  
- `--out-bindings` default `infra/green/LATEST-IDENTITY-BINDINGS.json`  
- `--out-voice-by-scene` default `infra/green/LATEST-VOICE-BY-SCENE.json`  
- `--out-face-events` optional  

- [ ] **Step 2: Flow**

1. Load catalog scenes  
2. `face_events = face_events_from_catalog_scenes(scenes)`  
3. Load speech from full Transcribe job JSON  
4. `bindings = link_speakers_to_characters(...)`  
5. Build slug→display from cast bible or evidence names  
6. `voice_by_scene = voice_by_scene_from_bindings(...)`  
7. Write pointers with counts, bind rate, sample  

- [ ] **Step 3: Commit CLI**

```bash
git commit -m "feat(identity): P3 CLI catalog+transcript → bindings + voice_by_scene"
```

---

## Task 3: Live Malibu run

- [ ] **Step 1: Ensure green auth** `markland-deploy` → assume green  
- [ ] **Step 2: Download** `s3://…/fan/transcripts/malibu-film-66c1d065e0.json` if not local  
- [ ] **Step 3: Run linker** against hub catalog  
- [ ] **Step 4: Verify** bind rate > 0; scene-054 has voice names only if speech overlaps bound spk  
- [ ] **Step 5: Commit pointers** (not multi-MB transcript)

```bash
git commit -m "chore(green): P3 identity bindings + voice_by_scene pointers"
git push origin master
```

---

## Task 4: Docs touch

- [ ] Update `docs/sessions/LATEST-SESSION.json` nextStep = P4 voice_match  
- [ ] MEMORY already has AVN; add P3 complete line  
- [ ] Commit

---

## Self-review vs AVN spec

| Spec | Task |
|------|------|
| P3 linker dogfood | Tasks 1–3 |
| voice_by_scene for P4 | Task 1–3 |
| Pointers for swarm | Task 3 |
| Galaxy emit | Deferred (schema note in pointer only) |
| SageMaker enroll | Deferred (no endpoint) |
| H3 live | Out of scope |

---

## Execution

**Inline this session** (Principal approved design; full-throttle P3).
