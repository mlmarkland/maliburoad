# Film Intelligence Fractalizer (FIF) — Malibu Vertical

| Field | Value |
|-------|-------|
| **Date** | 2026-06-24 |
| **Status** | Draft — awaiting principal sign-off |
| **Repo** | `C:\dev\maliburoad` |
| **Platform** | `markland-makato-harness/docs/superpowers/specs/2026-06-24-intelligence-fractalizer-platform-design.md` |
| **Tenant / vertical** | `markland` / `film_malibu` |
| **AWS Green** | `371397508650` · `us-east-1` |
| **Wedge** | **A** OPS hero + character mining · **B** Swarm clip+hook craft |
| **Supersedes** | `2026-06-24-nvidia-film-intelligence-plane-design.md` |

---

## 1. Executive summary

**Film Intelligence Fractalizer (FIF)** is the Malibu implementation of the harness-canonical **Intelligence Fractalizer Platform**. It fractalizes film intelligence into per-task **fractalizers**, each bound to the best backend after eval (Bedrock, NVIDIA VSS/NIM, Rekognition, Transcribe — not one vendor).

| Principle | Rule |
|-----------|------|
| **Canonical truth** | Entity graph keyed by `scene_id` — not any vector DB |
| **HITL** | Agents author; principal **rejects** only; silence = accept |
| **Eval** | Per-slot winners (E1–E7); fills `FILM-INTEL-FRACTALIZER-MANIFEST.json` |
| **Extensibility** | Same platform redeploys to S2R `construction_ops` (harness stub in v1) |

---

## 2. Problem (unchanged wedge A+B)

| Gap | FIF response |
|-----|--------------|
| No semantic film index | Indexer fractalizers → scene graph |
| OPS-1 hero long pole | `rank.hitl` fractalizer + reject-only queue |
| Character mining heuristic | `mine.anchors` = Rekognition + Converse |
| Swarm text-only craft | `craft.clip` + `craft.copy` fractalizers in supervisor |
| PR-12 weak thumb match | `verify.multimodal` before placement |

---

## 3. Architecture

```
fan/catalog.json + mezzanine (LATEST-MEZZANINE.json)
        │
        ▼
maliburoad-film-indexer (SFN)
  ├─ caption.dense fractalizers (VSS LVS ∥ BDA → eval winner)
  ├─ retrieve.* index writers
  ├─ index.faces (Rekognition)
  └─ transcribe → text index
        │
        ▼
Scene entity graph
  S3 fan/film/intel/{run_id}/entities/{scene_id}/
  Dynamo maliburoad-film-scene-intel
  Pointer infra/green/LATEST-FILM-INTEL.json
  Manifest infra/green/FILM-INTEL-FRACTALIZER-MANIFEST.json
        │
   ┌────┴────┐
   ▼         ▼
 OPS (A)   Swarm (B)
 reject    reject
 ledger    ledger
```

### 3.1 Fractalizer manifest (Malibu v0 — pre-eval)

Path: `infra/green/FILM-INTEL-FRACTALIZER-MANIFEST.json`  
Schema: `markland-makato-harness/schemas/intelligence-fractalizer-manifest.schema.json`

| Slot | Primary (hypothesis) | Challengers | Fusion |
|------|---------------------|-------------|--------|
| `retrieve.visual` | `nvidia.cosmos-embed` | `bedrock.nova-multimodal` | `rrf` |
| `retrieve.text` | `bedrock.kb` | `aws.transcribe` | `rrf` |
| `caption.dense` | `nvidia.vss.lvs` | `bedrock.bda` | eval picks |
| `summary.aggregate` | `nvidia.vss.lvs` | `bedrock.converse` | cascade |
| `rank.hitl` | fusion + `bedrock.converse` | — | — |
| `index.faces` | `aws.rekognition` | — | — |
| `mine.anchors` | `aws.rekognition` + `bedrock.converse` | — | cascade |
| `craft.clip` | fusion retrieve | — | `rrf` |
| `craft.copy` | `bedrock.converse` | — | — |
| `verify.multimodal` | `bedrock.converse` | `nvidia.vss.verify` | `vote` |

Post-eval: update `primary` and `eval_scores` per slot; no wholesale vendor flip.

### 3.2 Agents → fractalizer slots

| Agent | Slots used | Orchestrator |
|-------|------------|--------------|
| **Film Indexer** | caption, retrieve, index.faces, transcribe | Mezzanine SFN post-step |
| **Scene Scout** | retrieve.visual + retrieve.text | Ops API |
| **Hero Curator** | rank.hitl, craft.copy (draft blurbs) | Ops API |
| **Character Miner** | mine.anchors, index.faces | Ops API / PR-CR |
| **Craftsmith** | craft.clip, craft.copy | `swarm_supervisor` |
| **Clip Verifier** | verify.multimodal | Placement pre-hook |

---

## 4. HITL: reject-only

```
Agent proposes → written to entity graph (draft)
        │
        ▼
Exposure window (ops UI / placement queue)
        │
        ├─ Principal silent → accepted
        └─ Principal REJECT → rejects.jsonl + regression hook
```

**Never required:** approve clicks for gold queries, hero top-8, or bundles.

Reject ledger:

`s3://maliburoad-creatives-source-371397508650/fan/film/intel/rejects.jsonl`

Also mirrored to corporate ops for EPS ingest (optional):  
`s3://markland-corporate-ops-100002491542/ops/architecture/fractalizer/markland/film_malibu/rejects.jsonl`

---

## 5. Eval spike E1–E7 (agentic gold)

| Pack | Agentic author | Metric | Reject HITL |
|------|----------------|--------|-------------|
| **E1** | Scout fractalizer: 20 NL queries from segment playbooks | Recall@5 ≥ 0.8 | Reject bad queries |
| **E2** | Dialogue query generator from Transcribe | Recall@5 ≥ 0.7 | Reject |
| **E3** | Dual caption fractalizers on 20 scenes | Director blind score ≥ 4/5 | Reject outliers |
| **E4** | Hero fractalizer ranks 32→8 | ≥ 5/8 overlap after reject pass | Reject false positives |
| **E5** | Character miner: 3 principals × 5 anchors | Precision ≥ 0.8 | Reject frames |
| **E6** | Craftsmith: 6 segments × 3 hooks | ≥ 80% survive reject pass | Reject bundles |
| **E7** | Verifier: 10 honest + 10 adversarial | False confirm < 5% | Reject false confirms |

**Deliverable:** manifest `status: eval` → `active` with `eval_run_id`.

Hold-out: 50 scenes not in E1–E3 training set before full 886 index.

---

## 6. Data model

### 6.1 `LATEST-FILM-INTEL.json`

```json
{
  "status": "active",
  "run_id": "20260624T120000Z",
  "mezzanine_profile": "v1-hls-standard",
  "entity_count": 886,
  "manifest": "infra/green/FILM-INTEL-FRACTALIZER-MANIFEST.json",
  "graph_prefix": "fan/film/intel/20260624T120000Z/entities/",
  "indexed_at": "2026-06-24T12:00:00Z"
}
```

### 6.2 Per-scene entity (S3 + Dynamo mirror)

| Field | Source |
|-------|--------|
| `scene_id`, `start_tc`, `end_tc` | catalog |
| `dense_caption` | winning `caption.dense` fractalizer |
| `transcript_excerpt` | Transcribe |
| `visual_embedding_ref` | pointer to vector store doc |
| `text_embedding_ref` | pointer to KB chunk |
| `face_index_refs[]` | Rekognition |
| `hero_score_suggested` | `rank.hitl` |
| `draft_seo_title`, `draft_decode_blurb` | Hero Curator |

**Catalog patch:** draft fields only until Montgomery saves via existing PATCH. Never overwrite `ops_manual`.

---

## 7. API surfaces (Malibu)

| Method | Path | Fractalizer slots |
|--------|------|-------------------|
| `POST` | `/ops/film/search` | retrieve.* |
| `POST` | `/ops/film/hero-lane/suggest` | rank.hitl, craft.copy |
| `POST` | `/ops/film/characters/{id}/mine-anchors` | mine.anchors |
| `POST` | `/ops/film/reject` | reject ledger |
| `GET` | `/ops/film/intel/status` | manifest + pointer |
| `POST` | `/internal/swarm/craft` | craft.* |
| `POST` | `/internal/swarm/verify-clip` | verify.multimodal |

Clip playback: existing `GET /fan/assets/{id}/preview-clip`.

---

## 8. Swarm supervisor (FIP-B1)

When `film_intel_enabled=true`:

```
scout → craft (Craftsmith fractalizers) → bundle → measure
```

Bundle `source_ref` adds `fractalizer_run_id`, `clip_start_tc`, `clip_end_tc`, `embedding_cluster`.

Copy **always** `bedrock.converse` unless eval dethrones (unlikely).

---

## 9. AWS resources (green)

| Resource | Name |
|----------|------|
| SFN | `maliburoad-film-indexer` |
| DynamoDB | `maliburoad-film-scene-intel` |
| S3 | `fan/film/intel/` on creatives bucket |
| Secrets | `maliburoad/film-intel/*` (NIM, Bedrock, OS if used) |
| Vector | Per fractalizer — Bedrock KB collection, OpenSearch, or NVIDIA index (allowed in parallel) |

No god account writes. Index on mezzanine promote (HITL-gated).

---

## 10. Phased delivery

| Phase | ID | Deliverable |
|-------|-----|-------------|
| **FIF-0** | `PR-FIF-0` | Entity graph + indexer SFN + manifest v0 + reject ledger |
| **FIF-E** | `PR-FIF-E` | Eval spike E1–E7 → manifest active |
| **FIF-A1** | `PR-FIF-A1` | Scene Scout + ops search UI |
| **FIF-A2** | `PR-FIF-A2` | Hero Curator + Character Miner |
| **FIF-B1** | `PR-FIF-B1` | Craftsmith in swarm_supervisor |
| **FIF-B2** | `PR-FIF-B2` | Clip Verifier |
| **FIF-T1** | `PR-FIF-T1` | `nvidia.tao.cosmos-embed` finetune (optional) |

Harness parallel: **IFP-0..IFP-3** (platform schema, MCP READ).

---

## 11. Acceptance

| Test | Criterion |
|------|-----------|
| Manifest validates | Against harness JSON schema |
| E1–E7 | Slots meet thresholds after reject pass |
| Reject ledger | Append-only; regressions on reject |
| Hero | Agent top-8; ≤ 3 rejects to match director intent |
| Swarm bundle | Survives E6 + verify vote |
| Isolation | Green account only |
| Extensibility | Harness `construction_ops` stub validates |

---

## 12. References

| Doc | Path |
|-----|------|
| Platform | `markland-makato-harness/docs/superpowers/specs/2026-06-24-intelligence-fractalizer-platform-design.md` |
| Adapter registry | `markland-makato-harness/config/fractalizer-adapters.json` |
| Mezzanine | `docs/superpowers/specs/2026-06-20-green-mezzanine-factory-design.md` |
| Character refs | `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md` |
| Swarm | `docs/superpowers/specs/2026-06-14-maliburoad-swarm-platform-design.md` |
| PR-12 | `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` |

---

*End of Malibu vertical — Film Intelligence Fractalizer (FIF).*