# Character Reference Factory — Implementation Plan

> **For agentic workers:** Use `/execute-plan` or subagent-driven development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Batch-build HITL-gated character reference sheets for *Malibu Road*'s fixed cast; attach live refs to Fan Studio `POST /fan/jobs/plan` for Grok likeness consistency.

**Architecture:** Two-layer storage — JPEG bytes under `fan/characters/{id}/` in creative source bucket; metadata in `assets.characters[]` inside `fan/catalog.json`. Tiered HITL: per-angle anchor approve → per-tier synthetic batch approve → character `live`. v1 Grok consistency via prompt block + plan transparency (single `input_image_url` unchanged).

**Tech Stack:** FastAPI ops routes, `publish_catalog()`, presigned S3, offline Node mining scripts (FFmpeg + face heuristic), Grok img2img for synthetics, Ops catalog UI, pytest + studio deep.

**Spec:** `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md`

**Rollout:** Prove **3–5 principals** (Tier A + 1 Tier D closeup each) → expand **8–12** (+ Tier B) → **full cast** (+ Tier C/D) → **`on_demand`** for reimaginings.

**Resolved defaults (from brainstorm open questions):**

| Question | Decision |
|----------|----------|
| Prove Tier A count | **6 required** (`front`, `three_quarter_left`, `profile_left`, `three_quarter_back_left`, `back`, `three_quarter_back_right`); octagon 8 before cast expansion |
| Face detection v1 | **Offline scripts only** — no Lambda mining in hot path |
| Prove Tier D | **1 closeup per principal** (`closeup_front` + one `lens_class`, Montgomery tags wide/medium/long) |

---

## File map

| File | Responsibility |
|------|----------------|
| `data/character-taxonomy.json` | Tier A/B/C/D slot definitions, azimuth, lens rules |
| `services/api/app/ops/characters.py` | Ops CRUD, HITL gates, publish hooks |
| `services/api/app/fan/character_refs.py` | Resolve scene → live characters; view pick heuristic; presign |
| `services/api/app/gen/clients/common.py` | `build_prompt()` character consistency block |
| `services/api/app/fan/jobs.py` | `FanJobPlanOut.character_refs`; plan + enqueue attach |
| `services/api/app/main.py` | Wire `/ops/catalog/characters*` routes |
| `services/api/tests/test_ops_characters.py` | HITL gates, patch flows |
| `services/api/tests/test_character_refs.py` | Plan attachment, lens prompt text |
| `ops/catalog.html` | Character References tab markup |
| `ops/js/characters.js` | Grid UI, approve flows, lens_class tag |
| `ops/css/catalog.css` (or inline) | Tier ring grid styles |
| `hub/js/studio.js` | `#character-refs-preview` strip |
| `hub/css/studio.css` | Ref thumb strip |
| `hub/studio.html` | Preview panel markup |
| `scripts/character-ref-link-scenes.mjs` | CLI: character → scene IDs in catalog |
| `scripts/character-ref-mine.mjs` | Offline crop candidates → S3 + pipeline manifest |
| `scripts/character-ref-synth.mjs` | Grok img2img tier fill from anchors |
| `scripts/character-ref-publish.mjs` | Validate + merge pipeline manifest → catalog |
| `scripts/test-studio-deep.mjs` | +1 check: plan returns character_refs when live |
| `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md` | Design authority |
| `docs/sessions/LATEST-SESSION.json` | Spec + plan pointers |

---

## PR DAG

```
PR-CR-0-schema-ops-shell
        │
        ├──► PR-CR-1-plan-attach-studio  (depends CR-0)
        │           │
        │           ├──► PR-CR-2-mining-synth-tier-b
        │           │           │
        │           │           └──► PR-CR-3-tier-cd-full-cast
        │           │
        │           └──► PR-CR-4-on-demand (after CR-1; parallel with CR-2/3)
```

**Merge order:** CR-0 → CR-1 → CR-2 → CR-3; CR-4 independent after CR-1.

**Montgomery HITL gates (not automated):** After CR-1 deploy, director approves anchors for prove cast before marking `live`. After CR-2, batch-approve Tier B synthetics.

---

## PR-CR-0 — Schema, taxonomy, Ops shell, manual anchors

**Prove exit:** 3–5 characters exist in catalog as `draft`; Montgomery can upload/assign anchor JPEGs per Tier A slot via Ops; `publish_catalog()` persists `assets.characters[]`.

### Task 0.1: Taxonomy data file

**Files:** Create `data/character-taxonomy.json`

- [ ] **Step 1:** Define all slot IDs with `tier`, `azimuth_deg`, `elevation_deg`, `framing`, `allowed_lens_classes[]`
- [ ] **Step 2:** Add `prove_required_slots` array (6 Tier A ids)
- [ ] **Step 3:** Unit test loads taxonomy in pytest

```powershell
cd C:\dev\maliburoad\services\api
python -m pytest tests/test_character_refs.py -q -k taxonomy
```

### Task 0.2: Catalog schema + seed

**Files:** Modify `services/api/data/fan-catalog.json` (dev seed), `app/ops/characters.py`

- [ ] **Step 1:** Add `assets.characters: []` to catalog shape; document in spec (already done)
- [ ] **Step 2:** `bootstrap_characters_from_enrichment()` — extract unique names from scene `metadata.characters` across catalog; create `draft` entries with empty `views[]`
- [ ] **Step 3:** CLI or Ops endpoint `POST /ops/catalog/characters/bootstrap` (idempotent)

### Task 0.3: Ops API read + manual anchor upload

**Files:** `app/ops/characters.py`, `app/main.py`

- [ ] **Step 1:** `GET /ops/catalog/characters` — list with `status`, `anchors_approved_count`, `tier_a_required`
- [ ] **Step 2:** `GET /ops/catalog/characters/{id}` — full sheet merged with taxonomy (empty slots shown)
- [ ] **Step 3:** `PATCH /ops/catalog/characters/{id}` — actions:
  - `assign_anchor`: `{slot_id, lens_class?, source_key, scene_id?, timecode?}` → status `anchor_approved`
  - `tag_lens_class`: override on Tier D slot
  - `link_scenes`: `{source_scenes: []}`
- [ ] **Step 4:** `POST /ops/catalog/characters/{id}/presign-upload` — presigned PUT for `fan/characters/{id}/anchors/...`
- [ ] **Step 5:** Reject `assign_anchor` if `source` would be synthetic in Tier A
- [ ] **Step 6:** pytest: gates, assign_anchor, publish_catalog round-trip

```powershell
python -m pytest tests/test_ops_characters.py -q
```

### Task 0.4: Ops UI shell

**Files:** `ops/catalog.html`, `ops/js/characters.js`

- [ ] **Step 1:** New tab **Character References** with character list + tier A grid (6 cells)
- [ ] **Step 2:** Per cell: upload button → presign PUT → assign_anchor on success
- [ ] **Step 3:** Show `draft` / `anchors_complete` / `live` badge on character row
- [ ] **Step 4:** Deploy ops: `pwsh scripts/deploy-ops-green.ps1`

### Task 0.5: Commit + deploy API

- [ ] **Step 1:** `npm run test:api` (existing + new tests)
- [ ] **Step 2:** `pwsh scripts/deploy-api-green.ps1`

```powershell
git add data/character-taxonomy.json services/api ops/
git commit -m "feat(ops): PR-CR-0 character reference schema and Ops shell"
```

---

## PR-CR-1 — Plan attach, prompt block, Studio preview, publish gate

**Prove exit:** Montgomery marks ≥1 principal `live` (6 Tier A anchors + optional Tier D); Advanced Studio plan shows `character_refs` strip; `resolved_prompt` includes consistency block.

### Task 1.1: Character ref resolution module

**Files:** Create `app/fan/character_refs.py`

- [ ] **Step 1:** `resolve_character_refs_for_job(fields) -> list[dict]` — map scene `metadata.characters` → live catalog entries
- [ ] **Step 2:** `select_views_for_job(character, fields)` — heuristic per spec § Fan Studio (scene vs long_remix vs static)
- [ ] **Step 3:** Presign each `source_key` via `presign_creative_source()`
- [ ] **Step 4:** pytest: live vs draft, lens_class selection, empty when no match

### Task 1.2: Plan + prompt integration

**Files:** `app/fan/jobs.py`, `app/gen/clients/common.py`

- [ ] **Step 1:** Extend `FanJobPlanOut` with `character_refs: list | None`
- [ ] **Step 2:** `plan_fan_job()` calls resolver; attach to response
- [ ] **Step 3:** `build_character_consistency_block(refs) -> str` with angle + lens language
- [ ] **Step 4:** `build_prompt()` appends block when refs present (skip guided/remix_prompt paths)
- [ ] **Step 5:** `enqueue_fan_job()` copies resolved refs into job item for adapter (`character_refs` metadata only)
- [ ] **Step 6:** pytest: plan response shape, prompt contains "85mm" when lens_class long

### Task 1.3: Publish character gate

**Files:** `app/ops/characters.py`

- [ ] **Step 1:** `PATCH` action `publish_character` — requires all `prove_required_slots` `anchor_approved`; sets `status: live`
- [ ] **Step 2:** Reject publish if any Tier A slot empty
- [ ] **Step 3:** `publish_catalog()` on success

### Task 1.4: Studio UI

**Files:** `hub/studio.html`, `hub/js/studio.js`, `hub/css/studio.css`

- [ ] **Step 1:** `#character-refs-preview` below `#advanced-prompt-preview`
- [ ] **Step 2:** `renderCharacterRefsPreview(data)` on plan refresh
- [ ] **Step 3:** Warn banner when scene characters lack live refs
- [ ] **Step 4:** `npm run test:studio-deep` — add check for refs in plan JSON
- [ ] **Step 5:** `npm run build:hub` + `pwsh scripts/deploy-hub-green.ps1`

### Task 1.5: Montgomery prove cast

**HITL (manual):**

- [ ] Pick 3–5 principals from bootstrapped list
- [ ] Upload 6 Tier A anchors each (+ optional `closeup_front_{lens}`)
- [ ] Publish each character `live`
- [ ] Smoke: Advanced plan on scene featuring that character returns refs

```powershell
git commit -m "feat(studio): PR-CR-1 character_refs on plan + prompt consistency block"
```

---

## PR-CR-2 — Mining assist + Tier B synthetic batch

**Exit:** Linked scenes → ranked candidates in Ops; one-click pick; `character-ref-synth.mjs` fills Tier B; batch HITL approve.

### Task 2.1: Pipeline manifest + link scenes

**Files:** `scripts/character-ref-link-scenes.mjs`, extend `characters.py`

- [ ] **Step 1:** CLI writes `source_scenes` on character + saves `fan/characters/{id}/pipeline/manifest.json` stub
- [ ] **Step 2:** Ops UI: scene multi-select → `link_scenes` patch

### Task 2.2: Offline mining script

**Files:** `scripts/character-ref-mine.mjs`

- [ ] **Step 1:** For each linked scene, extract frames via fan-extract pattern (FFmpeg)
- [ ] **Step 2:** Face bbox heuristic (OpenCV optional or simple center-crop fallback for v1)
- [ ] **Step 3:** Bucket into taxonomy slots by aspect of face position + face/frame ratio for lens_class hint
- [ ] **Step 4:** Write top-3 candidates per slot to pipeline manifest; upload crops to S3 `.../pipeline/candidates/`
- [ ] **Step 5:** Ops UI: show candidates per slot → "Use this" calls `assign_anchor`

```powershell
node scripts/character-ref-mine.mjs --character alex-mercer --dry-run
node scripts/character-ref-mine.mjs --character alex-mercer
```

### Task 2.3: Tier B synthetic generation

**Files:** `scripts/character-ref-synth.mjs`, `POST .../generate-synthetics`

- [ ] **Step 1:** Endpoint validates `anchors_complete`; sets tier B views to `synthetic_pending`
- [ ] **Step 2:** Script reads approved Tier A anchors; Grok img2img per Tier B slot with "same character, rotate viewpoint to {slot_label}" prompt
- [ ] **Step 3:** Upload to `fan/characters/{id}/synthetic/{slot_id}.jpg`
- [ ] **Step 4:** `PATCH` action `approve_synthetic_tier: {tier: "B"}` — batch flips all B to `synthetic_approved`
- [ ] **Step 5:** pytest: cannot generate B before anchors complete; cannot approve B before pending complete

### Task 2.4: Expand cast to 8–12

**HITL:** Repeat anchor + Tier B workflow for supporting cast.

```powershell
git commit -m "feat(char-ref): PR-CR-2 mining assist and Tier B synthetic batch"
```

---

## PR-CR-3 — Tier C/D elevation + lens closeups + full cast

### Task 3.1: Tier C synthetic batch

- [ ] Same pattern as Task 2.3 for `tier: "C"` slots (`high_front`, etc.)

### Task 3.2: Tier D lens-aware anchors

**Files:** Ops UI, mining script

- [ ] **Step 1:** Tier D rows show wide / medium / long sub-cells
- [ ] **Step 2:** Mining suggests `lens_class` from face/frame ratio; Montgomery override dropdown
- [ ] **Step 3:** `assign_anchor` requires `lens_class` for Tier D closeups
- [ ] **Step 4:** Synthetic Tier D inherits lens_class from derived anchor (reject mismatch)

### Task 3.3: Full cast batch

- [ ] **Step 1:** `bootstrap_characters` run for all unique `metadata.characters` in catalog
- [ ] **Step 2:** `character-ref-publish.mjs` — batch validate all `live` characters before catalog promote
- [ ] **Step 3:** Document Montgomery runbook in spec appendix

### Task 3.4: Tests + deploy

```powershell
python -m pytest tests/test_ops_characters.py tests/test_character_refs.py -q
npm run test:studio-deep
pwsh scripts/deploy-aws-green.ps1
git commit -m "feat(char-ref): PR-CR-3 Tier C/D lens closeups and full cast tooling"
```

---

## PR-CR-4 — On-demand mode (reimaginings)

### Task 4.1: Schema extensions

- [ ] `pipeline_mode: "on_demand"`, `parent_character_id`, `seed_job_id`
- [ ] Status stays `draft` until same HITL gates satisfied

### Task 4.2: Trigger from fan job

**Files:** `app/fan/jobs.py`, `app/ops/characters.py`

- [ ] **Step 1:** Optional plan flag `propose_character_variant: {name, parent_id?}`
- [ ] **Step 2:** Creates draft character; seeds Tier A `front` from job preview frame
- [ ] **Step 3:** Ops notification path (catalog summary count): "1 draft variant pending"
- [ ] **Step 4:** pytest: on_demand draft not attached to fan jobs until `live`

### Task 4.3: Studio optional UX (minimal)

- [ ] Advanced panel footnote when user_text names novel character: "New identity will need director approval"

```powershell
git commit -m "feat(char-ref): PR-CR-4 on_demand character variants for reimaginings"
```

---

## Verification matrix (each PR)

| Suite | Command |
|-------|---------|
| API pytest | `cd services/api && python -m pytest tests/test_ops_characters.py tests/test_character_refs.py -q` |
| Full API | `npm run test:api` |
| Studio deep | `npm run test:studio-deep` |
| Hub build | `npm run build:hub` |
| Green deploy | `pwsh scripts/deploy-api-green.ps1` (+ hub/ops as touched) |

---

## Relationship to conversion phase

| Conversion PR | Interaction |
|---------------|-------------|
| PR #4 (wave 1) | Independent — merge first |
| PR-0 director cuts | Parallel — no blocker |
| Hero curation | **Feeds mining** — reviewed scenes = better anchor picks |
| PR-3 SEO landers | Independent |
| PR-6a remix history | Character refs attach at plan time; history chains unchanged |

**Recommended start:** After **PR #4 merge** + **prove cast list** from Montgomery (3–5 names). CR-0 and CR-1 can begin in parallel with hero curation.

---

## Montgomery runbook (post CR-1)

1. Ops → Character References → Bootstrap from catalog
2. Select principal → link 2–5 hero/reviewed scenes
3. Upload or mine-pick **6 Tier A** anchors
4. Optional: one Tier D `closeup_front` (+ tag lens class)
5. **Publish character** → `live`
6. Studio Advanced: pick scene with that character → verify ref strip + prompt block
7. After CR-2: Generate Tier B synthetics → batch approve