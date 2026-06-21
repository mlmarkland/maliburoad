# Character Reference Factory — Fan Studio Consistency

| Field | Value |
|-------|-------|
| **Date** | 2026-06-21 |
| **Status** | Approved (plan: `docs/superpowers/plans/2026-06-21-character-reference-factory-pr.md`) |
| **Repo** | `C:\dev\maliburoad` |
| **AWS Green** | `371397508650` · `us-east-1` · prefix `maliburoad-*` |
| **Consumer** | Fan Studio — Grok remix likeness consistency |
| **Authority** | `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` |

---

## Overview

Batch-build **canonical character reference sheets** for *Malibu Road*'s fixed cast (prove 3–5 principals → expand 8–12 → full cast), with pipeline infra extensible to **`on_demand`** mode for reimagined or new characters.

**Method:** Approved **anchor frames** from mezzanine/stills (per-angle HITL) + **synthetic gap fill** (batch HITL per tier). Fan Studio `POST /fan/jobs/plan` attaches live references and extends `build_prompt()` for Grok consistency.

**Ground-truth rule:** Tier A anchors must be real film frames. Synthetics never publish before all required Tier A anchors for that character are approved.

---

## Where approved references live

Approved character references use the **same two-layer pattern** as scenes, stills, and onesheets.

### Layer 1 — Image bytes (S3)

**Bucket:** `maliburoad-creatives-source-371397508650` (existing `creative_source_bucket`)

**Key prefix:**

```
fan/characters/{character_id}/
  anchors/{slot_id}.jpg
  anchors/{slot_id}_{lens_class}.jpg      # Tier D only (wide|medium|long)
  synthetic/{slot_id}.jpg
  synthetic/{slot_id}_{lens_class}.jpg
```

- `{character_id}` — slug, e.g. `alex-mercer` (stable, never renamed after publish)
- `{slot_id}` — taxonomy slot, e.g. `three_quarter_left`, `closeup_front`
- `{lens_class}` — `wide` | `medium` | `long` (Tier D closeups only)

Images are uploaded by mining pipeline, Ops manual pick, or synthetic job. **No fan-derived bucket** — references are owned catalog assets, not job outputs.

### Layer 2 — Catalog metadata (source of truth)

**Canonical JSON:** `fan/catalog.json` in the same creative source bucket (key unchanged).

New top-level collection:

```json
{
  "assets": {
    "characters": [
      {
        "id": "alex-mercer",
        "display_name": "Alex Mercer",
        "actor_name": "…",
        "status": "live",
        "pipeline_mode": "batch",
        "parent_character_id": null,
        "source_scenes": ["scene-042", "scene-118"],
        "views": [
          {
            "slot_id": "front",
            "tier": "A",
            "azimuth_deg": 0,
            "elevation_deg": 0,
            "framing": "full",
            "lens_class": null,
            "source": "frame",
            "source_key": "fan/characters/alex-mercer/anchors/front.jpg",
            "status": "anchor_approved",
            "scene_id": "scene-042",
            "timecode": "01:12:34",
            "approved_at": "2026-06-21T12:00:00Z"
          },
          {
            "slot_id": "closeup_front",
            "tier": "D",
            "framing": "closeup",
            "lens_class": "long",
            "source": "frame",
            "source_key": "fan/characters/alex-mercer/anchors/closeup_front_long.jpg",
            "status": "anchor_approved",
            "focal_length_mm_equiv": 85
          },
          {
            "slot_id": "slight_left",
            "tier": "B",
            "source": "synthetic",
            "source_key": "fan/characters/alex-mercer/synthetic/slight_left.jpg",
            "status": "synthetic_approved",
            "derived_from_slot_id": "front"
          }
        ]
      }
    ]
  }
}
```

**Publish path:** `publish_catalog()` (existing `app/ops/catalog.py`) writes `fan/catalog.json` to S3 and mirrors to:

| Mirror | Path | Purpose |
|--------|------|---------|
| Hub build input | `hub/data/fan-catalog.json` | Static hub rebuild |
| API local cache | `services/api/data/fan-catalog.json` | Dev / Lambda warm cache |
| Overlay | `/tmp/fan-catalog.json` | Mutable Ops edit session |

**Fan/API read:** `load_fan_catalog()` — same as scenes. No separate manifest is authoritative.

### Layer 3 — Pipeline working state (non-authoritative)

```
fan/characters/{character_id}/pipeline/manifest.json
```

Draft candidates, mining scores, synthetic job IDs. **Stripped or ignored after publish.** Ops may read for "pick next candidate" UI; fans never see it.

### Runtime URLs

At plan/enqueue time, API presigns `source_key` via `presign_creative_source()` (same as scene thumbs). `character_refs[].views[].url` in plan response is **ephemeral presigned GET**, not stored in catalog.

### What is *not* a storage location

| Avoid | Why |
|-------|-----|
| `maliburoad-fan-derived-*` | Job outputs only; references are source assets |
| Separate `config/character-refs.json` as truth | Drifts from catalog; rejected in brainstorm |
| Ops static bucket | Ops reads/writes via API → `publish_catalog()` |

---

## Angle taxonomy

### Tier A — Core ring (anchor required, per-angle HITL)

| slot_id | Label |
|---------|-------|
| `front` | Front |
| `three_quarter_left` | ¾ front left |
| `profile_left` | Profile left |
| `three_quarter_back_left` | ¾ back left |
| `back` | Back |
| `three_quarter_back_right` | ¾ back right |
| `three_quarter_right` | ¾ front right |
| `profile_right` | Profile right |

Prove phase may require **6** symmetric minimum; full octagon = **8**.

### Tier B — Interstitial 6 (synthetic batch)

`slight_left`, `slight_right`, `profile_left_mid`, `profile_right_mid`, `rear_slight_left`, `rear_slight_right`

### Tier C — Elevation 4 (synthetic batch)

`high_front`, `high_three_quarter_left`, `low_front`, `low_three_quarter_right`

### Tier D — Lens-aware closeups

| slot_id | lens_class options |
|---------|-------------------|
| `closeup_front` | wide · medium · long (each a distinct slot) |
| `closeup_three_quarter_left` | medium · long |
| `over_shoulder_left` | single (medium_wide implied) |
| `silhouette_profile` | N/A (lighting reference) |

**Lens classes:**

| Class | Equiv. focal length | Character |
|-------|---------------------|-----------|
| `wide` | 24–35mm | Environmental, perspective |
| `medium` | 40–60mm | Neutral portrait |
| `long` | 75mm+ | Compressed, intimate |

Synthetics inherit `lens_class` from source anchor; no wide→long synthetic without explicit override flag.

---

## HITL state machine

**Per view:** `empty` → `candidate` → `anchor_approved` | `synthetic_pending` → `synthetic_approved`

**Character gates:**

| Gate | Condition |
|------|-----------|
| `anchors_complete` | All required Tier A slots `anchor_approved` |
| `synthetics_ready_{tier}` | Batch job complete for tier B/C/D |
| `live` | Tier A complete + approved synthetics for enabled tiers; fan-usable |

**Tiered HITL (locked):**

1. Each **anchor** approved individually
2. **Synthetic tiers** approved as batch only after Tier A complete
3. **Publish character** sets `status: live` (Montgomery action)

---

## Pipeline modes

| Mode | Trigger | Malibu Road |
|------|---------|-------------|
| `batch` | Catalog character list | Fixed cast A → B → D |
| `on_demand` | Remix introduces new identity | Reimaginings; `parent_character_id` optional |

---

## Fan Studio integration

### Plan attachment

`POST /fan/jobs/plan` resolves scene `metadata.characters[]` → `assets.characters[]` where `status: live`. Returns `character_refs` in `FanJobPlanOut` with presigned view URLs.

**View selection heuristic:**

| Job type | Views attached |
|----------|----------------|
| Scene remix | Nearest Tier A angle + matching Tier D `lens_class` if close framing |
| animated / long_remix | 3–4 Tier A + Tier C if approved |
| static still | front + ¾ |

### Prompt extension

`build_prompt()` appends character consistency block with angle and lens language when `character_refs` present.

### Studio UI

Extend Advanced prompt preview: reference thumb strip with slot + lens labels. Warn when characters lack `live` refs.

### Grok adapter v1

Primary edit still uses single mezzanine `input_image_url`. v1 consistency = **prompt + plan transparency**. Multi-image conditioning deferred to v1.1 spike.

---

## Ops UI

**Tab:** Character References

- Character picker (batch list)
- Grid by tier (A ring, B interstitial, C elevation, D closeup rows per lens_class)
- Mining assist: link source scenes → ranked candidates
- Actions: approve anchor, reject/re-pick, generate synthetics, approve synthetic batch, tag lens_class, publish character

---

## Batch scripts

| Script | Role |
|--------|------|
| `character-ref-link-scenes.mjs` | Map character → source scene IDs |
| `character-ref-mine.mjs` | Face/angle/lens heuristic → candidate crops to S3 |
| `character-ref-synth.mjs` | Grok img2img gap fill from approved anchors |
| `character-ref-publish.mjs` | Validate manifest → merge into catalog → `publish_catalog()` |

---

## API (new Ops routes)

| Route | Purpose |
|-------|---------|
| `GET /ops/catalog/characters` | List + status summary |
| `GET /ops/catalog/characters/{id}` | Full sheet |
| `PATCH /ops/catalog/characters/{id}` | Anchor approve, lens tag, synthetic batch approve |
| `POST /ops/catalog/characters/{id}/generate-synthetics` | Queue tier fill job |

---

## Implementation plan

**Authority:** `docs/superpowers/plans/2026-06-21-character-reference-factory-pr.md`

### PR DAG

```
PR-CR-0 → PR-CR-1 → PR-CR-2 → PR-CR-3
              └── PR-CR-4 (after CR-1; on_demand)
```

| PR | Scope | Prove exit |
|----|-------|------------|
| **PR-CR-0** | Taxonomy JSON, `assets.characters[]`, Ops tab shell, presign upload, manual Tier A anchors | 3–5 `draft` characters with assignable slots |
| **PR-CR-1** | `character_refs` on plan, `build_prompt()` block, Studio preview strip, `publish_character` gate | ≥1 principal `live`; plan shows refs |
| **PR-CR-2** | `character-ref-mine.mjs`, Tier B synthetic batch + batch HITL | 8–12 cast with Tier B optional |
| **PR-CR-3** | Tier C elevation, Tier D lens closeups, full cast bootstrap | Full named cast batch complete |
| **PR-CR-4** | `on_demand` mode for reimagined/new identities | Draft variant from job; same HITL tiers |

### Resolved decisions

| Question | Decision |
|----------|----------|
| Prove Tier A count | **6 required** before `live`; octagon **8** before cast expansion (PR-CR-2) |
| Face detection v1 | **Offline scripts only** (`character-ref-mine.mjs`) |
| Prove Tier D | **1 closeup per principal** encouraged; `lens_class` required on Tier D anchors |

### Conversion phase relationship

Start after **PR #4 merge**. Runs **parallel** with PR-0 and hero curation; reviewed hero scenes improve mining quality. Does not block PR-3 SEO landers.

---

## Testing

| Suite | Checks |
|-------|--------|
| pytest | Schema, HITL gates, lens_class in prompt, plan attachment |
| Studio deep | Plan preview shows live character refs |
| Ops smoke | Anchor → synthetic batch → publish → fan plan picks up refs |

---

## Non-goals

- Real-time 360° viewer
- Auto-publish synthetics without batch HITL
- Public character gallery pages (v1)
- Separate catalog truth file for character refs

---

## Montgomery runbook

See implementation plan § Montgomery runbook (post CR-1): bootstrap → link scenes → Tier A anchors → optional Tier D closeup with lens tag → publish → Studio smoke → Tier B batch after CR-2.