# NVIDIA Film Intelligence Plane — OPS Curation + Swarm Craft

| Field | Value |
|-------|-------|
| **Date** | 2026-06-24 |
| **Status** | **Superseded** — see `2026-06-24-film-intelligence-fractalizer-design.md` |
| **Repo** | `C:\dev\maliburoad` |
| **AWS Green** | `371397508650` · `us-east-1` · prefix `maliburoad-*` |
| **Harness spoke** | Read-only MCP tools + EPS node pointer (`markland-makato-harness`) |
| **Parent** | `2026-06-21-malibu-road-conversion-phase-design.md` · `2026-06-20-green-mezzanine-factory-design.md` |
| **NVIDIA stack** | Metropolis VSS 3 (primary) · TAO 7 (phase 2 fine-tune) · Cosmos 3 (deferred) |
| **Wedge** | **A** OPS hero curation + character mining · **B** Swarm clip+hook craft |
| **Deployment** | **D** — NIM API indexing now; migrate to green EKS GPU jobs when proven |

---

> **Superseded 2026-06-24** by Film Intelligence Fractalizer (FIF) and harness Intelligence Fractalizer Platform. This NVIDIA-only monolith is retained for historical context only.

---

## 1. Executive summary

Malibu Road gains a **Film Intelligence Plane (FIP)** — an offline, cloud-hosted semantic layer over the canonical mezzanine master and 886-scene catalog. NVIDIA **VSS 3** provides long-video summarization, dense captions, semantic search (Cosmos-Embed1), and VLM Q&A (Cosmos-Reason2 via NIM). The plane powers two HITL workflows:

| Wedge | Problem today | FIP outcome |
|-------|---------------|-------------|
| **A — OPS** | Hero curation long pole; character stubs; heuristic `character-ref-mine.mjs` | NLP scene search, Hero Curator rankings, Character Miner anchor proposals |
| **B — Swarm** | Phase 1 text-only hooks; PR-12 mood thumb pick without semantic clip match | Craftsmith: segment-conditioned 15–30s clip + caption variants + verification |

**Not in v1:** Live RTSP/DeepStream, Metropolis warehouse/smart-city blueprints, Cosmos 3 world-model generation, always-on GPU clusters.

**Harness role:** Orchestration and READ-only portfolio tools (`malibu_film_search`, `malibu_film_summarize_act`). Malibu `maliburoad-swarm-mission` remains the HUNT executor; harness does not duplicate swarm semantics.

**Sequencing:** Malibu Phase C spoke. Does not block Makato Operator customer-ready Phase A.

---

## 2. Problem

| Gap | Evidence | Risk |
|-----|----------|------|
| No semantic film index | Mezzanine factory outputs HLS + optional scene-detect; catalog has timecodes only | OPS and swarm cannot answer "find the cult-indie LSD hotel moment" |
| Hero curation throughput | 32 hero stubs, 1 reviewed; character tagging is OPS-1 long pole | GSC / hub landers blocked on `seo_published` |
| Character mining is heuristic | `character-ref-mine.mjs` offline scripts | Tier A anchor quality varies; PR-CR-2 batch slow |
| Swarm craft is text-only | `swarm_supervisor` `_craft_hooks()` templates | Placement bundles lack clip-scene alignment for campaign mode |
| PR-12 partial | `pick_swarm_hero()` hash/mood match only | Thumbs may not match hook narrative |

---

## 3. Goals and non-goals

### Goals

1. **Index once per mezzanine promotion** — embeddings + dense captions keyed by `scene_id`.
2. **OPS Film Search** — natural-language retrieval with preview-clip deep links.
3. **Hero Curator** — ranked hero candidates with VLM rationale for Montgomery HITL.
4. **Character Miner** — frame/timecode anchor proposals per `character_id` (feeds PR-CR-2).
5. **Craftsmith** — swarm craft step: segment + hook → clip + captions + `hero_scene_id`.
6. **Clip Verifier** — pre-placement VLM check that thumb matches claimed scene (VSS alert-verification pattern).
7. **Cloud-only** — no local GPU; NIM API for v1 indexing and inference.

### Non-goals (v1)

- Real-time video streams (RT-CV, Kafka live pipelines)
- Public fan-facing NLP search (ops + swarm internal only)
- Auto-publish heroes or bundles without HITL
- TAO 7 fine-tune loop (deferred to FIP-T1)
- Cosmos 3 synthetic video generation
- Replacing FFmpeg `preview-clip` or mezzanine MediaConvert pipeline

---

## 4. Architecture

```
fan/film/source/MalibuRoad_MotionPicture.mp4
fan/catalog.json (886 scenes, timecodes, act_segment)
        │
        ▼
┌─────────────────────────────────────────┐
│  maliburoad-film-indexer (SFN + Lambda) │
│  VSS LVS chunk → dense captions         │
│  Cosmos-Embed1 (NIM) → vectors          │
│  Trigger: LATEST-MEZZANINE promote      │
└─────────────────┬───────────────────────┘
                  ▼
┌─────────────────────────────────────────┐
│  Scene Knowledge Store (green VPC)      │
│  OpenSearch: malibu-film-scenes-v1      │
│  Dynamo: maliburoad-film-scene-intel    │
│  Pointer: infra/green/LATEST-FILM-INTEL │
└──────────┬──────────────────┬───────────┘
           │                  │
    ┌──────▼──────┐    ┌──────▼──────┐
    │  OPS (A)    │    │  Swarm (B)  │
    │  search UI  │    │  craft step │
    │  hero/char  │    │  verifier   │
    └──────┬──────┘    └──────┬──────┘
           │                  │
           └────────┬─────────┘
                    ▼
              HITL queues
         ops.montgomerymarkland.com
         PlaceWorkflow bundles
```

### 4.1 NVIDIA component mapping

| Capability | VSS 3 / NIM | Malibu use |
|------------|-------------|------------|
| Long video summarization | LVS workflow | Act/segment `dense_caption` on catalog scenes |
| Semantic search | Video Search + Cosmos-Embed1 NIM | OPS NLP + Craftsmith clip retrieval |
| VLM Q&A | Cosmos-Reason2-8B NIM | Hero rationale, character presence checks |
| Alert verification | Alert Verification Service pattern | Clip Verifier pre-placement |
| Fine-tune (FIP-T1) | TAO 7 Cosmos-Embed LoRA | Cult-indie / neo-noir motif retrieval after 20+ confirmed heroes |

### 4.2 Deployment path D

| Phase | Indexing | Inference (search/Q&A) | Rationale |
|-------|----------|------------------------|-----------|
| **v1 (now)** | NIM API — batch calls from indexer Lambda/SFN | NIM API from `maliburoad-film-intel` Fargate service | Lowest ops burden; prove pipeline |
| **v2 (migrate)** | EKS `Job` on spot `g5.xlarge` or `p4d` in green VPC | Self-hosted NIM on EKS or keep NIM API for burst | Data residency; lower per-run cost at scale |

**Migration trigger:** Three successful full-film re-index runs via NIM v1 with stable catalog linkage AND monthly NIM indexing cost exceeds `$400` for two consecutive months OR Principal requests VPC-only indexing.

**v1 guardrails:** Index only on `LATEST-MEZZANINE.json` `active_profile` promotion (HITL-gated). Re-index debounce: minimum 7 days between manual runs. Mission budget cap: `$150` per index run (CloudWatch alarm).

---

## 5. Agents

| Agent | Wedge | Invoker | Input | Output | HITL |
|-------|-------|---------|-------|--------|------|
| **Film Indexer** | Shared | Mezzanine SFN post-step or `run-film-index.ps1` | Master MP4 + catalog scenes | OpenSearch docs + `LATEST-FILM-INTEL.json` | Auto on promote |
| **Scene Scout** | A | Ops UI / API | NL query | Ranked `scene_id[]` + preview-clip params | User picks scene |
| **Hero Curator** | A | Ops hero panel | Segment + cast bible + hero lane | Top 8 scenes + `hero_score` + draft blurb | Montgomery PATCH hero |
| **Character Miner** | A | Ops characters tab / API | `character_id` | Anchor candidates (tc, frame S3 key, angle) | Tier A approve (PR-CR) |
| **Craftsmith** | B | `swarm_supervisor` craft step | `segment` + hook template | Clip tc range + 3 captions + `hero_scene_id` | Bundle `committed` |
| **Clip Verifier** | B | Pre-placement hook | Bundle thumb + claimed scene | `confirmed` / `rejected` + trace | Blocks send if rejected |

### 5.1 Swarm supervisor change (FIP-B1)

Replace text-only `_craft_hooks()` path when `film_intel_enabled=true`:

```
scout → craft (Craftsmith) → bundle (existing HITL) → measure
```

Bundle metadata additions:

```json
{
  "provenance": "swarm",
  "source_ref": {
    "swarm_hook_id": "hook-1",
    "hero_scene_id": "scene-042",
    "clip_start_tc": "00:12:04:00",
    "clip_end_tc": "00:12:22:00",
    "embedding_cluster": "cult-indie-psychedelic-hotel"
  }
}
```

### 5.2 OPS integrations (FIP-A1/A2)

- **Film Search panel** — beside ops viewport; uses `POST /ops/film/search`.
- **Hero Curator** — "Suggest heroes" on hero lane; pre-fills `seo_title`, `decode_blurb` drafts (editable).
- **Character Miner** — "Mine anchors" on Characters tab; outputs presigned frames for Tier A approval.
- **PR-OPS-UX-2 synergy** — Character Miner suggestions feed ghost chips; `ops_manual` promotion rules unchanged.

---

## 6. Data model

### 6.1 Pointer `infra/green/LATEST-FILM-INTEL.json`

```json
{
  "status": "active",
  "index_version": "v1",
  "mezzanine_profile": "v1-hls-standard",
  "mezzanine_run_id": "20260620T025757Z",
  "indexed_at": "2026-06-24T00:00:00Z",
  "embedding_model": "nvidia/Cosmos-Embed1-448p",
  "vlm_model": "nvidia/cosmos-reason2-8b",
  "index_backend": "nim_api",
  "opensearch_index": "malibu-film-scenes-v1",
  "scene_count": 886,
  "cost_usd_estimate": 0
}
```

### 6.2 OpenSearch document (per scene)

| Field | Source |
|-------|--------|
| `scene_id` | catalog |
| `start_tc`, `end_tc` | catalog |
| `act_segment` | catalog `browse.act_segment` |
| `dense_caption` | VSS LVS |
| `embedding` | Cosmos-Embed1 (scene clip or key frames) |
| `visual_motifs[]` | VLM extract (optional v1) |
| `hero_score` | Hero Curator (nullable until run) |
| `characters_mentioned[]` | VLM + cast bible cross-ref |

### 6.3 Catalog patch rules

- Indexer may write `metadata.dense_caption`, `metadata.visual_motifs`, `metadata.hero_score_suggested`.
- **Never** overwrite `metadata.characters`, `metadata.enrichment_source`, or hero fields when `enrichment_source: ops_manual`.
- Hero Curator writes go to **draft** fields (`hero_draft_*`) until Montgomery saves via existing PATCH.

### 6.4 Secrets (green SM)

| Secret | Keys |
|--------|------|
| `maliburoad/film-intel/nim` | `NIM_API_KEY`, endpoint URLs |
| `maliburoad/film-intel/opensearch` | `OPENSEARCH_ENDPOINT`, basic auth |

---

## 7. API surfaces (Malibu green)

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| `POST` | `/ops/film/search` | Ops session | Scene Scout NL query |
| `POST` | `/ops/film/scenes/{id}/suggest-hero` | Ops session | Hero Curator for one scene |
| `POST` | `/ops/film/hero-lane/suggest` | Ops session | Hero Curator batch (top 8) |
| `POST` | `/ops/film/characters/{id}/mine-anchors` | Ops session | Character Miner |
| `GET` | `/ops/film/intel/status` | Ops session | Index health + pointer |
| `POST` | `/internal/swarm/craft` | IAM (supervisor Lambda) | Craftsmith |
| `POST` | `/internal/swarm/verify-clip` | IAM (placement) | Clip Verifier |

**Clip delivery:** Agents return `scene_id` + timecodes; clients call existing `GET /fan/assets/{id}/preview-clip`.

---

## 8. Harness integration (read-only)

| Tool | Repo | Purpose |
|------|------|---------|
| `malibu_film_search` | harness MCP | EPS / mission READ: NL → scene list |
| `malibu_film_summarize_act` | harness MCP | EPS weekly: act segment summary |

Implementation: thin HTTP client in harness calling Malibu `/ops/film/*` with spoke token — no GPU in harness account `725652782233`.

EPS portfolio node: `malibu_film_intel` — state from `LATEST-FILM-INTEL.json` mirror in corporate ops bucket.

---

## 9. AWS resources (green)

| Resource | Name | Notes |
|----------|------|-------|
| OpenSearch domain | `maliburoad-film-intel` | VPC-only; t3.small.search × 2 (v1) |
| DynamoDB | `maliburoad-film-scene-intel` | scene_id PK; index metadata |
| Step Functions | `maliburoad-film-indexer` | Chunk film → NIM → bulk index |
| Lambda | `maliburoad-film-intel-api` | Ops + internal routes (or extend API Lambda) |
| ECS Fargate | `maliburoad-film-intel` | VSS agent MCP adapter (CPU); calls NIM |
| S3 | existing creatives bucket | Index artifacts under `fan/film/intel/{run_id}/` |
| IAM | `maliburoad-film-intel` | S3 read, OpenSearch, NIM egress, no god account |

**v2 addition:** EKS namespace `film-intel` + GPU node pool + NIM self-host Helm (documented in FIP-0 plan, not v1 scope).

---

## 10. Phased delivery

| Phase | PR / ID | Deliverable | Depends |
|-------|---------|-------------|---------|
| **FIP-0** | `PR-FIP-0-foundation` | OpenSearch, secrets, indexer SFN, pointer, smoke index 5 scenes | Mezzanine active pointer |
| **FIP-A1** | `PR-FIP-A1-ops-search` | Scene Scout API + ops search UI | FIP-0 |
| **FIP-A2** | `PR-FIP-A2-hero-char` | Hero Curator + Character Miner | FIP-A1 |
| **FIP-B1** | `PR-FIP-B1-swarm-craft` | Craftsmith in `swarm_supervisor` | FIP-0 (search only) |
| **FIP-B2** | `PR-FIP-B2-clip-verify` | Clip Verifier pre-placement | FIP-B1 |
| **FIP-M1** | `PR-FIP-M1-eks-migrate` | EKS GPU indexer (path D v2) | FIP-0 stable 3 runs |
| **FIP-T1** | `PR-FIP-T1-tao-finetune` | TAO 7 Cosmos-Embed LoRA | 20+ confirmed heroes |

**Parallelism:** FIP-A1 and FIP-B1 can start after FIP-0; A2 and B2 are independent.

---

## 11. Novel production usages

1. **Hero score pre-rank** — Montgomery reviews top 8 of 32 stubs per session instead of linear queue.
2. **Segment-conditioned craft** — Craftsmith retrieves clips from embedding clusters tagged `cult-indie`, `mkultra`, etc., matching TAM psychology not just mood hash.
3. **Placement lineage** — Bundle `source_ref.embedding_cluster` feeds scorecard PR-9 attribution (which visual moments drove Tubi vs Amazon UTMs).
4. **Mezzanine profile diff** — Re-index after `v2-genai-source` promote; caption drift report before HITL mezzanine promotion.
5. **Character bible closed loop** — Accepted Tier A anchors improve Character Miner prompts on re-index without TAO fine-tune.
6. **EPS film spoke** — Harness READ summaries per act for principal weekly brief (no new EPS send path).

---

## 12. Testing and acceptance

| Test | Criterion |
|------|-----------|
| Index smoke | 5 known scenes retrieve correct `scene_id` via NL query |
| Hero Curator | Top-8 includes ≥3 scenes Montgomery independently agrees are hero-worthy |
| Character Miner | ≥1 Tier A anchor per principal character within 2 mining runs |
| Craftsmith | HITL bundle includes clip preview matching segment hook (Clip Verifier `confirmed`) |
| Cost | Single full-film NIM index < `$150` |
| Isolation | No god account `100002491542` writes; green only |
| HITL | Zero auto-publish of hero or bundle |

---

## 13. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| VSS AWS one-click K8s brittle | v1 avoids full blueprint; NIM API + minimal Fargate adapter |
| NIM cost at scale | Path D migration to EKS spot; index-on-promote only |
| VLM hallucination on characters | Character Miner outputs are proposals only; Tier A requires real film frames (PR-CR rule) |
| Catalog drift | Index version tied to `mezzanine_run_id`; stale index warning in ops UI |
| Scope creep into Cosmos 3 gen | Explicit non-goal; no synthetic public outputs |

---

## 14. References

| Doc | Path |
|-----|------|
| VSS 3 docs | https://docs.nvidia.com/vss/latest/index.html |
| VSS GitHub | https://github.com/NVIDIA-AI-Blueprints/video-search-and-summarization |
| TAO 7 release | https://docs.nvidia.com/tao/tao-toolkit/latest/text/release_notes.html |
| Mezzanine factory | `docs/superpowers/specs/2026-06-20-green-mezzanine-factory-design.md` |
| Character ref factory | `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md` |
| Swarm platform | `docs/superpowers/specs/2026-06-14-maliburoad-swarm-platform-design.md` |
| PR-12 swarm hero | `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` § PR-12 |
| Conversion phase | OPS-1 hero lane · PR-CR-2 mining |

---

*End of design document — wedge A+B, deployment path D.*