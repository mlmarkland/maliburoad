# Identity plane — face, voice, and scene presence

**Date:** 2026-07-11  
**Status:** Approved (Principal 2026-07-11)  
**Audience:** Malibu ENG, Makato multi-tenant product, harness packaging  
**Repo:** `maliburoad` (first dogfood); pattern elevates to Makato Identity plane  
**Related:**  
- Character identity perception frame — `docs/superpowers/specs/2026-07-11-character-identity-perception-frame.md`  
- Phase C conversion + scene_tag_enrich — `docs/superpowers/specs/2026-07-11-malibu-phase-c-conversion-hygiene-design.md`  
- Face ID tooling — `docs/superpowers/specs/2026-07-11-face-id-tooling-rekognition-design.md`  

---

## 1. Intent

Unify **who is in a scene** for film and audio tenants:

1. **Off-screen speech = in scene.** If a character is speaking (including OTS, reverse, partial body, diegetic dialogue where the speaker is not fully framed), they **must** be tagged on that scene/subpart.
2. **Vocal identity is core product** for Malibu and Makato. Some tenants may have **audio only** (no faces).
3. **Link faces to voices** so cast cards carry both biometric modalities and scene tags use the union of evidence.
4. **Never reintroduce neighbor contagion** (scene-054 Sally Dorsey FP): act-wide neighbor copy is forbidden.

---

## 2. Product presence rule

```
present(character, scene)  ⇔
    face_match(scene)
  ∨ voice_match(scene)          # enrolled speaker active in scene time span
  ∨ continuity_cluster(scene)   # face∪voice union over tight continuous subparts
  ∨ bible_mention(scene)        # text only, high confidence
```

| Source | Writes `metadata.characters`? | Notes |
|--------|-------------------------------|--------|
| `face_match` | **Yes** | Rekognition @ high conf (default ≥96%) |
| `voice_match` | **Yes** | Off-screen talking counts |
| `continuity_cluster` | **Yes** | Gap ≤ N seconds; union of face∪voice in cluster |
| `bible_mention` | **Yes** | Title/blurb/caption text only |
| Act-wide `neighbor` | **No** | Caused scene-054 Sally FP |

Evidence is stored per name:

```text
metadata.character_evidence = {
  "Dorothy Crowder": ["face_match"],
  "Raymond Forrester": ["continuity_cluster", "voice_match"]
}
metadata.character_sources = ["face_match", "continuity_cluster", ...]  # rollup
```

---

## 3. Case studies (ground truth)

### 3.1 scene-054 — neighbor contagion (false Sally)

| | |
|--|--|
| Scene | `scene-054` · Psychedelic Reverie · A1.1 · 00:04:33 |
| Wrong tags (v1) | Dorothy, Raymond, **Sally** via `face_match,neighbor` |
| Face @96% on 054 | **Dorothy only** |
| Face in window 049–059 | Raymond on 049,050,053,055,057–059; Sally **never** |
| Root cause | Neighbor radius-2 in A1.1 (111 scenes) + merge retained neighbor names |
| Fix | Primary evidence only + continuity cluster (not act neighbor) |

### 3.2 scene-054 — Raymond presence (true)

| | |
|--|--|
| Truth | Raymond is in the continuous beat; jaw/partial head; **voice speaking** |
| Face alone on 054 | Misses Raymond (even @80%) |
| Continuity | Union of face hits in gap-cluster restores Raymond without Sally |
| Voice | Required when **no face in cluster** but speech belongs to enrolled character |

---

## 4. Architecture — Makato Identity plane

```
                    ┌─────────────────────────┐
                    │     Cast bible SSOT     │
                    │  character_id, names    │
                    └───────────┬─────────────┘
                                │
         ┌──────────────────────┼──────────────────────┐
         ▼                      ▼                      ▼
┌─────────────────┐  ┌──────────────────┐  ┌────────────────────┐
│  FaceAdapter    │  │ AsrDiarizeAdapter│  │   VoiceAdapter     │
│  Rekognition    │  │ Amazon Transcribe│  │ SageMaker async    │
│  collection     │  │ batch + diarize  │  │ SpeechBrain ECAPA  │
│                 │  │ → spk_i, t0,t1   │  │ / pyannote embed   │
└────────┬────────┘  └────────┬─────────┘  └─────────┬──────────┘
         │                    │                      │
         └────────────────────┼──────────────────────┘
                              ▼
                    ┌─────────────────────┐
                    │   IdentityLinker    │
                    │ face ↔ spk ↔ voice  │
                    │ enroll voice under  │
                    │ character_id        │
                    └──────────┬──────────┘
                               ▼
                    ┌─────────────────────┐
                    │    SceneTagger      │
                    │ face∪voice∪cluster  │
                    │ → catalog metadata  │
                    └─────────────────────┘
```

### 4.1 FaceAdapter (existing + hygiene)

- **Tool:** AWS Rekognition collection (`maliburoad-char-identity` on Malibu green).
- **Seeds:** Principal / film face crops under char-ref-preview / S3.
- **API shape:** `match_faces(image) → [{character_id, similarity}]`.
- **Threshold:** default 96% for auto-write; continuity may use same hits only (no lower thresh by default).

### 4.2 AsrDiarizeAdapter

- **Tool:** **Amazon Transcribe** batch (`StartTranscriptionJob`) with **speaker partitioning** (diarization).
- **Input:** Film/mezz audio object on S3 (or extracted act slices for reliability).
- **Output:** JSON under `s3://…/fan/transcripts/{job_id}.json` with:
  - words + times  
  - `spk_0`…`spk_N` segments `{speaker, start, end, text}`  
- **Custom vocabulary:** cast bible display names + actors (optional accuracy boost).
- **Limits:** Transcribe labels **anonymous** speakers only — it does **not** return “Raymond Forrester.” Naming is our linker’s job.
- **Not used:** Amazon Connect Voice ID (closed to new customers / EOL path).

### 4.3 VoiceAdapter (vocal matching — core)

- **Tool:** **SageMaker asynchronous endpoint** serving:
  - **SpeechBrain ECAPA** (or equivalent) speaker embeddings for enroll + cosine match  
  - Optional: pyannote for diarization fallback if Transcribe unavailable for a language/tenant  
- **API shape (Makato-stable):**
  - `enroll(character_id, audio_bytes|s3_uri) → voice_embedding_id`  
  - `match(audio_bytes|s3_uri, threshold) → [{character_id, score}]`  
  - `delete(character_id, voice_embedding_id)`  
- **Storage:** embeddings + metadata in tenant S3 / Dynamo (e.g. `fan/voices/{character_id}/…` + index table).
- **Audio-only tenants:** VoiceAdapter + AsrDiarize only; FaceAdapter disabled by flag.

### 4.4 IdentityLinker (face ↔ voice)

**Goal:** Bind anonymous `spk_i` and durable voice embeddings to cast bible `character_id`.

**Link algorithm (batch after faces + transcript available):**

1. For each speech segment `S = {spk, t0, t1}`:  
2. Collect face_match hits on scenes/keyframes overlapping `[t0, t1]`.  
3. If high-conf face set is **unique character C** (or one dominant C):  
   - Bind `spk → C` for this job (session map).  
   - **Enroll** voice embedding from audio window `[t0,t1]` under C (quality gate: min duration, single-speaker).  
4. If ambiguous faces: skip enroll; keep `spk` unbound.  
5. Persist bindings: `character.voice_ids[]`, `character.face_ids[]`, job map `spk→character_id`.

**Match algorithm (ongoing):**

1. New speech window → VoiceAdapter.match → character_id.  
2. Tag all scenes overlapping that window with `voice_match` (**off-screen = present**).

### 4.5 SceneTagger

**Inputs:** face hits per scene, voice matches by time, continuity clusters, bible mentions.  
**Output:** `metadata.characters`, `character_evidence`, `character_sources`, provenance `agent_curation`.

**Continuity cluster:**

- Sort scenes by `start_tc`.  
- Cluster while gap ≤ **N seconds** (default **15–20s**, configurable).  
- Cluster cast = union of face_match ∪ voice_match in cluster.  
- Apply cluster cast to every subpart (with optional soft max).  
- **Does not** pull from entire act_segment (A1.1 = 111 scenes was the Sally bug).

**ops_manual:** merge only; never delete Principal chips; fill-only other fields.

---

## 5. Tool decision summary

| Need | Chosen tool | Rejected |
|------|-------------|----------|
| Face ID | Rekognition collection | Grok vision for pixels |
| ASR + diarization | Amazon Transcribe batch | Connect Voice ID (EOL/new closed) |
| Named vocal match | SageMaker + SpeechBrain ECAPA / pyannote embed | Transcribe alone (no enroll) |
| Face↔voice | Makato IdentityLinker | Single-vendor magic API (does not exist on AWS) |
| Multi-tenant | Adapter interfaces + flags | Hardcode Malibu paths only |

---

## 6. Phased delivery (recommended order)

| Phase | Deliverable | Success |
|-------|-------------|---------|
| **P0** | CI test fixes; primary-evidence rule (no neighbor-only writes); docs/memory | CI green; Sally-class FP path closed |
| **P1** | Continuity clusters + phased re-tag (batch 100) + S3 catalog | scene-054 includes Dorothy+Raymond; not Sally; coverage reported |
| **P2** | Film audio → Transcribe diarize jobs → `fan/transcripts/` | Full-film (or act) transcript with spk labels |
| **P3** | SageMaker voice embed endpoint + enroll/match API + linker | spk→character bindings; voice bank for main cast |
| **P4** | SceneTagger voice_match + off-screen rule; audio-only tenant flags | Audio-only dogfood path documented |
| **P5** | API Lambda redeploy (S3 zip); GSC URL list / checklist prep | Ops `full_curation` current; GSC ready for Principal |

**Parallelism:** GSC prep (URL list from hub) can run anytime after hub deploy (already live). Do not block P1–P4 on GSC.

**Reliability:** All long jobs phased (Transcribe by act; re-tag by batch_index; SageMaker async).

---

## 7. Malibu wiring

| Path | Role |
|------|------|
| `agent_curation/scene_tag_enrich.py` | SceneTagger v2+ (continuity + later voice) |
| `agent_curation/identity_expand.py` | Face densify / enroll |
| `scripts/run-scene-tag-enrich.py` | CLI phased batches |
| New: `agent_curation/asr_transcribe.py` | P2 Transcribe jobs |
| New: `agent_curation/voice_identity.py` | P3 client to SageMaker |
| New: `agent_curation/identity_linker.py` | P3 face↔spk↔voice |
| `infra/green/char-ref-preview/` + S3 | Face seeds |
| `s3://…/fan/transcripts/` | ASR+diarize JSON |
| `s3://…/fan/voices/` | Voice enroll artifacts |

Flags (illustrative):

```json
{
  "run_scene_tag_enrich": true,
  "scene_tag_use_face_match": true,
  "scene_tag_use_voice_match": true,
  "scene_tag_use_continuity": true,
  "scene_tag_continuity_gap_sec": 18,
  "scene_tag_use_neighbor": false,
  "run_asr_diarize": true,
  "run_voice_enroll": true
}
```

---

## 8. Non-goals (v1)

- Real-time streaming diarization in ops UI  
- Amazon Connect Voice ID  
- Perfect multi-speaker cocktail-party separation beyond Transcribe/pyannote limits  
- Auto-seo_published from identity (conversion HITL stays)  
- Film-unknown harvest on Lambda (remains CLI)  

---

## 9. Testing

| Layer | Cases |
|-------|--------|
| Unit | Neighbor-only does not write; continuity unions face hits; ops_manual merge |
| Unit | scene-054 fixture: face Dorothy + cluster Raymond → both; no Sally |
| Integration | Transcribe fixture JSON → linker binds spk when face co-temporal |
| Integration | Voice match tags scene with no face hit |
| Dry-run / phased | Batch 0..N reports; coverage + evidence distribution |
| Regression | No act-wide neighbor; cast bible stubs never reappear |

---

## 10. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Voice enroll from multi-speaker windows | Min duration + single-spk confidence; enroll only when face unique |
| Transcribe cost on full film | One-time full job; act slices; cache transcript |
| SageMaker cold start | Async endpoint; scale-to-zero; batch enroll |
| Over-tag from huge continuity gaps | Cap gap_sec; optional max cluster duration |
| Partial face never matches | Continuity + voice; not lower face thresh globally |

---

## 11. Success metrics

- **scene-054:** characters include Dorothy + Raymond; exclude Sally; evidence lists face and/or continuity/voice.  
- **Coverage:** high fraction of scenes with ≥1 non-stub character where face or speech exists; empty only for true silence/no-cast.  
- **Audio-only path:** document + flag path without Rekognition.  
- **CI:** cast bible / secrets / scene_tag tests green.  

---

## 12. Approval

- Principal approved design direction 2026-07-11 (presence rule, full better stack, SageMaker+SpeechBrain/pyannote for voice).  
- **Next:** Principal review of this file → writing-plans → implement P0→P5.

---

*End of design.*
