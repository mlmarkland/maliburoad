# Film Intelligence Fractalizer (FIF) — Malibu Vertical

| Field | Value |
|-------|-------|
| **Date** | 2026-06-24 |
| **Status** | Draft — awaiting principal sign-off |
| **Repo** | `C:\dev\maliburoad` — **spoke only** (downstream) |
| **Apex platform** | `markland-makato-harness` — canonical FIF infra |
| **Harness pointer** | `markland-makato-harness/infra/fractalizer/LATEST-FRACTALIZER.json` |
| **Canonical manifest** | `markland-makato-harness/config/fractalizer-manifests/markland/film_malibu.json` |
| **Tenant / vertical** | `markland` / `film_malibu` |
| **Deployment tier** | `spoke_downstream` — implements **after** `makato_corp` + `s2r` stubs |
| **AWS Green** | `371397508650` · `us-east-1` |
| **Wedge** | **A** OPS hero + character mining · **B** Swarm clip+hook craft |
| **Supersedes** | `2026-06-24-nvidia-film-intelligence-plane-design.md` |

---

## 1. Executive summary

**Film Intelligence Fractalizer (FIF)** at Malibu is the **downstream spoke** for `film_malibu` — last in harness `deployment_order`, after `makato_corp/corporate_ops` and `s2r/construction_ops` stubs validate the apex platform.

| Principle | Rule |
|-----------|------|
| **Apex infra** | Harness owns manifests, API, indexer SFN, entity graph canonical S3, eval |
| **Malibu role** | Corpus data (green bucket) + ops/swarm UI adapters calling harness API |
| **Canonical truth** | Entity graph in corporate ops S3 under `fractalizer/markland/film_malibu/` |
| **HITL** | Agents author; principal **rejects** only; silence = accept |
| **Eval** | Per-slot winners (E1–E7); updates **harness** manifest only |
| **Local mirror** | `infra/green/FILM-INTEL-FRACTALIZER-MANIFEST.json` is read-only `_mirror_of` |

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
APEX (harness 725652782233)
  makato-harness-fractalizer-indexer SFN
  GET/POST /v1/fractalizer/{tenant}/{vertical}/...
        │
        │ cross-account read
        ▼
Malibu corpus (green 371397508650)
  fan/catalog.json + mezzanine (LATEST-MEZZANINE.json)
        │
        ▼
Canonical entity graph (corporate ops S3)
  ops/architecture/fractalizer/markland/film_malibu/entities/{scene_id}/
        │
   ┌────┴────┐
   ▼         ▼
 OPS (A)   Swarm (B)   ← maliburoad spoke: UI + supervisor call harness API
 reject    reject
```

### 3.1 Fractalizer manifest (Malibu v0 — pre-eval)

**Canonical path (harness only):** `config/fractalizer-manifests/markland/film_malibu.json`  
**Malibu mirror:** `infra/green/FILM-INTEL-FRACTALIZER-MANIFEST.json` (`_mirror_of` harness)  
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
| **Film Indexer** | caption, retrieve, index.faces, transcribe | Harness indexer SFN (triggered on mezzanine promote via spoke event) |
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

**Canonical (harness):**  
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

### 6.1 Intel pointer (harness canonical)

`markland-makato-harness/infra/fractalizer/intel/markland/film_malibu.json`

Malibu may mirror run status in `infra/green/LATEST-FILM-INTEL.json` (`_mirror_of` harness).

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

## 7. API surfaces

### 7.1 Apex (harness — canonical)

| Method | Path | Fractalizer slots |
|--------|------|-------------------|
| `POST` | `/v1/fractalizer/{tenant}/{vertical}/retrieve` | retrieve.* |
| `POST` | `/v1/fractalizer/{tenant}/{vertical}/rank` | rank.hitl |
| `POST` | `/v1/fractalizer/{tenant}/{vertical}/mine` | mine.anchors |
| `POST` | `/v1/fractalizer/{tenant}/{vertical}/craft` | craft.* |
| `POST` | `/v1/fractalizer/{tenant}/{vertical}/verify` | verify.multimodal |
| `POST` | `/v1/fractalizer/{tenant}/{vertical}/reject` | reject ledger |
| `GET` | `/v1/fractalizer/{tenant}/{vertical}/status` | manifest + pointer |

### 7.2 Spoke (maliburoad — thin proxy)

Ops and swarm call harness apex API (SigV4 / spoke token). Optional local routes `/ops/film/*` are **proxies only** — no fractalizer logic in maliburoad.

Clip playback: existing `GET /fan/assets/{id}/preview-clip` (maliburoad).

---

## 8. Swarm supervisor (FIP-B1)

When `film_intel_enabled=true`:

```
scout → craft (Craftsmith fractalizers) → bundle → measure
```

Bundle `source_ref` adds `fractalizer_run_id`, `clip_start_tc`, `clip_end_tc`, `embedding_cluster`.

Copy **always** `bedrock.converse` unless eval dethrones (unlikely).

---

## 9. AWS resources

### 9.1 Apex (harness `725652782233`)

| Resource | Name |
|----------|------|
| SFN | `makato-harness-fractalizer-indexer` |
| API | Operator API GW `/v1/fractalizer/*` |
| S3 canonical | `markland-corporate-ops-100002491542/ops/architecture/fractalizer/` |
| IAM | Cross-account read role → malibu creatives bucket |

### 9.2 Spoke (malibu green `371397508650`)

| Resource | Role |
|----------|------|
| S3 creatives | Corpus source only (`fan/catalog.json`, mezzanine) |
| Lambda proxy | Optional ops/swarm → harness API |
| Secrets | None for fractalizer backends (apex holds) |

No fractalizer indexer SFN in maliburoad. Index on mezzanine promote emits event to harness apex.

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