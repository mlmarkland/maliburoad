# Studio Scene Browse (Act × Segment) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the 886-scene arrow gallery with a 9-cell Act × Segment navigator (desktop 3×3 matrix, mobile tabs+chips), scene grid per cell, search/filters, and resume state — backed by catalog `browse.*` fields computed from placeholder act thirds.

**Architecture:** New `app/fan/browse.py` owns act boundary math and per-scene `browse` assignment. Catalog refresh Lambda and a one-shot sync script stamp `assets.film.acts` + `browse` on each scene. API exposes acts on `/fan/catalog` and cell counts on `/fan/browse/summary`. Studio Movie tab filters client-side by `browse.act_segment`; stills/onesheets tabs keep existing gallery. No new npm deps — lightweight scroll + lazy thumbs (≤~120 scenes per cell).

**Tech Stack:** Python 3.12 (FastAPI Lambda), pytest, vanilla JS, `hub/css/studio.css`, S3 catalog JSON, existing `parse_tc` in `app/fan/timecode.py`.

**Spec:** `docs/superpowers/specs/2026-06-15-studio-scene-browse-design.md`

---

## File map

| File | Responsibility |
|------|----------------|
| `services/api/app/fan/browse.py` | Act/segment boundaries, `assign_scene_browse()`, summary counts |
| `services/api/app/fan/catalog_api.py` | Wire browse into `list_catalog`, `list_assets`, new `browse_summary()` |
| `services/api/app/main.py` | `GET /fan/browse/summary` route |
| `services/api/data/fan-catalog.schema.json` | `film.acts`, `film.acts_mode`, `scene.browse`, metadata `mood_tags`/`locations` |
| `scripts/enrich-fan-catalog-browse.mjs` | One-shot: patch local + API catalog JSON with acts + browse fields |
| `services/lambda/mezzanine_catalog_refresh/handler.py` | Call browse enrich after scene ingest |
| `services/api/tests/test_browse.py` | TDD for boundary + assignment + summary |
| `services/api/tests/test_fan.py` | Integration: catalog acts, browse summary endpoint |
| `hub/studio.html` | Movie browse markup: matrix, mobile nav, search, chips, grid container |
| `hub/css/studio.css` | Matrix grid, mobile tabs/chips, browse bar |
| `hub/js/studio-browse.js` | Browse state, matrix/mobile UI, filter, persistence (new module) |
| `hub/js/studio.js` | Import/init browse module; Movie tab uses browse grid not arrow gallery |
| `scripts/test-studio-browse.mjs` | Playwright smoke: matrix tap, mobile tabs, resume cookie |

---

## PR-11e-browse-a — Catalog + API + Studio shell

### Task 1: Act/segment browse module (TDD)

**Files:**
- Create: `services/api/app/fan/browse.py`
- Create: `services/api/tests/test_browse.py`

- [ ] **Step 1: Write failing tests**

```python
# services/api/tests/test_browse.py
import pytest
from app.fan.browse import (
    SEGMENT_LABELS,
    build_placeholder_acts,
    assign_scene_browse,
    browse_summary_counts,
)


def test_build_placeholder_acts_thirds():
    acts, mode = build_placeholder_acts(duration_sec=5914.0, acts_mode="placeholder_thirds")
    assert mode == "placeholder_thirds"
    assert len(acts) == 3
    assert acts[0]["era_label"] == "1960"
    assert acts[1]["era_label"] == "1972"
    assert acts[2]["era_label"] == "Present Day"
    # acts span full runtime
    assert acts[0]["start_sec"] == 0.0
    assert acts[2]["end_sec"] == pytest.approx(5914.0, abs=1.0)


def test_assign_scene_browse_act2_noir():
    acts, _ = build_placeholder_acts(duration_sec=5914.0, acts_mode="placeholder_thirds")
    act2_start = acts[1]["start_sec"]
    act2_span = acts[1]["end_sec"] - act2_start
    # middle third of act 2
    mid = act2_start + act2_span * 0.5
    scene = {"id": "s1", "start_tc": _sec_to_tc(mid)}
    browse = assign_scene_browse(scene, acts=acts)
    assert browse["act"] == 2
    assert browse["segment"] == 2
    assert browse["act_segment"] == "A2.2"
    assert browse["segment_label"] == "Noir"
    assert browse["era_label"] == "1972"


def test_browse_summary_counts():
    acts, _ = build_placeholder_acts(5914.0, "placeholder_thirds")
    scenes = [
        {"start_tc": "00:05:00.000"},
        {"start_tc": "00:55:00.000"},
        {"start_tc": "01:30:00.000"},
    ]
    counts = browse_summary_counts(scenes, acts=acts)
    assert sum(counts.values()) == 3
    assert all(isinstance(v, int) for v in counts.values())


def _sec_to_tc(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd services/api && python -m pytest tests/test_browse.py -v
```

Expected: FAIL — `ModuleNotFoundError: app.fan.browse`

- [ ] **Step 3: Implement `browse.py`**

```python
# services/api/app/fan/browse.py
"""Act × segment browse assignment for fan scene catalog (PR-11e-browse)."""

from __future__ import annotations

from typing import Any

from app.fan.timecode import format_tc, parse_tc

SEGMENT_LABELS = {1: "Prelude", 2: "Noir", 3: "Climax"}
ERA_LABELS = {1: "1960", 2: "1972", 3: "Present Day"}


def build_placeholder_acts(
    *,
    duration_sec: float,
    acts_mode: str = "placeholder_thirds",
    director_acts: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], str]:
    if acts_mode == "director_cuts" and director_acts:
        acts = []
        for row in director_acts:
            acts.append({
                "id": int(row["id"]),
                "key": row.get("key") or f"A{row['id']}",
                "era_label": row.get("era_label") or ERA_LABELS[int(row["id"])],
                "start_sec": parse_tc(row["start_tc"]),
                "end_sec": parse_tc(row["end_tc"]),
                "start_tc": row["start_tc"],
                "end_tc": row["end_tc"],
            })
        return acts, "director_cuts"

    span = float(duration_sec)
    third = span / 3.0
    acts = []
    for i in range(3):
        start = i * third
        end = span if i == 2 else (i + 1) * third
        act_id = i + 1
        acts.append({
            "id": act_id,
            "key": f"A{act_id}",
            "era_label": ERA_LABELS[act_id],
            "start_sec": start,
            "end_sec": end,
            "start_tc": format_tc(start),
            "end_tc": format_tc(end),
        })
    return acts, "placeholder_thirds"


def _segment_for_offset(offset_sec: float, act_span: float) -> int:
    if act_span <= 0:
        return 1
    ratio = max(0.0, min(0.999999, offset_sec / act_span))
    if ratio < 1 / 3:
        return 1
    if ratio < 2 / 3:
        return 2
    return 3


def assign_scene_browse(
    scene: dict[str, Any],
    *,
    acts: list[dict[str, Any]],
) -> dict[str, Any]:
    start_sec = parse_tc(scene.get("start_tc") or "00:00:00")
    act_row = acts[-1]
    for candidate in acts:
        if start_sec >= candidate["start_sec"] and start_sec < candidate["end_sec"]:
            act_row = candidate
            break
        if start_sec >= candidate["start_sec"]:
            act_row = candidate

    act_id = int(act_row["id"])
    offset = start_sec - float(act_row["start_sec"])
    act_span = float(act_row["end_sec"]) - float(act_row["start_sec"])
    segment = _segment_for_offset(offset, act_span)
    return {
        "act": act_id,
        "segment": segment,
        "act_segment": f"A{act_id}.{segment}",
        "era_label": act_row.get("era_label") or ERA_LABELS[act_id],
        "segment_label": SEGMENT_LABELS[segment],
    }


def enrich_catalog_browse(catalog: dict[str, Any]) -> dict[str, Any]:
    assets = catalog.setdefault("assets", {})
    film = assets.setdefault("film", {})
    mezzanine = film.get("mezzanine") or {}
    duration = float(mezzanine.get("duration_sec") or 5914.0)
    acts_mode = film.get("acts_mode") or "placeholder_thirds"
    acts, resolved_mode = build_placeholder_acts(
        duration_sec=duration,
        acts_mode=acts_mode,
        director_acts=film.get("acts") if acts_mode == "director_cuts" else None,
    )
    film["acts_mode"] = resolved_mode
    film["acts"] = [
        {
            "id": a["id"],
            "key": a["key"],
            "era_label": a["era_label"],
            "start_tc": a["start_tc"],
            "end_tc": a["end_tc"],
        }
        for a in acts
    ]
    for scene in assets.get("scenes") or []:
        scene["browse"] = assign_scene_browse(scene, acts=acts)
    return catalog


def browse_summary_counts(
    scenes: list[dict[str, Any]],
    *,
    acts: list[dict[str, Any]],
) -> dict[str, int]:
    counts = {f"A{a['id']}.{s}": 0 for a in acts for s in (1, 2, 3)}
    for scene in scenes:
        browse = scene.get("browse") or assign_scene_browse(scene, acts=acts)
        key = browse.get("act_segment")
        if key in counts:
            counts[key] += 1
    return counts
```

- [ ] **Step 4: Run tests**

```bash
cd services/api && python -m pytest tests/test_browse.py -v
```

Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add services/api/app/fan/browse.py services/api/tests/test_browse.py
git commit -m "feat(api): act×segment browse assignment module (PR-11e-browse)"
```

---

### Task 2: Schema + enrich local catalog JSON

**Files:**
- Modify: `services/api/data/fan-catalog.schema.json`
- Create: `scripts/enrich-fan-catalog-browse.mjs`
- Modify: `services/api/data/fan-catalog.json` (generated output)
- Modify: `hub/data/fan-catalog.json` (sync copy)

- [ ] **Step 1: Extend schema** — add to `film` properties:

```json
"acts_mode": { "enum": ["placeholder_thirds", "director_cuts"] },
"acts": {
  "type": "array",
  "items": {
    "type": "object",
    "required": ["id", "key", "era_label", "start_tc", "end_tc"],
    "properties": {
      "id": { "type": "integer" },
      "key": { "type": "string" },
      "era_label": { "type": "string" },
      "start_tc": { "type": "string" },
      "end_tc": { "type": "string" }
    }
  }
}
```

Add to `sceneAsset.properties`:

```json
"browse": {
  "type": "object",
  "properties": {
    "act": { "type": "integer" },
    "segment": { "type": "integer" },
    "act_segment": { "type": "string" },
    "era_label": { "type": "string" },
    "segment_label": { "type": "string" }
  }
}
```

Add to `metadata.properties` (v2-ready, optional):

```json
"mood_tags": { "type": "array", "items": { "type": "string" } },
"locations": { "type": "array", "items": { "type": "string" } },
"scene_type": { "type": "string" }
```

- [ ] **Step 2: Create enrich script** — Node script shells to Python for single source of truth:

```javascript
// scripts/enrich-fan-catalog-browse.mjs
import { readFileSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const catalogPath = join(root, "services/api/data/fan-catalog.json");
const catalog = JSON.parse(readFileSync(catalogPath, "utf8"));

const py = spawnSync(
  "python",
  ["-c", `
from app.fan.browse import enrich_catalog_browse
import json, sys
catalog = json.load(sys.stdin)
print(json.dumps(enrich_catalog_browse(catalog), indent=2))
`],
  {
    input: JSON.stringify(catalog),
    cwd: join(root, "services/api"),
    encoding: "utf8",
  }
);
if (py.status !== 0) throw new Error(py.stderr || py.stdout);
const enriched = py.stdout;
writeFileSync(catalogPath, enriched + "\n");
writeFileSync(join(root, "hub/data/fan-catalog.json"), enriched + "\n");
console.log("Enriched fan-catalog.json with acts + browse fields");
```

- [ ] **Step 3: Run enrich**

```bash
node scripts/enrich-fan-catalog-browse.mjs
```

Expected: `Enriched fan-catalog.json with acts + browse fields`; spot-check one scene has `"browse": {"act_segment": "A1.1", ...}`.

- [ ] **Step 4: Commit**

```bash
git add services/api/data/fan-catalog.schema.json services/api/data/fan-catalog.json hub/data/fan-catalog.json scripts/enrich-fan-catalog-browse.mjs
git commit -m "feat(catalog): schema + enrich acts/browse on fan catalog"
```

---

### Task 3: API — catalog acts + browse summary endpoint

**Files:**
- Modify: `services/api/app/fan/catalog_api.py`
- Modify: `services/api/app/main.py`
- Modify: `services/api/tests/test_fan.py`

- [ ] **Step 1: Write failing integration test**

```python
# Add to services/api/tests/test_fan.py

def test_catalog_includes_film_acts(client):
    response = client.get("/fan/catalog")
    assert response.status_code == 200
    film = response.json()["assets"]["film"]
    assert film["acts_mode"] == "placeholder_thirds"
    assert len(film["acts"]) == 3
    assert film["acts"][0]["era_label"] == "1960"


def test_browse_summary_counts_nine_cells(client):
    response = client.get("/fan/browse/summary")
    assert response.status_code == 200
    data = response.json()
    assert "counts" in data
    assert "A1.1" in data["counts"]
    assert sum(data["counts"].values()) > 0
```

- [ ] **Step 2: Run test — expect FAIL** (404 on `/fan/browse/summary`)

```bash
cd services/api && python -m pytest tests/test_fan.py::test_catalog_includes_film_acts tests/test_fan.py::test_browse_summary_counts_nine_cells -v
```

- [ ] **Step 3: Implement API**

In `catalog_api.py`:

```python
from app.fan.browse import browse_summary_counts, build_placeholder_acts, enrich_catalog_browse

def list_catalog() -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_fan_catalog())  # idempotent enrich at read
    # ... existing public asset mapping ...
    if film.get("mezzanine"):
        public["film"] = {
            "mezzanine": { ... },
            "acts": catalog["assets"]["film"].get("acts", []),
            "acts_mode": catalog["assets"]["film"].get("acts_mode", "placeholder_thirds"),
            "full": {"is_spoiler": True, "available_after_decoder": True},
        }
```

Add:

```python
def browse_summary(*, decoder_unlocked: bool = False) -> dict[str, Any]:
    catalog = enrich_catalog_browse(load_fan_catalog())
    film = (catalog.get("assets") or {}).get("film") or {}
    duration = float((film.get("mezzanine") or {}).get("duration_sec") or 5914.0)
    acts_mode = film.get("acts_mode") or "placeholder_thirds"
    acts, _ = build_placeholder_acts(
        duration_sec=duration,
        acts_mode=acts_mode,
        director_acts=film.get("acts") if acts_mode == "director_cuts" else None,
    )
    scenes = catalog.get("assets", {}).get("scenes") or []
    if not decoder_unlocked:
        scenes = [s for s in scenes if not s.get("is_spoiler")]
    counts = browse_summary_counts(scenes, acts=acts)
    return {"acts_mode": acts_mode, "counts": counts, "total": len(scenes)}
```

In `list_assets` for `scene` type, ensure each asset includes `browse` (from enriched catalog).

In `main.py`:

```python
@app.get("/fan/browse/summary")
def fan_browse_summary(request: Request):
    unlocked = decoder_unlocked(
        cookie_header=request.headers.get("cookie"),
        decoder_header=request.headers.get("x-decoder"),
    )
    return browse_summary(decoder_unlocked=unlocked)
```

- [ ] **Step 4: Run tests**

```bash
cd services/api && python -m pytest tests/test_browse.py tests/test_fan.py -q
```

Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add services/api/app/fan/catalog_api.py services/api/app/main.py services/api/tests/test_fan.py
git commit -m "feat(api): expose film acts and browse summary endpoint"
```

---

### Task 4: Lambda catalog refresh calls enrich

**Files:**
- Modify: `services/lambda/mezzanine_catalog_refresh/handler.py`

- [ ] **Step 1: After building `assets["film"]`, inline minimal browse enrich**

Lambda cannot import `app.fan` — duplicate slim enrich in handler OR upload browse-enriched catalog from API script only.

**Chosen approach (YAGNI):** Lambda sets `acts_mode: placeholder_thirds` only; full `browse` stamping runs via `scripts/enrich-fan-catalog-browse.mjs` in deploy pipeline.

- [ ] **Step 2: Add to `deploy-aws.ps1` hub build section** (after catalog sync):

```powershell
node scripts/enrich-fan-catalog-browse.mjs
```

- [ ] **Step 3: Commit deploy script note in handler docstring**

```python
# Browse act/segment fields: run scripts/enrich-fan-catalog-browse.mjs after refresh (PR-11e-browse).
```

```bash
git add services/lambda/mezzanine_catalog_refresh/handler.py scripts/deploy-aws.ps1
git commit -m "chore: document browse enrich step after catalog refresh"
```

---

### Task 5: Studio HTML — browse chrome

**Files:**
- Modify: `hub/studio.html`

- [ ] **Step 1: Replace Movie tab gallery-nav block with browse UI**

Inside `#custom-panel`, only when scene tab active (JS toggles visibility), add before `#asset-gallery`:

```html
<div id="movie-browse" class="movie-browse" hidden>
  <div id="movie-browse-matrix" class="movie-browse-matrix" aria-label="Act and segment">
    <div class="movie-browse-matrix__corner" aria-hidden="true"></div>
    <div class="movie-browse-matrix__colhead">Prelude</div>
    <div class="movie-browse-matrix__colhead">Noir</div>
    <div class="movie-browse-matrix__colhead">Climax</div>
    <!-- 9 cells filled by studio-browse.js -->
  </div>
  <div id="movie-browse-mobile" class="movie-browse-mobile" hidden>
    <div class="movie-browse-act-tabs" role="tablist" aria-label="Act era">
      <button type="button" class="movie-browse-act-tab" data-act="1">1960</button>
      <button type="button" class="movie-browse-act-tab" data-act="2">1972</button>
      <button type="button" class="movie-browse-act-tab" data-act="3">Present Day</button>
    </div>
    <div class="movie-browse-segment-chips" role="group" aria-label="Segment">
      <button type="button" class="movie-browse-seg-chip" data-segment="1">Prelude</button>
      <button type="button" class="movie-browse-seg-chip" data-segment="2">Noir</button>
      <button type="button" class="movie-browse-seg-chip" data-segment="3">Climax</button>
    </div>
  </div>
  <div class="movie-browse-context">
    <p id="movie-browse-label" class="movie-browse-label">1960 · Prelude · A1.1</p>
    <p id="movie-browse-count" class="movie-browse-count">Showing 0 of 0</p>
  </div>
  <div class="movie-browse-search-row">
    <input type="search" id="movie-browse-search" placeholder="Search scenes…" autocomplete="off" />
  </div>
  <div class="movie-browse-chips" id="movie-browse-chips">
    <button type="button" class="movie-browse-chip active" data-filter="pinned">Pinned</button>
    <button type="button" class="movie-browse-chip" data-filter="duration-short">&lt;15s</button>
  </div>
</div>
```

Keep `#asset-gallery` and `#gallery-nav` — hide `gallery-nav` permanently for `scene` type via JS.

- [ ] **Step 2: Add script tag before studio.js**

```html
<script src="/js/studio-browse.js"></script>
```

- [ ] **Step 3: Commit**

```bash
git add hub/studio.html
git commit -m "feat(studio): Movie browse markup — matrix, mobile nav, search row"
```

---

### Task 6: Studio CSS — matrix + responsive swap

**Files:**
- Modify: `hub/css/studio.css`

- [ ] **Step 1: Add styles**

Key rules:
- `.movie-browse-matrix` — CSS grid 4×4 (corner + 3 col headers + 3 rows × 4 cols); desktop `display:grid` at `min-width: 641px`
- `.movie-browse-matrix__cell` — min-height 4rem, neon border on `.active`, badge `.movie-browse-matrix__badge` top-right
- `.movie-browse-mobile` — `display:none` desktop; `@media (max-width:640px)` hide matrix, show mobile
- `.movie-browse-act-tab.active`, `.movie-browse-seg-chip.active` — match `.source-tab.active`
- `#gallery-nav[hidden]` — always hidden when browse active

- [ ] **Step 2: Commit**

```bash
git add hub/css/studio.css
git commit -m "feat(studio): Movie browse matrix + mobile navigator styles"
```

---

### Task 7: `studio-browse.js` — core state + grid

**Files:**
- Create: `hub/js/studio-browse.js`
- Modify: `hub/js/studio.js`
- Modify: `scripts/build-hub.mjs` (copy `studio-browse.js` to dist if not auto-copied)

- [ ] **Step 1: Create module** — exports `window.MalibuStudioBrowse.init({ els, catalog, decoderUnlocked, onSelectAsset })`

Core state:

```javascript
const BROWSE_COOKIE = "maliburoad_studio_browse";
const SEGMENTS = ["Prelude", "Noir", "Climax"];
const ERAS = { 1: "1960", 2: "1972", 3: "Present Day" };
let state = { act: 1, segment: 1, query: "", filters: { pinned: false, durationShort: false } };
```

Functions:
- `loadBrowseState()` / `saveBrowseState()` — localStorage + `document.cookie` JSON mirror
- `renderMatrix(counts)` — 9 cells with `data-act` `data-segment`, badge from `/fan/browse/summary`
- `renderMobileNav()` — sync tab/chip active classes
- `scenesForCell(scenes, state)` — filter `s.scene.browse.act_segment === \`A${act}.${segment}\``
- `renderSceneGrid(scenes)` — reuse thumb parallel fetch pattern from `renderGallery`; no pagination
- `setCell(act, segment)` — update state, save, re-render grid, update label/count
- `isDesktop()` — `matchMedia("(min-width: 641px)")`

- [ ] **Step 2: Wire in `studio.js`**

In `switchCustomTab("scene")`:
- Show `#movie-browse`, hide `#gallery-nav`
- Call `MalibuStudioBrowse.init(...)` once
- Replace `renderGallery()` path for scene type with `MalibuStudioBrowse.refresh()`

Stills/onesheets: keep existing `renderGallery()` + arrows unchanged.

- [ ] **Step 3: Manual smoke**

```bash
npm run build:hub && npx --yes serve hub/dist -l 3000
```

Open `/studio.html` → Custom → Movie → matrix cell shows scenes; mobile width shows tabs+chips.

- [ ] **Step 4: Commit**

```bash
git add hub/js/studio-browse.js hub/js/studio.js scripts/build-hub.mjs
git commit -m "feat(studio): act×segment browse module + Movie grid per cell"
```

---

## PR-11e-browse-b — Search, filters, persistence, tests

### Task 8: Search + filter chips

**Files:**
- Modify: `hub/js/studio-browse.js`

- [ ] **Step 1: Implement client-side fuzzy search**

```javascript
function matchesQuery(scene, q) {
  if (!q) return true;
  const hay = [
    scene.title,
    scene.metadata?.suggested_title,
    scene.metadata?.decode_blurb,
    scene.browse?.act_segment,
    scene.browse?.era_label,
    scene.browse?.segment_label,
    ...(scene.metadata?.characters || []),
    ...(scene.metadata?.locations || []),
    ...(scene.metadata?.mood_tags || []),
  ].filter(Boolean).join(" ").toLowerCase();
  return hay.includes(q.toLowerCase());
}
```

When `query` non-empty: search **all scenes** (ignore cell), show badge on cards, selecting result calls `setCell(scene.browse.act, scene.browse.segment)` then selects card.

- [ ] **Step 2: Filter chips**

- `pinned`: `scene.ops?.pinned_as_preset_scene`
- `duration-short`: `scene.duration_sec < 15`
- Active chips toggle `state.filters`; update count line `Showing X of Y`

- [ ] **Step 3: Empty states**

| Condition | Message |
|-----------|---------|
| Cell empty | `No scenes in this cell — try an adjacent segment or search.` |
| Filters empty | `No matches — clear filters.` |
| Search empty | `No scenes match “{query}”.` |

- [ ] **Step 4: Commit**

```bash
git add hub/js/studio-browse.js
git commit -m "feat(studio): Movie search, pinned/duration filters, empty states"
```

---

### Task 9: Resume state (localStorage + cookie)

**Files:**
- Modify: `hub/js/studio-browse.js`

- [ ] **Step 1: Persist on every `setCell` and filter change**

```javascript
function saveBrowseState() {
  const payload = JSON.stringify(state);
  try { localStorage.setItem(BROWSE_COOKIE, payload); } catch { /* ignore */ }
  document.cookie = `${BROWSE_COOKIE}=${encodeURIComponent(payload)}; max-age=31536000; path=/; samesite=lax`;
}

function loadBrowseState() {
  try {
    const raw = localStorage.getItem(BROWSE_COOKIE);
    if (raw) return { ...defaultState(), ...JSON.parse(raw) };
  } catch { /* ignore */ }
  const match = document.cookie.match(/maliburoad_studio_browse=([^;]+)/);
  if (match) return { ...defaultState(), ...JSON.parse(decodeURIComponent(match[1])) };
  return defaultState(); // act:1 segment:1
}
```

- [ ] **Step 2: Commit**

```bash
git add hub/js/studio-browse.js
git commit -m "feat(studio): persist Movie browse act/segment/filters"
```

---

### Task 10: Playwright smoke test

**Files:**
- Create: `scripts/test-studio-browse.mjs`

- [ ] **Step 1: Write test**

```javascript
import { chromium } from "playwright";
const url = process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();
await page.goto(url, { waitUntil: "networkidle", timeout: 60000 });
await page.click("#mode-custom");
await page.click('.source-tab[data-type="scene"]');
await page.waitForTimeout(2000);
// desktop matrix
const matrix = await page.$("#movie-browse-matrix");
const cell = await page.$('.movie-browse-matrix__cell[data-act="2"][data-segment="2"]');
if (cell) await cell.click();
await page.waitForTimeout(1000);
const result = await page.evaluate(() => ({
  label: document.getElementById("movie-browse-label")?.textContent,
  cards: document.querySelectorAll("#asset-gallery .asset-card").length,
  navHidden: document.getElementById("gallery-nav")?.hidden,
}));
console.log(JSON.stringify(result, null, 2));
await browser.close();
process.exitCode = result.cards > 0 && result.navHidden ? 0 : 1;
```

- [ ] **Step 2: Run against local dist**

```bash
npm run build:hub && npx --yes serve hub/dist -l 3000 &
STUDIO_URL=http://localhost:3000/studio.html node scripts/test-studio-browse.mjs
```

- [ ] **Step 3: Commit**

```bash
git add scripts/test-studio-browse.mjs
git commit -m "test: Playwright smoke for Movie act×segment browse"
```

---

### Task 11: Deploy + verify live

- [ ] **Step 1: Enrich catalog + run API tests**

```bash
node scripts/enrich-fan-catalog-browse.mjs
cd services/api && python -m pytest tests/test_browse.py tests/test_fan.py -q
```

- [ ] **Step 2: Deploy API**

```bash
pwsh scripts/deploy-api-lambda-only.ps1
```

- [ ] **Step 3: Deploy hub**

```bash
npm run build:hub
aws s3 sync hub/dist s3://maliburoad-hub-static-100002491542 --region us-east-1 --cache-control "public,max-age=300"
aws cloudfront create-invalidation --distribution-id E2NCP6GFMOAJZT --paths "/studio.html" "/js/studio.js" "/js/studio-browse.js" "/css/studio.css" "/data/fan-catalog.json"
```

- [ ] **Step 4: Live smoke**

```bash
node scripts/test-studio-browse.mjs
```

Expected: `cards > 0`, `navHidden: true`, label contains `1972` and `Noir`.

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| 9-cell act×segment model | Task 1, 2 |
| Placeholder act thirds | Task 1 `build_placeholder_acts` |
| `browse.*` on scenes | Task 1, 2 |
| Desktop 3×3 matrix | Task 5, 6, 7 |
| Mobile tabs+chips | Task 5, 6, 7 |
| Remove arrow paging (Movie) | Task 7 |
| Virtualized/light grid per cell | Task 7 (lazy thumbs, ≤120/cell) |
| Browse summary badges | Task 3, 7 |
| Search | Task 8 |
| Pinned + duration filters | Task 8 |
| Resume localStorage+cookie | Task 9 |
| Empty states | Task 8 |
| Schema mood/location (v2-ready) | Task 2 |
| Director cuts upgrade path | Task 1 `director_cuts` branch |
| Quick Create unchanged | Task 7 — only scene tab path |
| PR-11f ops editors | Out of scope — separate plan |

---

## Out of scope (follow-up PRs)

- **PR-11f:** Ops act cut editor, metadata tagging UI
- **PR-11e-browse-c:** Mood/location/character facet chips when `enrichment_pass ≥ 1`
- **Collapsed timeline scrubber** (“Jump by time in film”)
- Full windowing virtualizer for global search results >200

---

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-06-15-studio-scene-browse-plan.md`.

**Two execution options:**

1. **Subagent-Driven (recommended)** — fresh subagent per task, review between tasks  
2. **Inline Execution** — implement task-by-task in this session with checkpoints  

Which approach do you want?