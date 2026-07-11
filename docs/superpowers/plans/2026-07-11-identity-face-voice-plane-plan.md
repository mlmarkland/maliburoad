# Identity Face-Voice Plane — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tag scenes with correct cast using face ∪ voice ∪ continuity (off-screen speech = in scene); ban neighbor-only writes; deliver Makato-reusable face/voice adapters and face↔voice linker.

**Architecture:** FaceAdapter (Rekognition), AsrDiarizeAdapter (Transcribe batch), VoiceAdapter (SageMaker SpeechBrain ECAPA / pyannote embeddings), IdentityLinker (bind spk→character, enroll voice), SceneTagger (continuity clusters + evidence). Phased P0→P5; long jobs always batched.

**Tech Stack:** Python FastAPI agent-curation, boto3 (Rekognition, Transcribe, S3, SageMaker Runtime), cast-bible SSOT, pytest, PowerShell green deploy (S3 zip for Lambda).

**Spec:** `docs/superpowers/specs/2026-07-11-identity-face-voice-plane-design.md` (Approved Principal 2026-07-11)

**Resolved defaults:**

| Param | Value |
|-------|--------|
| Face auto-write threshold | 96.0 |
| Continuity gap | 18 seconds |
| Neighbor act-wide write | **off forever** |
| Re-tag batch size | 100 scenes |
| Transcribe | batch full film first; act-slice fallback if job fails |
| Voice embed | SageMaker async + SpeechBrain ECAPA (pyannote optional diar fallback) |
| Off-screen speech | tags scene (voice_match) |

---

## File map

| File | Responsibility |
|------|----------------|
| `services/api/app/agent_curation/scene_tag_enrich.py` | SceneTagger: primary evidence + **continuity clusters** + later voice |
| `services/api/app/agent_curation/asr_transcribe.py` | **Create** — start/poll Transcribe jobs; write S3 JSON |
| `services/api/app/agent_curation/voice_identity.py` | **Create** — SageMaker enroll/match client + local mock for tests |
| `services/api/app/agent_curation/identity_linker.py` | **Create** — face↔spk↔voice bind + enroll windows |
| `services/api/app/agent_curation/flags.py` | New flags for continuity, voice, asr |
| `infra/green/AGENT-CURATION-FLAGS.json` | Green flag parity |
| `services/api/app/agent_curation/run.py` | Wire asr/linker/tag steps when flags on |
| `scripts/run-scene-tag-enrich.py` | Phased re-tag CLI (exists; extend continuity flags) |
| `scripts/run-asr-diarize-film.py` | **Create** — P2 film audio Transcribe |
| `scripts/run-identity-linker.py` | **Create** — P3 link + enroll |
| `scripts/export-gsc-lander-urls.py` | **Create** — P5 GSC URL list from catalog |
| `services/api/tests/test_scene_tag_enrich.py` | Continuity + scene-054 fixtures |
| `services/api/tests/test_cast_bible.py` | P0 CI expectations |
| `services/api/tests/test_character_refs.py` | P0 no alex stub |
| `services/api/tests/test_gen_secrets_paths.py` | P0 secret order |
| `services/api/tests/test_ops_catalog.py` | P0 secret order |
| `services/api/tests/test_identity_linker.py` | **Create** |
| `services/api/tests/test_asr_transcribe.py` | **Create** (pure parse/helpers) |
| `services/api/tests/test_voice_identity.py` | **Create** (mock client) |
| `infra/sagemaker/voice-embed/` | **Create** — container/handler stubs + README for P3 |
| `docs/CONTEXT-PORT.md` | Pointers to face-voice spec + plan |
| `docs/sessions/LATEST-SESSION.json` | Session status |
| `docs/superpowers/specs/2026-07-11-character-identity-perception-frame.md` | Continuity + voice notes (if not already) |
| `docs/gsc-handoff.md` | Cross-link generated URL file |

---

## PR / task DAG

```
P0 CI + primary evidence ──► P1 continuity re-tag ──► P2 Transcribe
                                      │                    │
                                      └──────────► P3 Voice + Linker
                                                         │
                                                         ▼
                                                   P4 SceneTagger voice
                                                         │
                                                         ▼
                                                   P5 API deploy + GSC prep
```

---

## Task P0.1: Fix CI tests (cast bible, secrets, character_refs)

**Files:**
- Modify: `services/api/tests/test_cast_bible.py`
- Modify: `services/api/tests/test_character_refs.py`
- Modify: `services/api/tests/test_gen_secrets_paths.py`
- Modify: `services/api/tests/test_ops_catalog.py`

- [ ] **Step 1: Align cast bible tests with full roster**

In `test_cast_bible.py`:
- `assert bible["version"] >= 1`
- `assert len(cast) >= 20`
- `assert result["total"] >= 20` on import tests
- Hugo actor: `assert "Andricopoulos" in (hugo.get("actor_name") or "")`
- Assert no `Alex` in bible names

- [ ] **Step 2: Fix character_refs to use principal, not alex**

```python
char_id = next(
    c["id"]
    for c in boot["characters"]
    if c["id"] in {
        "raymond-forrester",
        "sally-dorsey",
        "dorothy-crowder",
        "hugo-von-brandt",
    }
    or c.get("display_name") == "Raymond Forrester"
)
```

- [ ] **Step 3: Fix secret id expectations**

```python
GREEN_GEN_SECRETS = {
    "grok_imagine": (
        "maliburoad/gen/agent_curation",
        "maliburoad-imagine",
        "maliburoad/gen/grok_imagine_api_key",
    ),
    ...
}
# test_ops_catalog:
assert _secret_ids("grok_imagine")[0] == "maliburoad/gen/agent_curation"
assert "maliburoad-imagine" in _secret_ids("grok_imagine")
```

- [ ] **Step 4: Run tests**

```bash
cd services/api
python -m pytest tests/test_cast_bible.py tests/test_character_refs.py::test_plan_attaches_live_character_refs tests/test_gen_secrets_paths.py tests/test_ops_catalog.py::test_grok_imagine_uses_maliburoad_imagine_secret -q
```

Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add services/api/tests/test_cast_bible.py services/api/tests/test_character_refs.py services/api/tests/test_gen_secrets_paths.py services/api/tests/test_ops_catalog.py
git commit -m "test(api): align CI with full cast bible and agent_curation secrets"
```

---

## Task P0.2: Confirm primary-evidence SceneTagger (no neighbor-only write)

**Files:**
- Verify/modify: `services/api/app/agent_curation/scene_tag_enrich.py`
- Verify/modify: `services/api/tests/test_scene_tag_enrich.py`

**Already partially landed (primary_evidence_only_v2).** Ensure tests include:

- [ ] **Step 1: Confirm tests exist and pass**

```bash
cd services/api
python -m pytest tests/test_scene_tag_enrich.py -v
```

Required cases:
- `test_neighbor_only_does_not_write_names` (Sally FP)
- `test_apply_clears_neighbor_contamination_on_replace`
- bible_mention + strip stubs

- [ ] **Step 2: If missing, add failing test then implement until PASS**

- [ ] **Step 3: Commit any remaining gaps**

```bash
git add services/api/app/agent_curation/scene_tag_enrich.py services/api/tests/test_scene_tag_enrich.py
git commit -m "fix(scene_tag): enforce primary-evidence only (no neighbor-only writes)"
```

---

## Task P1.1: Continuity cluster pure functions (TDD)

**Files:**
- Modify: `services/api/app/agent_curation/scene_tag_enrich.py`
- Modify: `services/api/tests/test_scene_tag_enrich.py`

- [ ] **Step 1: Write failing tests for clustering**

```python
from app.agent_curation.scene_tag_enrich import build_continuity_clusters, apply_continuity_union

def test_build_continuity_clusters_gap():
    scenes = [
        {"id": "a", "start_tc": "00:04:09"},
        {"id": "b", "start_tc": "00:04:14"},
        {"id": "c", "start_tc": "00:04:33"},
        {"id": "d", "start_tc": "00:10:00"},  # far
    ]
    clusters = build_continuity_clusters(scenes, gap_sec=18.0)
    # a,b,c same cluster; d alone
    ids = [set(c) for c in clusters]
    assert {"a", "b", "c"} in ids or any({"a", "b", "c"}.issubset(s) for s in ids)
    assert any(s == {"d"} or "d" in s and len(s) == 1 for s in ids)

def test_scene_054_continuity_adds_raymond_not_sally():
    """Face on 054 = Dorothy only; 053/055 have Raymond → cluster union."""
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "scene-053",
                    "start_tc": "00:04:25",
                    "metadata": {},
                    "_face_hits": ["Dorothy Crowder", "Raymond Forrester"],
                },
                {
                    "id": "scene-054",
                    "start_tc": "00:04:33",
                    "metadata": {},
                    "_face_hits": ["Dorothy Crowder"],
                },
                {
                    "id": "scene-055",
                    "start_tc": "00:04:48",
                    "metadata": {},
                    "_face_hits": ["Raymond Forrester", "Dorothy Crowder"],
                },
            ]
        }
    }
    # Inject hits via apply path or helper under test
    out = apply_continuity_union(
        {
            "scene-053": ["Dorothy Crowder", "Raymond Forrester"],
            "scene-054": ["Dorothy Crowder"],
            "scene-055": ["Raymond Forrester", "Dorothy Crowder"],
        },
        catalog["assets"]["scenes"],
        gap_sec=18.0,
    )
    assert set(out["scene-054"]) == {"Dorothy Crowder", "Raymond Forrester"}
    assert "Sally Dorsey" not in out["scene-054"]
```

- [ ] **Step 2: Run — expect FAIL**

```bash
python -m pytest tests/test_scene_tag_enrich.py::test_build_continuity_clusters_gap tests/test_scene_tag_enrich.py::test_scene_054_continuity_adds_raymond_not_sally -v
```

- [ ] **Step 3: Implement helpers**

```python
def parse_tc_seconds(tc: str) -> float:
    # "HH:MM:SS" or "HH:MM:SS.ms"
    parts = (tc or "00:00:00").split(":")
    h, m = int(parts[0]), int(parts[1])
    s = float(parts[2]) if len(parts) > 2 else 0.0
    return h * 3600 + m * 60 + s

def build_continuity_clusters(
    scenes: list[dict[str, Any]], *, gap_sec: float = 18.0
) -> list[list[str]]:
    ordered = sorted(
        [s for s in scenes if isinstance(s, dict) and s.get("id")],
        key=lambda s: parse_tc_seconds(s.get("start_tc") or "00:00:00"),
    )
    if not ordered:
        return []
    clusters: list[list[str]] = []
    cur = [ordered[0]["id"]]
    prev_t = parse_tc_seconds(ordered[0].get("start_tc") or "00:00:00")
    for s in ordered[1:]:
        t = parse_tc_seconds(s.get("start_tc") or "00:00:00")
        if t - prev_t <= gap_sec:
            cur.append(s["id"])
        else:
            clusters.append(cur)
            cur = [s["id"]]
        prev_t = t
    clusters.append(cur)
    return clusters

def apply_continuity_union(
    face_by_scene: dict[str, list[str]],
    scenes: list[dict[str, Any]],
    *,
    gap_sec: float = 18.0,
) -> dict[str, list[str]]:
    clusters = build_continuity_clusters(scenes, gap_sec=gap_sec)
    out: dict[str, list[str]] = {sid: list(names) for sid, names in face_by_scene.items()}
    for cluster in clusters:
        union: set[str] = set()
        for sid in cluster:
            union.update(face_by_scene.get(sid) or [])
        names = sorted(union)
        for sid in cluster:
            out[sid] = names
    return out
```

Wire into `apply_scene_tag_enrich` after per-scene face/bible collection:
1. Collect `face_by_scene` primary names  
2. `unioned = apply_continuity_union(...)`  
3. For each scene, merge continuity names with evidence source `continuity_cluster`  
4. Never re-enable act-wide neighbor write (`use_neighbor` default **False** in flags)

- [ ] **Step 4: Tests PASS**

- [ ] **Step 5: Flags**

```python
"scene_tag_use_continuity": True,
"scene_tag_continuity_gap_sec": 18.0,
"scene_tag_use_neighbor": False,
```

- [ ] **Step 6: Commit**

```bash
git commit -m "feat(scene_tag): continuity clusters for multi-subpart scenes (scene-054)"
```

---

## Task P1.2: Phased full re-tag + S3 publish

**Files:**
- Use: `scripts/run-scene-tag-enrich.py`
- Write: `infra/green/LATEST-SCENE-TAG-ENRICH.json`

- [ ] **Step 1: Green assume-role** (`markland-deploy` → OrganizationAccountAccessRole)

- [ ] **Step 2: Re-enroll faces if needed**

```bash
python -c "from pathlib import Path; from app.agent_curation.identity_expand import re_enroll_from_preview; print(re_enroll_from_preview(Path('infra/green/char-ref-preview')))"
```

- [ ] **Step 3: Batches 0..8 of size 100**

```powershell
for ($i=0; $i -lt 9; $i++) {
  $args = @("scripts/run-scene-tag-enrich.py","--live","--batch-size","100","--batch-index","$i")
  if ($i -eq 8) { $args += "--publish-s3" }
  python @args
  if ($LASTEXITCODE -ne 0) { throw "batch $i failed" }
}
```

- [ ] **Step 4: Verify scene-054**

```python
# characters include Dorothy Crowder and Raymond Forrester; not Sally Dorsey
# character_evidence shows face_match and/or continuity_cluster
```

- [ ] **Step 5: Commit catalog + report**

```bash
git add services/api/data/fan-catalog.json hub/data/fan-catalog.json infra/green/LATEST-SCENE-TAG-ENRICH.json
git commit -m "chore(catalog): continuity re-tag v3 — scene-054 Dorothy+Raymond"
git push origin master
```

---

## Task P2.1: Transcribe ASR + diarization helpers (TDD)

**Files:**
- Create: `services/api/app/agent_curation/asr_transcribe.py`
- Create: `services/api/tests/test_asr_transcribe.py`
- Create: `scripts/run-asr-diarize-film.py`

- [ ] **Step 1: Failing tests for parsing Transcribe JSON**

```python
from app.agent_curation.asr_transcribe import parse_speaker_segments

def test_parse_speaker_segments_minimal():
    payload = {
        "results": {
            "speaker_labels": {
                "segments": [
                    {
                        "speaker_label": "spk_0",
                        "start_time": "4.5",
                        "end_time": "8.2",
                        "items": [],
                    }
                ]
            },
            "transcripts": [{"transcript": "hello"}],
        }
    }
    segs = parse_speaker_segments(payload)
    assert segs[0]["speaker"] == "spk_0"
    assert segs[0]["start"] == 4.5
    assert segs[0]["end"] == 8.2
```

- [ ] **Step 2: Implement parse + job helpers**

```python
def parse_speaker_segments(transcribe_json: dict) -> list[dict]:
    segs = []
    labels = (transcribe_json.get("results") or {}).get("speaker_labels") or {}
    for s in labels.get("segments") or []:
        segs.append({
            "speaker": s.get("speaker_label"),
            "start": float(s.get("start_time") or 0),
            "end": float(s.get("end_time") or 0),
        })
    return segs

def start_film_transcription(
    *,
    bucket: str,
    audio_key: str,
    out_prefix: str = "fan/transcripts/",
    language_code: str = "en-US",
    max_speakers: int = 12,
) -> dict:
    """StartTranscriptionJob with ShowSpeakerLabels=True."""
    import boto3, uuid
    job = f"malibu-film-{uuid.uuid4().hex[:10]}"
    client = boto3.client("transcribe", region_name="us-east-1")
    client.start_transcription_job(
        TranscriptionJobName=job,
        LanguageCode=language_code,
        Media={"MediaFileUri": f"s3://{bucket}/{audio_key}"},
        OutputBucketName=bucket,
        OutputKey=f"{out_prefix}{job}.json",
        Settings={
            "ShowSpeakerLabels": True,
            "MaxSpeakerLabels": max_speakers,
        },
    )
    return {"job_name": job, "output_key": f"{out_prefix}{job}.json"}
```

Audio key options (prefer existing):
1. If dedicated audio exists under source bucket, use it.  
2. Else extract wav via ffmpeg from `fan/film/source/MalibuRoad_MotionPicture.mp4` to `fan/audio/malibu-feature.wav` (phased script step).

- [ ] **Step 3: CLI `scripts/run-asr-diarize-film.py`**

Args: `--extract-audio`, `--start`, `--poll`, `--language en-US`

- [ ] **Step 4: Tests PASS + commit**

```bash
git commit -m "feat(asr): Transcribe diarization helpers + film job CLI"
```

---

## Task P2.2: Run Transcribe on green (phased)

- [ ] **Step 1: Ensure IAM** on lambda-role / markland-deploy path: `transcribe:StartTranscriptionJob`, `GetTranscriptionJob`, S3 read source + write transcripts

- [ ] **Step 2: Extract audio if needed (long-running — one shot)**

```bash
# ffmpeg from source mp4 → s3 fan/audio/malibu-feature.wav
```

- [ ] **Step 3: Start job + poll** until COMPLETED

- [ ] **Step 4: Write pointer** `infra/green/LATEST-TRANSCRIPT.json` with job name, S3 key, speaker count

- [ ] **Step 5: Commit pointer only (not multi-MB transcript)**

```bash
git commit -m "chore(green): Transcribe film diarization job pointer"
```

---

## Task P3.1: VoiceAdapter client + mock (TDD)

**Files:**
- Create: `services/api/app/agent_curation/voice_identity.py`
- Create: `services/api/tests/test_voice_identity.py`
- Create: `infra/sagemaker/voice-embed/README.md` (+ minimal `handler.py` stub)

- [ ] **Step 1: Failing tests**

```python
from app.agent_curation.voice_identity import VoiceIdentityClient, InMemoryVoiceStore

def test_enroll_and_match_cosine():
    store = InMemoryVoiceStore()
    client = VoiceIdentityClient(store=store, endpoint_name=None)  # local fake embed
    client.enroll("raymond-forrester", b"fake-audio-ray-1")
    hits = client.match(b"fake-audio-ray-2", threshold=0.5)
    # With deterministic fake embed from bytes hash, same char prefix → hit
    assert any(h["character_id"] == "raymond-forrester" for h in hits)
```

- [ ] **Step 2: Implement**

```python
class InMemoryVoiceStore:
    def __init__(self):
        self.by_char: dict[str, list[list[float]]] = {}
    def put(self, character_id: str, embedding: list[float]) -> str: ...
    def all(self) -> list[tuple[str, list[float]]]: ...

class VoiceIdentityClient:
    def __init__(self, *, store, endpoint_name: str | None, region: str = "us-east-1"):
        ...
    def _embed(self, audio: bytes) -> list[float]:
        if self.endpoint_name:
            # boto3 sagemaker-runtime invoke_endpoint async/sync
            ...
        # test fake: deterministic vector from sha256
        ...
    def enroll(self, character_id: str, audio: bytes) -> str: ...
    def match(self, audio: bytes, *, threshold: float = 0.75) -> list[dict]: ...
```

- [ ] **Step 3: SageMaker README** — container recipe, model artifact, IAM, endpoint name `maliburoad-voice-embed`, scale-to-zero notes

- [ ] **Step 4: Commit**

```bash
git commit -m "feat(voice): VoiceIdentityClient + in-memory store (SageMaker-ready)"
```

---

## Task P3.2: IdentityLinker face↔spk↔voice (TDD)

**Files:**
- Create: `services/api/app/agent_curation/identity_linker.py`
- Create: `services/api/tests/test_identity_linker.py`
- Create: `scripts/run-identity-linker.py`

- [ ] **Step 1: Failing test**

```python
from app.agent_curation.identity_linker import link_speakers_to_characters

def test_link_unique_face_during_speech():
    speech = [{"speaker": "spk_0", "start": 4.0, "end": 8.0}]
    # scene overlapping 4-8 has only Raymond face
    face_timeline = [
        {"t": 5.0, "characters": ["Raymond Forrester"]},
    ]
    bindings = link_speakers_to_characters(speech, face_timeline)
    assert bindings["spk_0"] == "raymond-forrester"  # or display→slug
```

- [ ] **Step 2: Implement linker**

```python
def link_speakers_to_characters(
    speech_segments: list[dict],
    face_events: list[dict],
    *,
    slugify,
) -> dict[str, str]:
    """Return spk_label -> character_id when unique face co-temporal."""
    ...
```

Enroll path: for each binding, extract audio [start,end] (ffmpeg), `VoiceIdentityClient.enroll`.

- [ ] **Step 3: CLI run against LATEST-TRANSCRIPT + catalog thumbs timeline**

- [ ] **Step 4: Commit**

```bash
git commit -m "feat(identity): face-spk-voice linker + CLI"
```

---

## Task P4: SceneTagger voice_match + off-screen rule

**Files:**
- Modify: `scene_tag_enrich.py` / flags / run.py
- Tests: voice_match tags scene with no face

- [ ] **Step 1: Test**

```python
def test_voice_match_tags_offscreen():
    # scene with empty face; voice_match Raymond in time range → characters include Raymond
    ...
```

- [ ] **Step 2: Load voice activity index** from linker output JSON  
  For each scene `[start,end)`, if voice of C overlaps → add `voice_match`

- [ ] **Step 3: Flags** `scene_tag_use_voice_match: true`

- [ ] **Step 4: Commit**

```bash
git commit -m "feat(scene_tag): voice_match presence (off-screen speech = in scene)"
```

---

## Task P5.1: API Lambda redeploy

**Files:**
- Use: `scripts/deploy-api-lambda-only.ps1` (S3 zip path for ffmpeg package)

- [ ] **Step 1: Deploy**

```powershell
$env:AWS_PROFILE = "markland-deploy"
pwsh scripts/deploy-api-lambda-only.ps1
```

- [ ] **Step 2: Smoke**

```
GET https://api.montgomerymarkland.com/ops/catalog/agent-curation/flags
# scene_tag_use_continuity true, neighbor false
```

- [ ] **Step 3: Commit only if script changes**

---

## Task P5.2: GSC checklist prep (URL list)

**Files:**
- Create: `scripts/export-gsc-lander-urls.py`
- Write: `infra/green/GSC-LANDER-URLS.txt`
- Update: `infra/green/LATEST-GSC-CHECKLIST.json`
- Touch: `docs/gsc-handoff.md` (link to generated file)

- [ ] **Step 1: Script**

```python
#!/usr/bin/env python3
"""Export seo_published hero lander URLs for GSC."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
# load hub/data/fan-catalog.json or services/api/data
# filter ops.seo_published and not needs_review and not spoiler
# URL: https://www.montgomerymarkland.com/scene/{seo_slug}.html
# write infra/green/GSC-LANDER-URLS.txt one URL per line
# print count
```

- [ ] **Step 2: Run + update checklist JSON**

```json
{
  "updated_at": "<ISO>",
  "property": "https://www.montgomerymarkland.com",
  "sitemap": "https://www.montgomerymarkland.com/sitemap.xml",
  "scene_landers": 40,
  "url_list": "infra/green/GSC-LANDER-URLS.txt",
  "status": "ready_for_principal_gsc",
  "next": "Submit sitemap / URL inspection in Search Console"
}
```

- [ ] **Step 3: Commit + push**

```bash
git commit -m "chore(gsc): export lander URL list for Search Console handoff"
git push origin master
```

---

## Task Doc: Bootstrap pointers

**Files:**
- `docs/CONTEXT-PORT.md`
- `docs/sessions/LATEST-SESSION.json`
- `~/.grok/memory/maliburoad-mlmarkland/MEMORY.md` (local, not necessarily git)

- [ ] **Step 1: CONTEXT-PORT** — link face-voice **spec** + **plan**

- [ ] **Step 2: LATEST-SESSION** — title, `identityFaceVoiceSpec`, `identityFaceVoicePlan`, next = execute P0

- [ ] **Step 3: Commit docs**

```bash
git commit -m "docs: wire face-voice plane spec/plan into bootstrap"
git push origin master
```

---

## Self-review (plan vs spec)

| Spec requirement | Task |
|------------------|------|
| Off-screen speech = in scene | P4 voice_match |
| Vocal core + audio-only path | P3 VoiceAdapter + P4 flags |
| Face↔voice link | P3.2 IdentityLinker |
| Transcribe diarization | P2 |
| SageMaker SpeechBrain/pyannote | P3.1 |
| Continuity clusters | P1.1–P1.2 |
| No neighbor-only | P0.2 |
| scene-054 Dorothy+Raymond, not Sally | P1.2 verify |
| CI fixes | P0.1 |
| API redeploy | P5.1 |
| GSC prep | P5.2 |
| Phased long jobs | P1.2 batches, P2 act/film, SageMaker async |

**Placeholder scan:** none intentional. SageMaker container build is README + stub in P3; full GPU image build is ops work documented in `infra/sagemaker/voice-embed/README.md`.

---

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-07-11-identity-face-voice-plane-plan.md`.

**Two execution options:**

1. **Subagent-Driven (recommended)** — fresh subagent per task, review between tasks  
2. **Inline Execution** — this session, batch with checkpoints  

**Which approach?**
