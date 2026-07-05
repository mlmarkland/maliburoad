# PR-OPS-UX-1 & PR-OPS-UX-2: Character Chip Input & Scene Suggestions

**Author:** Systems Architecture (Draft)  
**Date:** 2026-06-23  
**Status:** Approved (review r1 + principal decisions r2, 2026-06-23)  
**Audience:** Senior engineers on Malibu Road ops plane (`ops.montgomerymarkland.com`)

---

## Overview

Montgomery's HITL hero curation (OPS-1) is blocked by form-heavy character entry: comma-separated text fields in hero, enrichment, and asset editors, plus a hardcoded `<select>` in the viewport dock. Meanwhile, the fan facet layer still surfaces fake stub names (`Alex`, `Morgan`, `The Director`) from `scene_effective_characters()` in `services/api/app/fan/facets.py` whenever `metadata.characters` is empty.

This design delivers two incremental PRs:

- **PR-OPS-UX-1** — Reusable chip + typeahead input, `GET /ops/catalog/characters/suggest`, a **backend fix** so asset PATCH promotes `ops_manual` on character-only saves, wired into hero, enrichment, asset scene editors, and viewport character picker.
- **PR-OPS-UX-2** — Read-only scene character inference (`POST /ops/catalog/scenes/{id}/suggest-characters`) with ghost chips, Accept all / Dismiss, and strict respect for `enrichment_source: ops_manual`.

No catalog mutations occur without explicit operator Save/Mark reviewed. No LLM/Bedrock. No hub deploy.

### Cold-start reality (PR-2)

Catalog data today: **886 scenes**, **216 with non-empty `metadata.characters` (all stub-only)**, **1 scene** with `enrichment_source: ops_manual`, and **0 scenes** with cast-bible names in `metadata.characters`. PR-2's `neighbor` and `cooccur` sources will produce little signal in Montgomery's **first** review session. Session 1 value is dominated by **`bible_mention`** (scanning title/decode/marketing for cast names). Neighbor propagation becomes useful after **~20+ scenes** have confirmed non-stub characters via Accept + Save. This is expected, not a launch blocker — set Montgomery expectations accordingly.

---

## Background & Motivation

### Current state

| Surface | Location | Problem |
|---------|----------|---------|
| Hero editor | `#hero-characters` in `ops/catalog.html`, `fillHeroForm` / `collectHeroPatch` in `ops/js/catalog.js` | CSV text; stub names persist |
| Enrichment editor | `#enrich-characters` | Same; 886-scene queue is batch-unfriendly |
| Asset editor | `#field-characters` | Same pattern for scene assets tab |
| Viewport anchor picker | `#viewport-character` `<select>` in `ops/js/viewport.js` `renderCharacterControls()` | Hardcoded options from `viewport_playback().characters`; no search |
| Fan facets | `CHARACTER_STUBS` + hash in `facets.py:scene_effective_characters` | Fan browse shows fake cast until ops_manual enrichment |

### Existing primitives (reuse, don't reinvent)

- **Cast bible:** `services/api/data/cast-bible.json` — 11 director-verified names; loaded via `load_cast_bible()` / seeded via `import_cast_bible()` in `services/api/app/ops/characters.py`.
- **Catalog character taxonomy:** `assets.characters[]` with `display_name`, `actor_name`, `id` (slug).
- **Scene ↔ character lookup:** `scenes_for_character_name(catalog, display_name)` in `character_ref_heuristics.py`.
- **Temporal grouping:** `scene.browse.act_segment` (e.g. `A2.2`) assigned by `enrich_catalog_browse()` in `fan/browse.py`; scenes within a cell share narrative locality.
- **Enrichment guard (asymmetric today — fix in PR-1):**
  - `patch_hero_scene` (`hero.py:219-223`) sets `enrichment_source: ops_manual` when `characters` (among other fields) are saved. Hero PATCH via `/ops/catalog/hero/{id}`.
  - `patch_ops_asset` (`catalog.py:253-254`) sets `ops_manual` only when `mood_tags`, `locations`, or `decode_blurb` are present — **`characters` and `cast` are excluded today**. Enrichment editor (`catalog.js:737`) and asset editor (`catalog.js:287`) both PATCH `/ops/catalog/assets/{id}`, so a characters-only save on the enrichment queue **does not** promote `enrichment_source` until PR-OPS-UX-1 fixes this.
- **Ops JS pattern:** Vanilla IIFE modules (`catalog.js`, `viewport.js`, `characters.js`), shared `api()` fetch helper, `channel-chip` CSS in `ops/css/ops.css`.

### Scale & pain

- **886 scenes** in enrichment queue; **32 hero scenes** in HITL lane (target 30–50).
- **216 scenes** with non-empty `metadata.characters` — **all 216 are stub-only** (`Alex`/`Morgan`/`The Director` from `hero_stub` / `enrichment_stub`). **Zero scenes** currently have cast-bible names in `metadata.characters`.
- **1 scene** with `enrichment_source: ops_manual` (mood/location enrichment, stub characters).
- **11 cast bible names** are the canonical vocabulary Montgomery should confirm against.
- Montgomery reports **character tagging as the long pole** for hero review throughput.

### Risks

| Risk | Severity | Mitigation |
|------|----------|------------|
| PR-2 neighbor/cooccur cold-start empty | Medium | Documented above; `bible_mention` carries session 1; neighbor rules accept bible names in stub neighbors at low confidence |
| `patch_ops_asset` ops_manual gap | **High** | Explicit PR-1 backend fix + pytest (see PR Plan) |
| Rapid scene switching stale ghosts | Low | `selectionGeneration` counter + ignore stale responses (PR-2) |
| PR-1 regression on viewport capture | Medium | Implementation order: viewport last; per-surface smoke checklist |

---

## Goals & Non-Goals

### Goals

1. Replace CSV character fields with chip + typeahead in hero and enrichment editors (primary HITL surfaces).
2. Provide fast name suggestions from cast bible + catalog characters + scene usage (stubs excluded).
3. Offer ranked, sourced character *suggestions* per scene (`bible_mention` primary at launch; neighbor emerges over time).
4. Preserve HITL: suggestions never silently overwrite `ops_manual` enrichment or auto-save.
5. Fix `patch_ops_asset` so characters-only saves promote `ops_manual` (parity with `patch_hero_scene`).
6. Ship pytest coverage for new API endpoints and enrichment PATCH regression; match existing ops test patterns.
7. Full-bundle ops deploy when static assets change (`npm run build:ops` → `ops/dist`).

### Non-Goals

- LLM / Bedrock notes-field parser (deferred **PR-OPS-UX-3**).
- Mood/location chip migration (same component architecture, separate PR).
- Replacing `CHARACTER_STUBS` in `facets.py` (fan-plane change; out of scope).
- Character ref mining / anchor pipeline changes (`character_ref_*.py`).
- Hub deploy or fan-facing UI changes.
- Batch POST to suggest characters for many scenes in one request (future optimization).
- `character-source-scenes` chip input on Characters tab (defer).
- `cooccur` inference in MVP (deferred to **PR-OPS-UX-3** — requires ops_manual density that does not exist yet).

---

## Proposed Design

### Architecture overview

```mermaid
flowchart TB
  subgraph ops_ui ["Ops UI (ops/catalog.html)"]
    ChipInput["chip-input.js<br/>MalibuOpsChipInput"]
    Hero["#hero-characters"]
    Enrich["#enrich-characters"]
    Asset["#field-characters"]
    Viewport["#viewport-character"]
    GhostRow["suggestion ghost chips"]
    CatalogJS["catalog.js"]
    ViewportJS["viewport.js"]
  end

  subgraph api ["API (services/api/app)"]
    SuggestNames["GET /ops/catalog/characters/suggest"]
    SuggestScene["POST /ops/catalog/scenes/{id}/suggest-characters"]
    CharSuggest["character_suggest.py"]
    CharUtils["character_utils.py"]
    CatalogFix["catalog.py ops_manual fix"]
    Characters["characters.py"]
    Catalog["catalog.py"]
    Heuristics["character_ref_heuristics.py"]
    Bible["cast-bible.json"]
  end

  ChipInput --> Hero & Enrich & Asset & Viewport
  CatalogJS --> ChipInput
  CatalogJS --> GhostRow
  ViewportJS --> ChipInput
  ChipInput -->|typeahead q| SuggestNames
  CatalogJS -->|on scene select| SuggestScene
  SuggestNames --> CharSuggest
  SuggestScene --> CharSuggest
  CharSuggest --> Bible
  CharSuggest --> CharUtils
  CharSuggest --> Characters
  CharSuggest --> Catalog
  CharSuggest --> Heuristics
  CatalogFix --> Catalog
```

### PR-OPS-UX-1: Chip input + typeahead + ops_manual fix

#### Backend fix: `patch_ops_asset` ops_manual trigger

**File:** `services/api/app/ops/catalog.py` (~L253)

Extend the `ops_manual` promotion condition to match `patch_hero_scene`:

```python
# Before (bug):
if any(meta_patch.get(k) for k in ("mood_tags", "locations", "decode_blurb")):

# After (PR-OPS-UX-1):
if any(meta_patch.get(k) for k in ("mood_tags", "locations", "decode_blurb", "characters", "cast")):
```

**Test:** `services/api/tests/test_ops_catalog.py` (new or extend existing):

```python
@patch("app.ops.catalog.publish_catalog")
def test_patch_asset_characters_only_sets_ops_manual(mock_publish):
    mock_publish.side_effect = lambda catalog: catalog
    response = client.patch(
        "/ops/catalog/assets/scene-002",
        json={"metadata": {"characters": ["Deborah Eisner"]}},
    )
    assert response.status_code == 200
    assert response.json()["asset"]["metadata"]["enrichment_source"] == "ops_manual"
```

Hero PATCH regression remains in `test_ops_hero.py` (existing partial coverage).

#### Shared slug utility: `character_utils.py`

Extract public `slugify_character_name(name: str) -> str` from `characters.py:_slugify`:

- Lowercase
- Replace non-alphanumeric runs with `-`
- Strip leading/trailing `-`
- Truncate to 48 chars
- Fallback `"character"` if empty

Used by `characters.py` (`import_cast_bible`), `character_suggest.py` (`character_id` attachment), and tests. **Do not** import private `_slugify`.

#### Frontend component: `ops/js/chip-input.js`

New IIFE module `window.MalibuOpsChipInput` following `characters.js` patterns.

**Public API:**

```javascript
// Multi-value (metadata.characters)
MalibuOpsChipInput.mount({
  root: document.getElementById("hero-characters-root"),
  inputId: "hero-characters-input",
  mode: "multi",
  valueKey: "name",
  placeholder: "Add character…",
  suggestPath: "/ops/catalog/characters/suggest",
  initialValues: ["Raymond Forrester"],
  onChange: (names) => { /* catalog.js state */ },
});

// Single-value (viewport character_id)
MalibuOpsChipInput.mount({
  root: document.getElementById("viewport-character-root"),
  mode: "single",
  valueKey: "id",
  displayKey: "name",
  suggestPath: "/ops/catalog/characters/suggest",
  onChange: (id) => { /* viewport capture */ },
});
```

**UX behavior:**

| Interaction | Behavior |
|-------------|----------|
| Type in text field | Debounced 150ms fetch `suggest?q=…&limit=8`; dropdown below input |
| Arrow keys / Enter | Select highlighted suggestion or commit free-text name (multi mode) |
| Backspace on empty input | Remove last chip |
| Click × on chip | Remove chip |
| Paste `Name1, Name2` | Split on comma, trim, dedupe case-insensitively |
| Blur with pending text | Commit as free-text chip (multi mode) |

**`catalog.js` integration:**

- Module-level `characterChipInstances = { hero, enrich, asset }`.
- `fillHeroForm` / `fillEnrichForm` / `selectAsset` → `instance.setValues(meta.characters)`.
- `collectHeroPatch` / `saveEnrich` / `collectPatch` → `characters: instance.getValues()`.

**`viewport.js` integration:** Single-select chip; `captureAnchor()` reads `chipInstance.getValues()`; mount after `loadPlayback()`.

#### Backend: `GET /ops/catalog/characters/suggest`

**Route:** `GET /ops/catalog/characters/suggest?q={query}&limit={8}`

**Handler:** `services/api/app/ops/character_suggest.py` → `suggest_character_names()`

**Candidate sources (MVP — `recent` dropped):**

| Source | `source` field | Notes |
|--------|----------------|-------|
| Cast bible `cast[].display_name` | `cast_bible` | Highest rank boost; includes `actor_name` |
| `assets.characters[].display_name` | `catalog_character` | Includes `character_id` via `slugify_character_name()` |
| Distinct `metadata.characters` across scenes | `scene_usage` | Frequency-weighted; excludes `CHARACTER_STUBS` |

**Ranking algorithm:**

1. Normalize query: strip, lower-case.
2. For each candidate, score **display `name`** and **`actor_name`** independently; take max:
   - **Display name:** `starts_with` +100, `word_boundary` +60, `substring` +30
   - **Actor name:** `starts_with` +40, `word_boundary` +25, `substring` +15 (always below display-name matches at same tier)
3. Source boost: `cast_bible` +20, `catalog_character` +15, `scene_usage` +min(freq, 10)
4. Sort descending score, then alpha; cap at `limit` (default 8, max 20).

**Response schema:**

```json
{
  "q": "noll",
  "suggestions": [
    {
      "name": "Deborah Eisner",
      "character_id": "deborah-eisner",
      "actor_name": "Rachel Noll James",
      "source": "cast_bible",
      "match_field": "actor_name",
      "score": 60
    }
  ]
}
```

**Performance:** In-memory; target **<50ms p95**. Cache keyed by catalog `updatedAt`.

#### PR-OPS-UX-1 implementation order (within single PR)

1. **Backend:** `character_utils.py`, `character_suggest.py` (typeahead only), `catalog.py` ops_manual fix, routes, pytest
2. **Component:** `chip-input.js` + CSS in isolation
3. **Hero editor** — primary HITL surface
4. **Enrichment editor**
5. **Asset editor**
6. **Viewport picker last**

---

### PR-OPS-UX-2: Scene character suggestions

#### Backend: `POST /ops/catalog/scenes/{id}/suggest-characters`

Read-only — **does not** call `publish_catalog()`.

**MVP sources:** `bible_mention` + cold-start-tolerant `neighbor`. **`cooccur` deferred to PR-OPS-UX-3**.

**Neighbor radius (default `NEIGHBOR_RADIUS = 2`):** Within the scene's `browse.act_segment` cell, ordered by `start_tc`, consider the **2 scenes before** and **2 scenes after** the target scene. Wider radius risks unrelated characters in the same matrix cell; narrower misses carry-over. **Tune after Montgomery's first review session** (~20+ confirmed non-stub scenes) if neighbor ghosts are too sparse (try ±3) or noisy (keep ±2 or try ±1). Constant in `character_suggest.py`; no schema change to adjust.

**`bible_mention` confidence (locked):**

| Match | Confidence | Rule |
|-------|------------|------|
| Full display name (word-boundary) | **0.90** | e.g. "Deborah Eisner" in decode/title/marketing |
| Unique last name only | **0.75** | e.g. "Eisner" → Deborah Eisner when unambiguous in cast bible |
| Ambiguous last name | omit or rank below 0.50 | Colliding surnames in bible — never auto-pick |

**`blocked_auto_apply`:** `true` whenever `enrichment_source == ops_manual` (even if characters are stub-only).

**Server-computed flags:** `character_stubs`, `is_stub_only`, `has_manual_characters` — no client stub duplication.

#### Frontend: Ghost chips + Accept / Dismiss

- Hero and enrichment forms only
- `suggestGeneration` counter for stale-response guard
- Refresh clears dismiss key + re-fetches for selected scene

---

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | **Chip + typeahead, not CSV or rigid select** | Approved UX principle |
| 2 | **Asset editor included in PR-OPS-UX-1** | Same component; consistency |
| 3 | **Viewport picker in PR-OPS-UX-1, integrated last** | Reuses suggest API; lowest regression risk |
| 4 | **Ghost suggestions hero + enrichment only in PR-2** | HITL batch surfaces |
| 5 | **`patch_ops_asset` fix in PR-OPS-UX-1** | Characters-only enrichment save must promote `ops_manual` |
| 6 | **Suggest endpoints read-only** | HITL guardrail |
| 7 | **No auto-merge on load** | Accept all required |
| 8 | **`blocked_auto_apply: true` whenever `ops_manual`** | Covers stub-only characters on manually enriched scenes |
| 9 | **Server returns stub flags** | No client stub duplication |
| 10 | **`cooccur` deferred to PR-OPS-UX-3** | Cold-start: 1 ops_manual scene cannot satisfy freq ≥ 3 |
| 11 | **`recent` typeahead source dropped** | Catalog `updatedAt` is not per-scene |
| 12 | **Actor name in ranking** | Viewport: search by actor |
| 13 | **`slugify_character_name()` in `character_utils.py`** | Public shared util |
| 14 | **MVP observability = pytest + manual only** | No ops logging convention exists |
| 15 | **`selectionGeneration` stale-response guard** | Rapid queue navigation |
| 16 | **`NEIGHBOR_RADIUS = 2` default** | Temporal prior within `act_segment`; tune post–first Montgomery session |
| 17 | **Last-name bible match at 0.75 when unique** | Principal approved — sufficient for ghost-chip UX |
| 18 | **Batch cell suggest deferred to PR-OPS-UX-3** | Principal approved — MVP is per-scene suggest on select only |

---

## Resolved Open Questions (principal, 2026-06-23)

| # | Question | Decision |
|---|----------|----------|
| 1 | Neighbor radius ±2 — tune after first session? | **Default ±2** (`NEIGHBOR_RADIUS = 2`). Revisit after first Montgomery review session once neighbor signal exists (~20+ confirmed scenes). |
| 2 | Last-name-only bible matches at 0.75 — sufficient? | **Yes** — locked for implementation. |
| 3 | Batch suggest deferred to PR-OPS-UX-3? | **Yes** — no bulk `suggest-batch` in PR-OPS-UX-1/2. |

---

## PR Plan

### PR-OPS-UX-1: Character chip input + typeahead API + ops_manual fix

**Title:** `feat(ops): character chip input, typeahead API, and ops_manual fix for characters`

**Dependencies:** None

**Files:** `character_utils.py`, `character_suggest.py`, `catalog.py`, `characters.py`, `main.py`, `chip-input.js`, `catalog.js`, `viewport.js`, `catalog.html`, `ops.css`, tests

**Acceptance criteria:**

- [ ] Enrichment-queue characters-only Save sets `enrichment_source: ops_manual`
- [ ] `GET /ops/catalog/characters/suggest?q=noll` returns Deborah Eisner (`match_field: actor_name`)
- [ ] Hero/enrichment/asset chips + viewport searchable picker
- [ ] Per-surface smoke checklist passed
- [ ] Full pytest suite green (346+)

---

### PR-OPS-UX-2: Scene character suggestions + ghost chips

**Title:** `feat(ops): scene character suggestions with ghost chips (HITL)`

**Dependencies:** PR-OPS-UX-1

**Files:** `character_suggest.py` (extend), `catalog.js`, `catalog.html`, `ops.css`, tests

**Acceptance criteria:**

- [ ] `POST /ops/catalog/scenes/{id}/suggest-characters` read-only with server stub flags
- [ ] `bible_mention` ghosts on stub scenes; no Alex/Morgan/Director in suggestions
- [ ] Accept all + Save persists; `ops_manual` promoted
- [ ] Refresh re-fetches; stale responses ignored on rapid switch
- [ ] pytest green

---

### Future PRs

| PR | Scope |
|----|-------|
| **PR-OPS-UX-3** | `cooccur` inference; LLM notes parser; **batch cell suggest** (≤50 scenes per act/segment filter) |
| **PR-OPS-UX-4** | Operator-auth mirrors; structured logging |
| **PR-OPS-UX-5** | Fan `facets.py` stub retirement |

---

*Approved: design review r1 + principal decisions r2 — 2026-06-23.*