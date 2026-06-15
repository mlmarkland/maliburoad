# Studio Scene Browse — Act × Segment Navigator

| Field | Value |
|-------|-------|
| **Date** | 2026-06-15 |
| **Status** | Approved — implemented PR-11e-browse-a/b (2026-06-15) |
| **PR ID** | PR-11e-scene-browse (extends PR-11e) |
| **Owner** | Montgomery Markland |
| **Depends on** | PR-11d (Studio UI), PR-11c (catalog API), PR-11f (ops metadata — phased) |
| **Surfaces** | `hub/studio.html` · `hub/js/studio.js` · `hub/css/studio.css` · `services/api/app/fan/catalog_api.py` · `ops/catalog.html` (act cuts, tags) |
| **Plan backlog** | `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md#pr-11e-scene-browse` |

---

## 1. Problem

Custom Create → **Movie** tab shows **886 scenes** in a **9-per-page arrow gallery** (~99 page clicks). User research (principal, 2026-06-15):

| Intent | Share | Implication |
|--------|-------|-------------|
| **B — Browse for vibe** | ~66% | Hero UI = evocative browse, not file paging |
| **A — Find a remembered moment** | ~33% | Secondary UI = temporal placement in the film |

Pagination is unsustainable. Search alone is weak while scene titles are still UUID-like and tags are empty.

---

## 2. Insight — narrative structure *is* the browse model

*Malibu Road* is organized in **three eras (acts)** with a repeating **three-beat shape** inside each act:

| Act | Era label | Segments (each ≈ 33% of act runtime) |
|-----|-----------|--------------------------------------|
| **Act 1** | 1960 | Prelude · Noir · Climax |
| **Act 2** | 1972 | Prelude · Noir · Climax |
| **Act 3** | Present Day | Prelude · Noir · Climax |

**Nine cells** (`A1.1` … `A3.3`) collapse 886 scenes into a learnable map. Segment names are **stable vocabulary**; era labels carry meaning. This aligns with how the film was made — coarse vibe maps to time without requiring rich per-scene tags on day one.

**UX principle stolen:** *Browse by feel at the act level, refine by fact inside the cell* (Netflix rows + DVD chapters + faceted search).

---

## 3. Locked decisions (2026-06-15)

| Topic | Decision |
|-------|----------|
| Primary navigator | **9-cell Act × Segment matrix** (era × Prelude/Noir/Climax) |
| Remove arrow paging | **Yes** — virtualized thumb grid within selected cell |
| Act boundary timecodes (v1) | **Placeholder** — equal thirds of full mezzanine runtime per act; equal thirds within each act for segments |
| Act boundary timecodes (v2) | Ops-editable cut list on `assets.film.acts[]`; catalog refresh recomputes scene `act_segment` |
| Spoiler gate | Unchanged — non-spoiler default; Decoder unlocks spoiler scenes + full film |
| Future tags | Algorithmic + ops: **mood** (psychedelic, gonzo, violent, meditative, spooky, …), **characters**, **locations** (Malibu, The Albatross Hotel, The Lasko House, Lost Hills, …) |
| Tag UI (v1) | Schema + filter chips ready; chips hidden or sparse until enrichment pass ≥ 1 |
| Quick Create scene lane | Unchanged — 7 non-spoiler presets only |
| Resume browse position | **Yes** — persist last `act` + `segment` (+ filters/search) in `localStorage` with cookie mirror (`maliburoad_studio_browse`) for cross-tab consistency |
| Segment labels | **Fixed fractal** — Prelude · Noir · Climax in every act; era label only changes on act |
| Desktop navigator (≥641px) | **3×3 matrix picker** — one tap selects act × segment |
| Mobile navigator (≤640px) | **Act tabs + segment chips** — two-step, thumb-friendly |

---

## 4. Navigation hierarchy

```
Level 0   Custom → Movie tab
Level 1   Act (era)     1960 | 1972 | Present Day
Level 2   Segment       Prelude | Noir | Climax
Level 3   Scene grid    virtualized thumbs in A2.2, etc.
Level 4   Trim          existing timeline slice UI
```

### 4.1 Desktop (≥641px) — 3×3 matrix hero

One tap picks era **and** beat. Row headers = era; column headers = fractal segment.

```
                    Prelude        Noir           Climax
  1960              [ A1.1 ]       [ A1.2 ]       [ A1.3 ]
  1972              [ A2.1 ]       [ A2.2 ●]       [ A2.3 ]
  Present Day       [ A3.1 ]       [ A3.2 ]       [ A3.3 ]

┌─ Context bar ───────────────────────────────────────────┐
│  1972 · Noir · A2.2          Showing 38 of 886          │
│  🔍 Search scenes…                                       │
│  [Non-spoiler ✓] [Pinned] [More filters ▼]              │
└─────────────────────────────────────────────────────────┘
┌─ Virtualized scene grid (3–4 cols) ─────────────────────┐
│  [thumb] [thumb] [thumb] …                               │
└─────────────────────────────────────────────────────────┘
▸ Jump by time in film (collapsed fine scrubber)
```

**Matrix cell UX:**
- Active cell: neon border + subtle fill (matches Studio chrome).
- Scene count badge per cell when > 0 (e.g. `38`).
- Empty cell: muted, still tappable — shows empty state in grid below.
- Keyboard: arrow keys move between cells; Enter selects.

### 4.2 Mobile (≤640px) — act tabs + segment chips

Two-step navigation — labels stay readable; matrix would be too dense on narrow screens.

```
┌─ Act tabs (scroll) ─────────────────────────────────────┐
│  1960    1972    Present Day                           │
└────────────────────────────────────────────────────────┘
┌─ Segment chips ───────────────────────────────────────┐
│  Prelude    Noir    Climax                             │
└────────────────────────────────────────────────────────┘
┌─ Scene grid (2 cols, virtualized scroll) ────────────┐
│  [thumb] [thumb] …                                     │
└────────────────────────────────────────────────────────┘
```

Search + filter chips shared with desktop; same `act` / `segment` state.

### 4.3 Responsive rule

| Viewport | Navigator | Shared below fold |
|----------|-----------|-------------------|
| Desktop | 3×3 matrix | context bar, search, chips, grid, timeline |
| Mobile | tabs + chips | same |

Both bind to one state object (`act`, `segment`, `act_segment`). `resize` does not reset selection; only layout component swaps. Breakpoint matches existing Studio gallery (`max-width: 640px` in `studio.js`).

---

## 5. Act & segment assignment (catalog)

### 5.1 Catalog structure (new)

Add to `assets.film`:

```json
{
  "acts": [
    { "id": 1, "key": "A1", "era_label": "1960", "start_tc": "00:00:00.000", "end_tc": "TBD" },
    { "id": 2, "key": "A2", "era_label": "1972", "start_tc": "TBD", "end_tc": "TBD" },
    { "id": 3, "key": "A3", "era_label": "Present Day", "start_tc": "TBD", "end_tc": "TBD" }
  ],
  "acts_mode": "placeholder_thirds"
}
```

- **`acts_mode`**: `placeholder_thirds` | `director_cuts`
- When `placeholder_thirds`: compute act boundaries as equal thirds of `mezzanine.duration_sec`; segment boundaries as equal thirds **within each act**.
- When `director_cuts`: use `acts[].start_tc` / `end_tc` from ops.

### 5.2 Per-scene computed fields

At catalog refresh (Lambda or API load), for each scene with `start_tc`:

| Field | Example | Rule |
|-------|---------|------|
| `browse.act` | `2` | From act boundaries |
| `browse.segment` | `2` | 1=Prelude, 2=Noir, 3=Climax within act |
| `browse.act_segment` | `"A2.2"` | `A{act}.{segment}` |
| `browse.era_label` | `"1972"` | From act definition |
| `browse.segment_label` | `"Noir"` | Fixed map 1→Prelude, 2→Noir, 3→Climax |

Store in catalog JSON (preferred for static hub fallback) or compute in API on `GET /fan/assets?type=scene`.

### 5.3 Scene card display

- **Title:** `metadata.suggested_title` when humanized; else `title`; never raw UUID in UI.
- **Subtitle:** `{era_label} · {segment_label}` + optional `decode_blurb` truncate.
- **Badges:** spoiler, pinned, duration sec.

---

## 6. Filtering & search (within and across cells)

### 6.1 v1 filters (ship with browse)

| Filter | Default | Notes |
|--------|---------|-------|
| Act + segment | A1.1 (or last visited, `sessionStorage`) | Primary |
| Non-spoiler | on (off if Decoder) | Existing gate |
| Pinned / featured | off | `ops.pinned_as_preset_scene` or future pin flag |
| Duration | any | Bands: `<15s`, `15–45s`, `>45s` |

### 6.2 v2 filters (schema now, UI when enriched)

| Facet | Source | Example values |
|-------|--------|----------------|
| Mood / vibe | `metadata.mood_tags[]` | psychedelic, gonzo, violent, meditative, spooky |
| Character | `metadata.characters[]` | protagonist names |
| Location | `metadata.locations[]` | Malibu, The Albatross Hotel, The Lasko House, Lost Hills |
| Scene type | `metadata.scene_type` | dialogue, action, trip, establishing |

**Chip bar** grows under “More filters”; facet counts shown when non-zero.

### 6.3 Search

- Single field: fuzzy match `suggested_title`, `decode_blurb`, `characters`, `locations`, `mood_tags`, `act_segment` key.
- Results **global** (all acts); each hit shows badge `A2.2 · 1972 · Noir`.
- Selecting a result sets act/segment state and scrolls grid to scene.

### 6.4 Empty states

- Cell empty (placeholder cuts wrong): “No scenes in this cell — try adjacent segment or search.”
- Filters too tight: “Showing 0 — clear filters.”
- Tags not enriched yet: “Location & mood filters fill in as the catalog is tagged.”

---

## 7. Metadata & enrichment roadmap

### 7.1 Schema extensions (`metadata`)

```json
{
  "mood_tags": ["psychedelic", "meditative"],
  "locations": ["The Albatross Hotel"],
  "characters": ["…"],
  "scene_type": "trip",
  "enrichment_pass": 1,
  "enrichment_source": "ops_manual | llm_batch | agent"
}
```

`tags[]` remains generic; prefer typed arrays for facets.

### 7.2 Enrichment pipeline (future PRs)

1. **Ops manual** (PR-11f) — catalog.html editors for act cuts, titles, tags.
2. **LLM batch** — mezzanine slice + thumb → propose mood/location/characters; HITL approve in ops.
3. **Agent** — swarm scout suggests tags from decode theory + script context.

**Minimum for fans:** character names + location at minimum (principal request). Mood tags refine within the 9-cell context.

### 7.3 Act cut upgrade path

1. v1: `acts_mode: placeholder_thirds` — zero principal input.
2. v2: Montgomery sets three act `end_tc` in ops → `director_cuts`.
3. v3: per-act segment boundaries editable (nine cuts) if prelude/noir/climax splits don’t match equal thirds.

Recompute all `browse.*` on save; no per-scene manual segment assignment unless override flag `ops.act_segment_override`.

---

## 8. API & client behavior

### 8.1 Endpoints

| Endpoint | Change |
|----------|--------|
| `GET /fan/catalog` | Include `assets.film.acts`, `acts_mode` |
| `GET /fan/assets?type=scene` | Optional query: `act`, `segment`, `q`, `mood`, `location`, `character`, `spoiler`, `pinned`, `duration_band` |
| `GET /fan/browse/summary` (new, optional) | Counts per `A{x}.{y}` for matrix badges |

Client may filter locally for v1 (886 scenes ≈ 200–400 KB JSON) if API query deferred.

### 8.2 Studio state

Persist in `sessionStorage`:

```json
{
  "movieAct": 2,
  "movieSegment": 2,
  "movieFilters": { "spoiler": false, "pinned": false },
  "movieQuery": ""
}
```

Optional URL: `studio.html?tab=movie&act=2&seg=2`.

### 8.3 Performance

- **Virtualized grid** — render ~20 DOM nodes; pool thumb `loading="lazy"`.
- **Parallel thumb fetch** — keep existing thumb cache; batch per visible window.
- Remove `GALLERY_PAGE_SIZE` arrow logic for Movie tab.

---

## 9. Ops catalog (PR-11f alignment)

| Ops action | Effect |
|------------|--------|
| Edit act `start_tc` / `end_tc` | Recompute segments; flip `acts_mode` to `director_cuts` |
| Edit scene title / blurb | Search + card recognition |
| Tag mood / location / character | Facet chips live in Studio |
| Pin scene | Featured filter + Quick preset candidate |
| Mark spoiler | Existing Decoder gate |

---

## 10. PR breakdown

| PR | Scope |
|----|-------|
| **PR-11e-browse-a** | Act/segment catalog model + placeholder thirds + API/compute + Studio **desktop 3×3 matrix** + **mobile tabs/chips** + virtualized grid; remove arrows |
| **PR-11e-browse-b** | Search + duration/pinned chips + sessionStorage + empty states |
| **PR-11f** | Ops act cuts + metadata editors + enrichment fields |
| **PR-11e-browse-c** | Mood/location/character facet chips when `enrichment_pass ≥ 1` |
| **Future** | LLM batch tagging, 3×3 matrix picker, collapsed timeline scrubber |

---

## 11. Success criteria

| Metric | Target |
|--------|--------|
| Clicks to first scene in a known cell | ≤ 2 (act + segment) |
| Page arrow clicks | 0 |
| Scene grid paint (desktop) | < 1s after cell select with cached catalog |
| User can answer “1972 noir section” without search | Yes, via A2 + Noir |
| Upgrade to director cuts | Ops edit only — no Studio redeploy |

---

## 12. Out of scope (v1)

- Replacing PySceneDetect scene boundaries
- Auto mood tagging without HITL
- Quick Create lane browse (stays 7-scene dropdown)
- Full-film card browse changes beyond existing Decoder virtual tile

---

## 13. Resolved questions (2026-06-15)

1. **Resume position** — last `act` + `segment` (+ filters) via `localStorage` + cookie mirror; first visit defaults to **A1.1** when no saved state.
2. **Segment labels** — Prelude / Noir / Climax everywhere (fractal structure); act tab carries era (1960 · 1972 · Present Day).
3. **3×3 matrix picker** — **desktop default** (≥641px); act tabs + segment chips on mobile (≤640px). Same state, responsive swap (see §4.3).

---

## 14. References

- User intent split: 66% vibe browse / 33% temporal memory (session 2026-06-15)
- Existing backlog: `pr-11e-scene-browse` in `docs/sessions/LATEST-SESSION.json`
- Catalog schema: `services/api/data/fan-catalog.schema.json`
- Current gallery: `hub/js/studio.js` — `GALLERY_PAGE_SIZE`, `renderGallery()`, `loadCustomAssets()`