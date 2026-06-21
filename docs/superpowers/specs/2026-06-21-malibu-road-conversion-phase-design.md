# Malibu Road Swarm Platform — Conversion Phase Design (Hero → Studio → Score)

| Field | Value |
|-------|-------|
| **Author** | Design Doc Writer (systems architect) |
| **Date** | 2026-06-21 |
| **Status** | Draft (rev 4 — post code review 2026-06-21) |
| **Repo** | `C:\dev\maliburoad` · branch `master` |
| **AWS Green** | `371397508650` · `us-east-1` · prefix `maliburoad-*` |
| **Canonical** | `www.montgomerymarkland.com` · API `api.montgomerymarkland.com` · Ops `ops.montgomerymarkland.com` |
| **Authority** | `docs/sessions/LATEST-SESSION.json`, `docs/CONTEXT-PORT.md`, UX + Guided + Grok specs |
| **North star** | WATCH (60% Tubi / 40% Amazon) · SCORE (conversion scorecard + HITL) · HUNT (swarm by TAM segment) |

---

## Overview

Phase A Studio polish (trim preview, Grok stepper, rate meter) and Guided Remix are **live** on green prod. The platform has **886 mezzanine-backed scenes**, **32 auto-stub hero scenes** (`browse_enrichment.hero_target: 32`, **1 reviewed** as of 2026-06-21), placement smoke (X/SES/Telegram HITL-gated), and a conversion scorecard — but **catalog truth still reads as stub** to fans, SEO lacks hero-scene depth, and the Studio iteration loop stops at first create.

This design bundles the **next conversion-focused phase**: director hero curation → GSC-ready sitemap expansion → Advanced prompt visibility → remix history / extend → full-film remix MVP → richer fan-job → scorecard attribution → swarm placement wired to hero assets. Work follows the dual-track doctrine from UX Reevaluation 1 (fan completion wins ties) while keeping Ops thin.

**Catalog baseline (verified `services/api/data/fan-catalog.json`):**

| Field | Value |
|-------|-------|
| Total scenes | 886 |
| Hero scenes (`ops.hero_scene`) | **32** |
| Reviewed (`needs_review: false`) | **1** |
| `browse_enrichment.hero_target` | 32 |
| `browse_enrichment.pass` | 0 |
| `assets.film.acts_mode` | **`placeholder_thirds`** (not `director_cuts`) |

Bootstrap code defaults to `HERO_TARGET_DEFAULT = 40` (`facets.py`) but production was bootstrapped at 32. Optional re-bootstrap to 40 is a Montgomery HITL decision (see Open Questions).

**Success bar (90 days post-ship):**

| Metric | Target | Instrument |
|--------|--------|------------|
| Hero scenes human-reviewed | **≥ 24 / 32 (75%)** with `needs_review: false` | `hero_summary().hero_reviewed` |
| GSC indexed hero URLs | ≥ 16 within 30 days (50% of heroes SEO-published) | Search Console coverage report |
| Advanced Create with prompt preview | 100% Grok scene/static modes | Studio deep test |
| Create → share/download | > 40% of completes | `fan_share_click` + `fan_download_click` / `fan_job_complete` |
| Studio → Watch click | Baseline + 15% lift | `fan_studio_watch_click` (global funnel rate MVP) |
| Full-film remix MVP | 5–10 min coherent output, Decoder-gated | `fan_full_film_remix_complete` |

**Recent shipped (post Phase A, commit `994ba8c`):** Desktop deep QA (`npm run test:studio-deep`, 7 checks); trim preview retry in `applyPreviewClip()` when wrap is in error state (`hub/js/studio.js:2421-2427`).

---

## Code Review Integration (rev 4)

Code review `grok-review-7f138f76` (2026-06-21) verified rev 3 against `master` @ `994ba8c`. **31 actionable findings** — incorporated below.

| Theme | Code evidence | Design revision |
|-------|---------------|-----------------|
| Swarm catalog key wrong | `catalog.py:24` → `fan/catalog.json` | §7.1 corrected |
| `hero_summary()` omits `marketing_blurb` | `hero.py:153-175` | PR-1 extended |
| History scan template | `fan_gallery.py:132-136` paginates; `rate_limit.py:26` does not | PR-6a canonical pattern |
| Watch-click join feasible | `share-sheet.js:332-355` sends `fan_job_id` on watch | §6.2 clarified |
| Green deploy weaker than full | `deploy-hub-green.ps1:24` skips verify/thumbs | PR-3 deploy gate |
| Preview rate limit in-memory | `rate_limit.py:86-105` | New PR-6a-prep |
| Fan event `workflow` stripped | `studio.js:3098` sends; `main.py:619` drops | PR-9 confirmed blocker |

---

## Background & Motivation

### Current state (verified 2026-06-21)

| Area | Evidence | Gap |
|------|----------|-----|
| **Hero bootstrap** | `hero.py` — `bootstrap_hero_scenes()`; prod catalog has **32** heroes, **1** reviewed | 31 still `needs_review: true`; stub titles |
| **Ops hero editor** | `ops/catalog.html` hero panel — title, decode, moods, locations, characters; `patch_hero_scene()` accepts `marketing_blurb` | Hero panel **lacks** `marketing_blurb` field (exists on enrichment/asset tab `#field-marketing` only); no `seo_slug` / `seo_published`; `patch_hero_scene()` does **not** sync `sort_order` or `seo_slug` today |
| **Studio browse** | `studio-browse.js` — 3×3 matrix; `filteredScenes()` filters by cell but **does not sort**; static fallback `loadStaticData()` at `studio.js:611-618`; API reload via `ensureSceneCatalog()` at `:906-921` | `_sort_scenes()` (`catalog_api.py:54-61`) ignores `hero_rank`; hub mirror must be fresh after `publish_catalog()` |
| **Guided scene pick** | `guided_remix.py` prefers `hero_scene` + `hero_rank` | Works on stubs; quality jumps after curation |
| **SEO baseline** | `build-hub.mjs:194-231` — 10 static URLs from `seo.pages`; `verify-seo-build.mjs` checks robots/sitemap/JSON-LD only (**no hero lander gate yet**) | No hero scene URLs; no `/scene/{slug}` landers; `deploy-hub-green.ps1` skips `verify:seo` |
| **Prompt visibility** | Guided: `#guided-prompt-preview` live; `POST /fan/jobs/plan` returns `grok_progress` only (`jobs.py:557`) | Advanced lacks resolved prompt preview |
| **Remix history** | `maliburoad-fan-jobs` DynamoDB — no `source_job_id`, no list endpoint; `fan_gallery.py:132-136` paginates scans; `rate_limit.py:26-29` **single-page scan** (undercount risk) | Users restart from scene zero; fix rate-limit pagination before adding history scan |
| **Full film** | `FILM_FULL_ID = "__film_full__"`; Guided `whole_film` `enabled: false`; `output_mode` Literal has no `full_film_remix` (`jobs.py:74`) | Decoder unlock has no async payoff; `acts_mode` still placeholder |
| **Scorecard** | `scorecard.py` — counts event types only; `FanEventIn` regex allows 5 types (`main.py:622`); handler drops extra fields | No funnel join; `studio.js` omits `guided_preset_id`, `scene_id`, `output_mode` on complete |
| **Swarm** | `swarm_supervisor/handler.py` — text-only HITL bundles; `CREATIVE_SOURCE_BUCKET` used for mission reports only (`swarm/reports/`) | No catalog read; no hero thumb / fan job assets |
| **Trim preview limits** | `preview_clip.py` + `check_preview_clip_rate_limit()` — in-memory `_preview_clip_hits` per Lambda instance | Limit resets on cold start; not shared across concurrent instances |

### Pain points

1. **Browse without soul** — stub titles block emotional discovery and SEO long-tail.
2. **SEO ceiling** — hub pages only; no hero scene landers.
3. **Trust gap on Advanced** — pre-flight shows steps/cost but not `build_prompt()` output.
4. **No iteration loop** — no history or extend path.
5. **Decoder payoff missing** — full-film tile inert; `acts_mode: placeholder_thirds`.

---

## Goals & Non-Goals

### Goals

1. **Hero curation pipeline** — Montgomery reviews 24+ of 32 heroes; published catalog drives Studio ordering, Guided picks, SEO landers.
2. **GSC sitemap** — Build-time sitemap includes `seo_published` hero pages + hub routes.
3. **Advanced prompt visibility** — `resolved_prompt` in plan endpoint before Create.
4. **Remix history + extend** — Visitor-scoped history; `source_job_id` chains with ownership validation.
5. **Full-film remix MVP** — Decoder-gated 5–10 min async reel (after director cuts configured).
6. **Conversion hooks** — Expand `FanEventIn` + scorecard dimensions.
7. **Swarm × hero** — Mood-matched hero thumbs in HITL bundles.

### Non-Goals

- Full 886-scene Ops review UI
- PR-11h v2, sourceless Advanced, blue teardown
- RINX cross-pollination
- 95 min full-film marketing claim in MVP
- Auto-publish without HITL

---

## Proposed Design

### System context

```mermaid
flowchart TB
    subgraph Public["Public Hub — single S3+CF distribution"]
        Hub["index / watch / decode / studio.html"]
        SceneLanders["scene/{slug}.html — build-time artifact"]
        Sitemap["sitemap.xml — build-time merge"]
    end

    subgraph API["API Lambda"]
        FanAPI["/fan/*"]
        OpsAPI["/ops/catalog/hero"]
        Events["/events + /fan/events"]
        Scorecard["compute_scorecard()"]
        Webhook["/gen/webhook/{adapter_id}"]
    end

    subgraph Ops["Ops CF+Access"]
        HeroEditor[Hero scenes tab]
        ScoreUI[Scorecard]
        HITL[HITL queue]
    end

    subgraph Data["AWS Data"]
        CatalogS3["S3 + hub/data/fan-catalog.json mirror"]
        FanJobs["DynamoDB maliburoad-fan-jobs"]
        EventsTable["DynamoDB maliburoad-events"]
    end

    subgraph Swarm["Swarm"]
        SFN["maliburoad-swarm-mission"]
        FullFilmSFN["maliburoad-full-film-remix — NEW"]
        Supervisor["swarm_supervisor"]
    end

    HeroEditor --> OpsAPI
    OpsAPI -->|publish_catalog| CatalogS3
    CatalogS3 -->|npm run build:hub reads mirror| SceneLanders
    SceneLanders --> Sitemap
    Hub --> Events
    FanAPI --> FanJobs
    FullFilmSFN -->|maliburoad_action complete_full_film_job| FanAPI
    Webhook -.->|Grok adapter jobs only| FanAPI
    Supervisor --> HITL
```

> **Note:** `studio.html` is part of the Public Hub distribution, not a separate runtime. Scene landers and sitemap are **build-time outputs** of `scripts/build-hub.mjs`, not API-generated at request time.

---

### 1. Hero curation pipeline

#### 1.1 Data model (existing + extensions)

```json
{
  "id": "scene-042",
  "thumb_key": "fan/thumbs/abc123.webp",
  "title": "The Albatross Lobby — Mirror Hall",
  "metadata": {
    "decode_blurb": "...",
    "marketing_blurb": "Neo-noir hotel corridor...",
    "mood_tags": ["noir", "dreamy"]
  },
  "ops": {
    "hero_scene": true,
    "hero_rank": 7,
    "needs_review": false,
    "sort_order": 7,
    "pinned_as_preset_scene": true,
    "seo_slug": "albatross-lobby-mirror-hall",
    "seo_published": true
  }
}
```

**Net-new fields (not in prod today):**

| Field | Location | Purpose |
|-------|----------|---------|
| `ops.seo_slug` | scene | URL slug for `/scene/{slug}.html` |
| `ops.seo_published` | scene | Sitemap + lander inclusion gate |
| `ops.sort_order` sync | scene | **New behavior** on mark reviewed — set `sort_order = hero_rank` |

**Existing fields reused:**

| Field | Location | Notes |
|-------|----------|-------|
| `metadata.marketing_blurb` | scene | Already in schema + `patch_hero_scene()`; **hero panel UI + `hero_summary()` response** must expose it (`hero.py:153-175` omits today; Ops `fillHeroForm()` at `catalog.js:421-433` never loads blurbs) |

#### 1.2 Enrichment gate (keep 50% rule — unified)

Existing logic in **both** `hero.py:225` and `facets.py:44`:

```python
if reviewed >= max(1, len(heroes) // 2):
    block["pass"] = 1
    block["mode"] = "live"
```

With **32 heroes**, live mode flips at **16 reviewed**. No separate `HERO_LIVE_THRESHOLD` env — avoids conflicting rules across `hero.py`, `facets.py`, and `hero_summary()`.

**Acceptance tests (PR-4):** boundary at 15 → stub, 16 → live; recompute `enrichment_pass()` consistently.

#### 1.3 Ops workflow

```mermaid
sequenceDiagram
    participant M as Montgomery
    participant OpsUI as catalog.js
    participant API as /ops/catalog/hero
    participant S3 as fan-catalog.json + hub mirror

    M->>OpsUI: Open Hero scenes tab
    OpsUI->>API: GET /ops/catalog/hero
    Note over API: bootstrap_hero_scenes() if hero_count < 30 (main.py:319-326)<br/>independent of hero_target: 32
    API-->>OpsUI: 32 heroes, hero_reviewed: 1
    loop Per scene
        M->>OpsUI: Edit title, decode, marketing_blurb, moods
        M->>OpsUI: Toggle "Publish to SEO" (optional)
        M->>OpsUI: Mark reviewed & next
        OpsUI->>API: PATCH /ops/catalog/hero/{id}
        Note over API: NEW: seo_slug auto, sort_order=hero_rank,<br/>pinned default true, seo_published per checkbox
        API->>S3: publish_catalog() → hub/data/fan-catalog.json
    end
    API-->>OpsUI: enrichment_pass: 1 when ≥16 reviewed
```

**Ops UI additions (PR-1):**

| Control | Behavior |
|---------|----------|
| `#hero-marketing` textarea | 160-char SEO hint; maps to `metadata.marketing_blurb` |
| `#hero-seo-published` checkbox | Maps to `ops.seo_published`; default **false** |
| `#hero-seo-slug` read-only | Preview + copy link; server auto-generates on first patch if blank |
| Progress chip | `hero_reviewed / hero_target` (shows `1/32` today) |
| Publish guidance | Recommend: enable SEO only when reviewed + `marketing_blurb` present + `!is_spoiler` |

**`seo_published` rules (server-side in `patch_hero_scene`):**

```python
# On mark_reviewed:
ops["sort_order"] = ops.get("hero_rank")          # NEW
ops.setdefault("pinned_as_preset_scene", True)      # NEW default for heroes
if not ops.get("seo_slug"):
    ops["seo_slug"] = _slugify(asset["title"], asset_id)  # NEW
# seo_published: only from explicit ops patch or checkbox — never auto-true
# Reject seo_published=true if is_spoiler or needs_review
```

**Rollback:** Set `seo_published: false` → `publish_catalog()` → `npm run build:hub` → `deploy-hub-green.ps1` removes URL from sitemap.

**Auto-slug:**

```python
def _slugify(title: str, asset_id: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48]
    return base or asset_id
```

#### 1.4 Studio browse ordering

**Root cause:** `_sort_scenes()` in `catalog_api.py:54-61` uses `sort_order` only, ignoring `hero_rank`.

**Fix (PR-2 — API only, sufficient for browse):**

```python
def _sort_scenes(scenes: list[dict]) -> list[dict]:
    def key(scene: dict) -> tuple:
        ops = scene.get("ops") or {}
        hero = 0 if ops.get("hero_scene") and not ops.get("needs_review") else 1
        hero_rank = ops.get("hero_rank") if hero == 0 else 9999
        order = ops.get("sort_order")
        return (hero, hero_rank, order is None, order or 9999, scene.get("id", ""))
    return sorted(scenes, key=key)
```

**Studio data path (prod):** Live Studio loads scenes via `GET /fan/assets?type=scene` (`studio.js:913`) → `list_assets()` → `_sort_scenes()` (`catalog_api.py:219`). Static `hub/data/fan-catalog.json` is fallback when `API` unset (`studio.js:924-927`). **PR-2 API fix affects production browse immediately** after API deploy — no hub rebuild required for browse ordering.

**PR-2 scope (revised):**

- API `_sort_scenes()` fix — primary path for prod Studio browse
- `studio-browse.js`: hero-badge chip only — **no client-side re-sort** (scenes array pre-sorted by API)
- Hub rebuild still required for SEO landers / Quick static fallback, not for live browse sort

#### 1.5 SEO scene landing pages

**Canonical URL:** `https://www.montgomerymarkland.com/scene/{seo_slug}.html`  
**Deep link only:** `/studio.html?scene={id}` — not in sitemap (Open Q1 resolved).

**Build pipeline (two-step — thumbs require AWS credentials):**

**Step 0 — `scripts/fetch-hero-thumbs.mjs`** (runs **before** `build:hub`):

```text
Input:  hub/data/fan-catalog.json (seo_published heroes)
Source: S3 creative bucket thumb_key paths (e.g. fan/thumbs/scene-001.webp)
Output: hub/.build-cache/scene-thumbs/{scene-id}.webp
Auth:   Green deploy role (same as deploy-hub-green.ps1 assume-role)
Skip:   When AWS creds absent (local dev) — landers use seo.json ogImage fallback
```

Invoked from `scripts/deploy-hub-green.ps1` **before** `npm run build:hub`:

```powershell
node scripts/fetch-hero-thumbs.mjs   # best-effort; warns if no creds
npm run build:hub
```

Also runs in `scripts/deploy-aws.ps1` full-bundle chain (`deploy-aws.ps1:400-401`).

**Step 1 — `build-hub.mjs`:**

1. Read `hub/data/fan-catalog.json` mirror (`publish_catalog()` writes this — `catalog.py:69-74`)
2. Filter: `ops.seo_published && !ops.needs_review && !is_spoiler`
3. Emit `hub/dist/scene/{slug}.html` from `hub/templates/scene-lander.html`
4. Copy cached thumb → `hub/dist/scene/thumbs/{scene-id}.webp` (if present)
5. `og:image`: `${canonicalUrl}/scene/thumbs/${scene.id}.webp` or `seo.ogImage` fallback

> **Do not use presigned URLs** in meta tags — they expire (~3600s). `build-hub.mjs` has **no AWS SDK**; thumb fetch is a separate pre-step with credentials.

**Scene lander analytics (PR-3):**

```html
<!-- scene-lander.html — fires on DOMContentLoaded -->
<script>
  window.maliburoadTrack?.("fan_scene_lander_visit", { scene_id: "{{scene_id}}", seo_slug: "{{slug}}" });
  fetch(`${API}/events`, { method: "POST", body: JSON.stringify({ event_type: "fan_scene_lander_visit", scene_id: "..." }) });
</script>
```

**Scene lander content:**

| Block | Source |
|-------|--------|
| H1 | `scene.title` |
| Meta description | `metadata.marketing_blurb` or truncated title |
| og:image | `/scene/thumbs/{id}.webp` (build-copied, stable) |
| CTA | Watch router + "Remix" → `/studio.html?scene={id}` |
| JSON-LD | `VideoObject` + `thumbnailUrl` stable path |

**Sitemap ceiling:** 10 hub + ≤32 hero = **≤42 URLs**.

---

### 2. GSC sitemap generation

Unchanged build-time approach. After PR-3:

1. `publish_catalog()` updates `hub/data/fan-catalog.json`
2. **`npm run build:hub`** — merges hero pages
3. **`pwsh scripts/deploy-hub-green.ps1`** — **required deploy gate**
4. `npm run verify:seo` (`scripts/verify-seo-build.mjs`) — asserts hero URL count ≥ 1 when catalog has `seo_published` heroes
5. Montgomery submits sitemap in GSC (HITL)

> **Deploy gate, not GitHub CI today:** `.github/workflows/ci.yml` runs `api` + `hub-mobile` only — no `build:hub` or `verify:seo`. SEO verification runs in `deploy-aws.ps1:400-401` and should be added to `deploy-hub-green.ps1`. Optional **PR-3 follow-up:** `hub-seo` CI job (no AWS creds — skips thumb fetch, validates static pages only).

---

### 3. PR-studio-prompt-visibility (Advanced)

#### 3.1 API change

Extend `FanJobPlanOut`:

```python
class FanJobPlanOut(BaseModel):
    grok_progress: GrokProgressOut | None = None
    resolved_prompt: str | None = None
    prompt_source: str | None = None
    prompt_max_length: int | None = None
```

**`infer_prompt_source(fields)` — new helper in `jobs.py`:**

| Condition | `prompt_source` |
|-----------|-----------------|
| `workflow == "guided"` or `guided_prompt` set | `"guided"` |
| `user_text` non-empty, no style pack fragment | `"user_text"` |
| `style_id` + empty `user_text` | `"style_pack"` |
| `template_id` drives copy | `"template"` |
| else | `"default"` |

**`resolved_prompt` guard — which modes return a prompt:**

| `output_mode` | `gen_adapter` | `source_type` | Returns `resolved_prompt`? |
|---------------|---------------|---------------|---------------------------|
| `animated` | `grok_imagine` | scene/still/onesheet | **Yes** |
| `long_remix` | `grok_imagine` | scene/trailer/film | **Yes** |
| `static` | `grok_imagine` | still/onesheet | **Yes** |
| `short_video` | any | scene | **No** — FFmpeg extract, no Grok prompt |
| any | non-Grok | any | **No** |

```python
def plan_fan_job(body, ...) -> FanJobPlanOut:
    fields = _validate_request(body, ...)
    prompt = None
    source = None
    max_len = None
    if fields.get("gen_adapter") in (None, "grok_imagine"):
        mode = fields.get("output_mode")
        if mode in {"animated", "long_remix", "static"}:
            from app.gen.clients.common import build_prompt
            prompt = build_prompt(fields)
            source = infer_prompt_source(fields)
            max_len = 500 if mode == "static" else 380
    return FanJobPlanOut(
        grok_progress=_grok_progress_out(fields),
        resolved_prompt=prompt,
        prompt_source=source,
        prompt_max_length=max_len,
    )
```

#### 3.2 Studio UI

`#advanced-prompt-preview` above Create; populated by `refreshGrokPlan()` from `data.resolved_prompt`. Mobile Review step parity.

---

### 4. PR-studio-remix-history

#### 4.1 Schema extensions

| Field | Type | Purpose |
|-------|------|---------|
| `source_job_id` | string \| null | Parent for extend |
| `root_job_id` | string \| null | Lineage root |
| `chain_depth` | int | 0–3 max |
| `visitor_id` | string | Server-assigned UUID hash |

#### 4.2 Visitor identity (spoofing-safe)

```python
# PR-6: main.py + jobs.py
# 1. On first fan_studio_visit: server generates visitor_id = uuid4()
# 2. Set httpOnly cookie maliburoad_visitor={uuid}; Secure; SameSite=Lax; Max-Age=31536000
# 3. IGNORE client X-Visitor-Id for auth (drop header trust)
# 4. On job create + history read: visitor_id = cookie only; 401 if missing
# 5. client_ip stored separately for rate limits (existing)
```

#### 4.3 History query — phased storage

**Pre-req (PR-6a-prep):** Paginate `rate_limit.py` job-count scan (today single-page at `:26-29` — undercount risk). Small PR before history MVP.

**MVP (PR-6a):** Filtered **paginated scan** on `maliburoad-fan-jobs` by `visitor_id` — **canonical template:** `_list_dynamodb_fan_jobs()` in `fan_gallery.py:132-136` (not `rate_limit.py`, which is an anti-pattern). At **<25k items/month**, acceptable for `limit=20` history.

**Follow-up (PR-6b):** GSI `visitor_id-created_at-index` + Terraform.

**Terraform gap (verified):** `infra/terraform/` manages `placement_bundles` and `creative_jobs` only — **`maliburoad-fan-jobs` not in IaC**. Table exists per `infra/green/LATEST-STATUS.json`.

**PR-6b IaC plan:**

1. Import existing table into `infra/terraform/fan_jobs.tf`
2. Add GSI via `aws_dynamodb_table` attribute `visitor_id` + `created_at`
3. Online index creation (on-demand capacity)
4. **Backfill:** new jobs get `visitor_id` at create; historical items `visitor_id: null` — excluded from history (no retroactive bind)

#### 4.4 Extend-remix dispatch (detailed)

```mermaid
sequenceDiagram
    participant Studio as studio.js
    participant API as POST /fan/jobs
    participant Jobs as jobs.py
    participant Dispatch as live_dispatch.py
    participant Grok as xAI

    Studio->>API: source_job_id + visitor cookie
    API->>Jobs: Load parent job
    Jobs->>Jobs: Verify parent.visitor_id == cookie visitor_id
    Jobs->>Jobs: Verify status=complete, chain_depth < 3
    Jobs->>Jobs: Resolve outputs[0] key fan/{parent_id}/*
    API->>Dispatch: extend_from_parent_output(parent)
    Dispatch->>Dispatch: Download parent mp4 from fan_derived_bucket
    Dispatch->>Dispatch: _prepare_extend_stage_bytes (reuse existing)
    Dispatch->>Grok: submit_grok_video_edit (not mezzanine re-extract)
    Note over Dispatch: Sets source_job_id, root_job_id, chain_depth+1<br/>Separate from in-job grok_chain extend hops<br/>Subject to GROK_VIDEO_MAX_API_CALLS=5 per new job
```

**Ownership validation (not placement rules):**

```python
def _validate_extend_parent(parent: dict, visitor_id: str) -> str:
    if parent.get("visitor_id") != visitor_id:
        raise PermissionError("Not your remix")
    if parent.get("status") != "complete":
        raise ValueError("Parent job not complete")
    key = (parent.get("outputs") or [""])[0]
    if not key.startswith(f"fan/{parent['fan_job_id']}/"):
        raise ValueError("Invalid parent output")
    if parent.get("output_mode") not in {"animated", "long_remix"}:
        raise ValueError("Extend only supported for Grok video remixes")
    return key
```

**vs in-job extend:** Existing `grok_chain.staged_edit_key` handles extend **within** one job. Cross-job extend is a **new entry path** in `live_dispatch.py` that seeds from parent output bytes, not mezzanine trim.

---

### 5. PR-full-film-remix-mvp

#### 5.1 Prerequisites

| Prerequisite | Status | PR |
|--------------|--------|-----|
| Reviewed heroes (≥16) | 1/32 today | PR-1 + Montgomery |
| **Director act cuts** | `acts_mode: placeholder_thirds` | **PR-0: `PR-ops-film-director-cuts`** — `PATCH /ops/catalog/film` with `{ act_ends: [...] }` (`main.py:309`, `patch_ops_film_acts()` in `catalog.py:335`) |
| Mezzanine active | ✓ v1-hls-standard | — |

#### 5.2 Segment planner (corrected catalog shape)

```python
def plan_full_film_segments(catalog: dict, *, target_sec: int = 480) -> list[dict]:
    film = catalog.get("assets", {}).get("film", {})
    acts_mode = film.get("acts_mode") or "placeholder_thirds"
    acts = film.get("acts") or []
    if acts_mode != "director_cuts" or len(acts) < 3:
        raise ValueError("Director act cuts required — configure in Ops Film structure tab")

    heroes = [s for s in scenes if ops.hero_scene and not ops.needs_review and not s.is_spoiler]
    # Weight hero picks by act boundaries from film.acts[].start_tc/end_tc
    # ~40s per segment → 12 segments for 8 min
    ...
```

Uses `assets.film.acts[]` + `acts_mode: director_cuts` — **not** `catalog["director_cuts"]`.

#### 5.3 Full-film architecture (implementable spec)

**New resources:**

| Resource | Purpose |
|----------|---------|
| `maliburoad-full-film-remix` SFN | Orchestrate segments |
| `maliburoad-full-film-worker` Lambda | Per-segment Grok dispatch + poll |
| `maliburoad-full-film-stitch` Lambda | FFmpeg concat (reuse `fan-extract` FFmpeg layer pattern) |
| IAM role | S3 read/write fan-derived, invoke Lambda, SFN |

**ASL sketch:**

```
Start → PlanSegments (Lambda) → Map (max 15):
          SegmentRemix (Lambda: trim hero TC → Grok edit chain → S3 segment)
       → StitchSegments (Lambda: ffmpeg concat → fan/{job_id}/full-remix.mp4)
       → CompleteJob (Lambda: PATCH job status via internal invoke)
       → Success
Catch → FailJob (set FAILED, message, partial segments retained for ops)
```

**Completion hook (not SFN webhook, not `complete_external_job`):**

Grok adapter jobs use `POST /gen/webhook/{adapter_id}?fan_job_id=` (`main.py:845`) → `complete_external_job()` (`webhooks.py:95-114`), which **always uploads in-memory bytes** to `fan/{job_id}/{adapter_id}-derived.{ext}` — it cannot reference a pre-stitched S3 key.

Full-film stitch writes directly to `fan/{job_id}/full-remix.mp4`. Completion uses a **new helper** in `webhooks.py`:

```python
def complete_job_with_output_key(
    item: dict[str, Any],
    output_key: str,
    *,
    output_type: str = "video",
    message: str | None = None,
) -> dict[str, Any]:
    """Mark job complete when output already exists in fan_derived_bucket."""
    if not s3_object_exists(settings.fan_derived_bucket, output_key):
        raise ValueError(f"Output missing: {output_key}")
    item["outputs"] = [output_key]
    item["output_type"] = output_type
    item["preview_url"] = fan_worker.presigned_preview_url(output_key)
    item["status"] = FanJobStatus.COMPLETE.value
    item["message"] = message or "Full-film remix ready — shareable."
    fan_jobs._save(item)
    return item
```

Stitch Lambda invokes API Lambda asynchronously:

```json
{"maliburoad_action": "complete_full_film_job", "fan_job_id": "...", "output_key": "fan/{id}/full-remix.mp4"}
```

`handler()` dispatches alongside existing `process_fan_job` → calls `complete_job_with_output_key()`, **not** `complete_external_job()`.

**Job schema changes:**

```python
# jobs.py FanJobIn
output_mode: Literal[..., "full_film_remix"]  # extend enum
source_job_id: str | None = None              # extend only

# grok_chain extension for style lock across segments (NEW field)
grok_chain.style_prefix: str  # frozen Guided preset prompt_fragment
```

**`grok_chain.style_token` referenced in v1 spec does not exist today** — use `style_prefix` string field instead.

#### 5.4 Cost guardrails

| Constant | Value |
|----------|-------|
| `FULL_FILM_MAX_SEGMENTS` | 12 |
| `FULL_FILM_MAX_API_CALLS` | 36 |
| `FULL_FILM_RATE_LIMIT` | **2 per visitor_id per 24h AND 2 per client_ip per 24h** (dual limit) |

Reuse `count_recent_jobs_for_ip` pattern + new `count_recent_full_film_for_visitor`.

#### 5.5 PR split

| PR | Scope |
|----|-------|
| **PR-0** | `PR-ops-film-director-cuts` — Montgomery sets 3 act TCs |
| **PR-10a** | Spike: 3-segment coherence test (manual/script) |
| **PR-10b** | SFN + worker + stitch Lambdas + IAM |
| **PR-10c** | API: `full_film_remix` validation, plan, dispatch, completion handler |
| **PR-11** | UI: enable `whole_film` scope — **depends on PR-10c + spike pass** |

---

### 6. Conversion measurement hooks

#### 6.1 `FanEventIn` — expand regex and handler

**Current blocker:** `main.py:622` regex allows only 5 types; `fan_event()` drops extra fields.

```python
ALLOWED_FAN_EVENTS = frozenset({
    "fan_share_click", "fan_download_click", "fan_studio_watch_click",
    "fan_job_complete", "fan_studio_visit",
    "fan_guided_create", "fan_extend_remix",
    "fan_full_film_remix_start", "fan_full_film_remix_complete",
    "fan_scene_lander_visit", "fan_prompt_preview_view",
})

class FanEventIn(BaseModel):
    event_type: str = Field(..., pattern=...)  # or use field_validator against ALLOWED_FAN_EVENTS
    fan_job_id: str | None = None
    source_job_id: str | None = None
    workflow: str | None = None
    guided_preset_id: str | None = None
    guided_scope: str | None = None
    output_mode: str | None = None
    scene_id: str | None = None
    template_id: str | None = None
    # ... utm fields, channel

def fan_event(body: FanEventIn):
    record = log_event(body.model_dump(exclude_none=True))  # forward ALL fields
```

#### 6.2 Scorecard dimensions (extend `compute_scorecard()`)

**`fan_funnel` block:**

```python
fan_funnel = {
    "studio_visit": fan_advocacy.get("fan_studio_visit", 0),
    "job_complete": fan_advocacy.get("fan_job_complete", 0),
    "share_or_download": (
        fan_advocacy.get("fan_share_click", 0) + fan_advocacy.get("fan_download_click", 0)
    ),
    "watch_click": fan_advocacy.get("fan_studio_watch_click", 0),
    "complete_to_watch_rate": 0.0,  # global ratio — see below
}
if fan_funnel["job_complete"]:
    fan_funnel["complete_to_watch_rate"] = round(
        fan_funnel["watch_click"] / fan_funnel["job_complete"], 3
    )
```

**`complete_to_watch_rate` semantics (MVP):** Default **global ratio** `watch_clicks / completes` for Ops simplicity. **Per-job join is instrumented today** — `share-sheet.js:332-355,508-545` sends `fan_job_id` on `fan_studio_watch_click`; blocked for scorecard v1 because **complete** events omit `workflow`, `scene_id`, `output_mode` (`studio.js:3098` sends `workflow` but `FanEventIn` strips it — PR-9). v2 can add per-job `complete_to_watch_rate` once PR-9 forwards all fields.

**`fan_by_workflow` block** — aggregate events carrying `workflow` field:

```python
fan_by_workflow = {
    "quick":   {"complete": 0, "watch": 0},
    "guided":  {"complete": 0, "watch": 0},
    "custom":  {"complete": 0, "watch": 0},
}
# Increment on fan_job_complete / fan_studio_watch_click when event.workflow present
```

**`hero_seo` block** — from `fan_scene_lander_visit` events (instrumented in PR-3 lander template):

```python
hero_seo = {
    "lander_visits": 0,
    "lander_to_studio": 0,  # events with utm_medium=scene_lander + subsequent fan_studio_visit same session (v2)
}
```

MVP counts `lander_visits` only; `lander_to_studio` deferred to v2 (session join complexity).

**Ops UI (PR-9):** `ops/js/scorecard.js` — new cards for Fan Funnel, Fan by Workflow, Hero SEO landers.

**Studio payload enrichment (PR-9):** `studio.js` `fan_job_complete` adds `guided_preset_id`, `scene_id`, `output_mode`, `workflow`.

#### 6.3 PR-9 dependency

**Decoupled from PR-6** — can ship after PR-5; no remix history required.

---

### 7. Swarm HUNT × hero assets

#### 7.1 Catalog read (new for supervisor)

```python
# swarm_supervisor/handler.py
# Must match services/api/app/ops/catalog.py CATALOG_S3_KEY
CATALOG_KEY = "fan/catalog.json"
BUCKET = os.environ["CREATIVE_SOURCE_BUCKET"]  # maliburoad-creative-*

@lru_cache(maxsize=1)
def _load_catalog(ttl_bucket: int) -> dict:
    # ttl_bucket = int(time.time() // 300) — 5 min cache
    ...
```

#### 7.2 Fan job asset selection (corrected endpoint)

**Wrong:** `GET /ops/fan-gallery?segment=...`  
**Correct:** `GET /ops/fan-jobs?days=30&limit=20` (`main.py:443`) — filter in supervisor by `workflow`, `guided_preset_id`, recent `created_at`; optional future `mood_tag` query param (PR-12b).

```python
def _pick_fan_remix_for_segment(segment: str) -> dict | None:
    jobs = ops_fan_jobs_list(days=14, limit=50)  # internal boto3 or HTTP to API
    # Filter complete video jobs; optional mood match via scene_id → catalog metadata
    ...
```

#### 7.3 Hero thumb in bundle

Use `thumb_key` from hero scene (`fan/thumbs/*.webp` in creative bucket) — **stable S3 key**, presigned at placement time via `place/assets.py:presigned_asset_url` (acceptable for email/X send, not SEO meta).

`provenance: "swarm"` + `source_ref.swarm_hook_id` + `hero_scene_id` on bundle metadata.

#### 7.4 PR-12 dependency

Can ship with **stub heroes** for thumb pick; quality improves as heroes reviewed. Not blocked on PR-1 completion.

---

## API / Interface Changes

### New endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/fan/catalog/hero-pages` | SEO-published heroes for build verification |
| `GET` | `/fan/jobs/history` | Visitor-scoped history (cookie auth) |

### Modified endpoints

| Method | Path | Change |
|--------|------|--------|
| `GET` | `/ops/catalog/hero` | `hero_summary()` includes `marketing_blurb`, `seo_slug`, `seo_published`, `sort_order` per hero |
| `PATCH` | `/ops/catalog/hero/{id}` | `seo_slug`, `seo_published`, `sort_order` sync (**new**), hero `marketing_blurb` |
| `POST` | `/fan/jobs/plan` | `resolved_prompt`, `prompt_source` |
| `POST` | `/fan/jobs` | `source_job_id`, `output_mode=full_film_remix` |
| `POST` | `/fan/events` | Expanded allowlist + field forwarding |

---

## Data Model Changes

### DynamoDB `maliburoad-fan-jobs`

| Change | PR |
|--------|-----|
| `source_job_id`, `root_job_id`, `chain_depth`, `visitor_id` | PR-6a |
| GSI `visitor_id-created_at-index` | PR-6b (Terraform `infra/terraform/fan_jobs.tf`) |

### `services/api/data/fan-catalog.schema.json`

Add to scene `ops`: `seo_slug`, `seo_published` — **PR-1**.

### Backfill

`scripts/backfill-hero-seo-slugs.mjs` — generate slugs for existing heroes without PATCH — **PR-1 or PR-3**.

---

## Alternatives Considered

### A. Dynamic sitemap API — **Rejected** (unchanged)

### B. Account-based history — **Rejected** (unchanged)

### C. 95 min full-film MVP — **Rejected** (unchanged)

### D. Swarm auto-post — **Rejected** (unchanged)

### E. Scene lander URL: `/scene/{slug}.html` vs `/studio.html?scene=`

| Option | Decision |
|--------|----------|
| `/scene/{slug}.html` | **Canonical** — SEO indexable, stable meta |
| `/studio.html?scene=` | Deep link / CTA only — not in sitemap |

### F. Dynamo GSI vs filtered scan for history

| Option | Pros | Cons |
|--------|------|------|
| **Paginated scan + FilterExpression (MVP)** | No IaC change; matches `fan_gallery.py` pattern | O(n) per query |
| **GSI (PR-6b)** | O(1) lookup | Terraform import + backfill |

**Decision:** MVP scan at stated volume; GSI when p95 history latency > 500ms or table > 100k items.

### G. Extend: true video continuation vs duplicate job + same prompt

| Option | Decision |
|--------|----------|
| **Parent output as Grok input (chosen)** | Genuine visual continuation |
| Duplicate prompt + new scene | Simpler but restarts visually |

---

## Security & Privacy Considerations

| Threat | Severity | Mitigation |
|--------|----------|------------|
| Cross-visitor history leak | High | httpOnly cookie; server-only `visitor_id`; ignore `X-Visitor-Id` |
| Extend S3 traversal | High | `_validate_extend_parent()` — visitor match + `fan/{parent_id}/` prefix |
| Full-film cost abuse | High | Dual limit: visitor_id **and** client_ip per 24h |
| Preview-clip rate bypass | Medium | In-memory limit per Lambda instance (`rate_limit.py:86-105`); move to Dynamo or API GW throttle (PR-6a-prep or PR-3 follow-up) |
| SEO spoiler leakage | Medium | `seo_published` rejected when `is_spoiler` or `needs_review` |
| RINX bleed | Critical | Account `371397508650` isolation |

---

## Observability

| Signal | Implementation | Alert wiring |
|--------|----------------|--------------|
| `hero_reviewed / hero_target` | `hero_summary()` → `LATEST-SESSION.json` | EPS weekly READ brief (existing); no Slack until EPS wired |
| Sitemap hero URL count | `npm run verify:seo` in `deploy-aws.ps1:401` / `deploy-hub-green.ps1` chain | **Deploy gate fail** (not GitHub CI until optional `hub-seo` job added in PR-3) |
| `fan_job_complete` rate | `log_event` → Dynamo | CloudWatch metric filter `maliburoad-events` (PR-9) |
| Full-film SFN failures | SFN `ExecutionsFailed` | CloudWatch alarm `maliburoad-full-film-remix-fail` (PR-10b) |
| Preview-clip 429 / stub MP4 | `preview_clip.py` stub path in dev | Return 503 in prod `auto` mode when FFmpeg/Lambda unavailable (not stub MP4) |
| HITL pending age | Ops scorecard bundle table | Manual check; email deferred |

---

## Rollout Plan

```
PR-0 (director cuts) ──┐
PR-1 (hero SEO fields) ─┼→ PR-2 + PR-3 + PR-4 (parallel)
                        │       ↓
                        │   ★ HUB DEPLOY GATE ★
                        │   publish_catalog → npm run build:hub → deploy-hub-green.ps1
                        │       ↓
                        ├→ PR-6a-prep → PR-5 ∥ PR-6a ∥ PR-9 (parallel)
                        │   PR-7 → PR-8
                        │   PR-10a (spike) → PR-10b → PR-10c → PR-11
                        └→ PR-12 (parallel after PR-1 merges)
                             PR-13 (after hub deploy)

Parallel (post PR #4 merge): PR-CR-0..4 Character Reference Factory
  → Fan Studio Grok likeness consistency (see 2026-06-21-character-reference-factory-design.md)
  → Start PR-CR-0 after wave-1 merge; hero curation improves mining, not a hard blocker
```

---

## Adjacent workstream — Character Reference Factory

| Field | Value |
|-------|-------|
| **Spec** | `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md` |
| **Plan** | `docs/superpowers/plans/2026-06-21-character-reference-factory-pr.md` |
| **Consumer** | Fan Studio — `character_refs` on plan + `build_prompt()` consistency block |
| **Start** | After conversion wave 1 (PR #4) merge |
| **Interaction** | Reviewed hero scenes → better anchor mining; independent of PR-3 SEO landers |

---

## Open Questions

| # | Question | Default |
|---|----------|---------|
| 1 | Re-bootstrap heroes from 32 → 40? | Stay at 32 unless Montgomery runs `bootstrap_hero_scenes(force=True, target=40)` |
| 2 | Auto `seo_published` on mark reviewed? | **No** — explicit checkbox only |
| 3 | Full-film email on complete? | In-session poll only |
| 4 | Swarm fan asset default? | Opt-in `use_fan_asset: true` on mission input |
| 5 | GSC API automation? | Manual HITL |

---

## Key Decisions

| Decision | Rationale |
|----------|-----------|
| **32-hero baseline** | Matches prod `fan-catalog.json`, not code default 40 |
| **50% enrichment gate (16/32)** | Unified rule in `hero.py` + `facets.py`; no conflicting env threshold |
| **`sort_order` / `seo_slug` sync is new PR-1 behavior** | Not present in `patch_hero_scene()` today |
| **Build-time sitemap + hub deploy gate** | Landers require `publish_catalog` → `build:hub` → deploy |
| **Stable og:image via dist-copied thumbs** | Presigned URLs expire |
| **Slug landers canonical; studio query param secondary** | SEO + Open Q1 resolved |
| **History MVP = scan; GSI = PR-6b** | Matches existing Dynamo patterns; IaC gap documented |
| **httpOnly visitor cookie; no trusted headers** | Prevents cross-visitor probing |
| **Full-film uses `film.acts` + director_cuts prerequisite** | Prod has `placeholder_thirds` today |
| **`complete_job_with_output_key` for pre-stitched S3 output** | `complete_external_job()` re-uploads bytes to `{adapter}-derived.{ext}` — wrong for `full-remix.mp4` |
| **`style_prefix` not `style_token`** | Field doesn't exist in current `grok_chain` |
| **Dual rate limit for full-film** | visitor_id + client_ip |
| **`complete_to_watch_rate` = global ratio** | Per-job join deferred |
| **PR-9 independent of PR-6** | Events/scorecard don't need history |
| **Swarm uses `GET /ops/fan-jobs`** | Actual endpoint name |
| **Swarm catalog key `fan/catalog.json`** | Matches `CATALOG_S3_KEY` in `catalog.py` (not `config/`) |
| **History scan copies `fan_gallery.py`** | `rate_limit.py` single-page scan is anti-pattern |
| **PR-6a-prep before history** | Fix rate-limit pagination + consider preview-clip Dynamo limit |
| **PR-2 parallel with PR-1** | Sort fix needs no `seo_*` fields |

---

## PR Plan

### PR-0: `PR-ops-film-director-cuts`

**Files:** Ops film structure tab (existing), `services/api/app/ops/catalog.py`, `services/api/tests/test_ops_catalog.py`  
**Depends:** —  
**Description:** Montgomery sets 3 act end TCs via `PATCH /ops/catalog/film` (`{ act_ends: ["HH:MM:SS", ...] }`) → `acts_mode: director_cuts`. Prerequisite for full-film planner.

---

### PR-1: `PR-hero-curation-ops-seo-fields`

**Files:** `services/api/app/ops/hero.py` (incl. `hero_summary()` payload), `services/api/data/fan-catalog.schema.json`, `ops/catalog.html`, `ops/js/catalog.js` (`fillHeroForm`, `collectHeroPatch`), `services/api/tests/test_ops_hero.py`, `scripts/backfill-hero-seo-slugs.mjs`

**Depends:** —

**Description:** **Net-new:** `seo_slug`, `seo_published`, `sort_order=hero_rank` on mark reviewed, auto-slug, pinned default. **Hero panel UI:** `marketing_blurb`, SEO publish checkbox, slug preview, progress chip. **API read path:** extend `hero_summary()` heroes list with `metadata.marketing_blurb`, `sort_order`, `seo_slug`, `seo_published` so hero tab can load/edit without asset tab. PATCH already accepts `marketing_blurb` via `patch_hero_scene()`.

---

### PR-2: `PR-hero-studio-browse-sort`

**Files:** `services/api/app/fan/catalog_api.py`, `hub/js/studio-browse.js` (hero badge only), `services/api/tests/test_fan.py`

**Depends:** — (parallel with PR-1; soft ordering only)

**Description:** Fix `_sort_scenes()` hero ordering (`catalog_api.py:54-61`). Hero badge in browse cells. Document hub rebuild requirement. No `seo_*` fields required.

---

### PR-3: `PR-hero-seo-landers-sitemap`

**Files:** `hub/templates/scene-lander.html`, `scripts/fetch-hero-thumbs.mjs` (new), `scripts/build-hub.mjs`, `scripts/deploy-hub-green.ps1`, `hub/data/seo.json`, `scripts/verify-seo-build.mjs` (hero URL assertion), `scripts/backfill-hero-seo-slugs.mjs`, `.github/workflows/ci.yml` (optional `hub-seo` job — static only, no AWS)

**Depends:** PR-1

**Description:** Pre-fetch hero thumbs from S3 (`fetch-hero-thumbs.mjs` before `build:hub`); build-time landers with stable `og:image`; `fan_scene_lander_visit` analytics snippet; merge sitemap. Add `verify:seo` to `deploy-hub-green.ps1`. **Deploy gate:** `publish_catalog` → `fetch-hero-thumbs` → `build:hub` → `verify:seo` → `deploy-hub-green.ps1`.

---

### PR-4: `PR-hero-enrichment-live-tests`

**Files:** `services/api/app/ops/hero.py`, `services/api/app/fan/facets.py`, `services/api/tests/test_ops_hero.py`, `services/api/tests/test_browse.py`

**Depends:** PR-1

**Description:** Acceptance tests for 50% threshold (15/16 boundary). No logic change — keep existing 50% rule. Update ops copy to "16 of 32".

---

### PR-5: `PR-studio-prompt-visibility`

**Files:** `services/api/app/fan/jobs.py`, `hub/studio.html`, `hub/js/studio.js`, `hub/js/studio-mobile.js`, `hub/css/studio.css`, `services/api/tests/test_fan.py`, `scripts/test-studio-deep.mjs`

**Depends:** —

**Description:** `resolved_prompt` + `infer_prompt_source()`; Advanced prompt preview. `short_video` excluded.

---

### PR-6a-prep: `PR-fan-dynamo-scan-hardening`

**Files:** `services/api/app/fan/rate_limit.py`, `services/api/tests/test_preview_clip.py` or new `test_rate_limit.py`, optionally `preview_clip.py` rate store

**Depends:** —

**Description:** Paginate job-count scan in `rate_limit.py:26-29` (fix undercount). Optionally move `check_preview_clip_rate_limit()` from in-memory dict to Dynamo TTL partition — limits shared across Lambda instances.

---

### PR-6a: `PR-studio-remix-history-api-scan`

**Files:** `services/api/app/fan/jobs.py`, `services/api/app/main.py`, `services/api/app/ops/fan_gallery.py` (extract shared paginated scan helper), `services/api/tests/test_fan.py`

**Depends:** PR-6a-prep (recommended)

**Description:** httpOnly `maliburoad_visitor` cookie; `visitor_id` on job create; `GET /fan/jobs/history` via **paginated** filtered scan (template: `fan_gallery.py:132-136`).

---

### PR-6b: `PR-studio-remix-history-gsi-terraform`

**Files:** `infra/terraform/fan_jobs.tf` (new), `services/api/app/fan/jobs.py`

**Depends:** PR-6a

**Description:** Import `maliburoad-fan-jobs`; add GSI; switch history query from scan to Query.

---

### PR-7: `PR-studio-remix-history-ui`

**Files:** `hub/studio.html`, `hub/js/studio.js`, `hub/css/studio.css`, `scripts/test-studio-mobile-deep.mjs`

**Depends:** PR-6a

**Description:** "Your remixes" drawer.

---

### PR-8: `PR-studio-extend-remix`

**Files:** `services/api/app/fan/jobs.py`, `services/api/app/gen/live_dispatch.py`, `hub/js/studio.js`, `services/api/tests/test_grok_*`

**Depends:** PR-6a

**Description:** `source_job_id` path with `_validate_extend_parent()`; parent output → Grok input dispatch.

---

### PR-9: `PR-scorecard-fan-funnel`

**Files:** `services/api/app/scorecard.py`, `services/api/app/main.py`, `hub/js/studio.js`, `hub/js/share-sheet.js`, `ops/js/scorecard.js`, `ops/index.html`, `services/api/tests/test_scorecard.py`

**Depends:** — (parallel with PR-5/PR-6a; `hero_seo` counts activate after PR-3 lander ships)

**Description:** Expand `FanEventIn` allowlist + forward all fields; add `fan_funnel`, `fan_by_workflow`, `hero_seo` scorecard dimensions; global `complete_to_watch_rate`; Ops UI funnel/workflow/SEO cards; enrich `studio.js` complete event payload.

---

### PR-10a: `PR-full-film-remix-spike`

**Files:** `scripts/spike-full-film-segments.mjs` (new), docs spike note

**Depends:** PR-0, PR-1 (≥3 reviewed heroes for test)

**Description:** Manual 3-segment coherence validation before infra investment.

---

### PR-10b: `PR-full-film-remix-infra`

**Files:** `infra/terraform/full_film_remix.tf`, `services/lambda/full_film_worker/`, `services/lambda/full_film_stitch/`, SFN ASL JSON

**Depends:** PR-10a pass

**Description:** SFN + Lambdas + IAM + FFmpeg stitch + CloudWatch alarm.

---

### PR-10c: `PR-full-film-remix-api`

**Files:** `services/api/app/fan/jobs.py`, `services/api/app/fan/full_film_plan.py`, `services/api/app/gen/webhooks.py` (`complete_job_with_output_key`), `services/api/app/main.py` (`complete_full_film_job` handler branch), `services/api/tests/test_fan.py`, `services/api/tests/test_gen_webhooks.py`

**Depends:** PR-10b, PR-0

**Description:** `full_film_remix` enum; planner using `film.acts`; `complete_job_with_output_key()` for pre-stitched `fan/{id}/full-remix.mp4`; dual rate limit.

---

### PR-11: `PR-full-film-remix-mvp-ui`

**Files:** `services/api/data/guided-remix-presets.json`, `hub/js/studio.js`, `hub/studio.html`

**Depends:** PR-10c

**Description:** Enable `whole_film` scope; Decoder-gated; async poll UX.

---

### PR-12: `PR-swarm-hero-assets`

**Files:** `services/lambda/swarm_supervisor/handler.py`, `scripts/smoke-swarm-phase1.ps1`

**Depends:** — (benefits from PR-1 reviewed heroes; not blocked)

**Description:** Catalog S3 read from `fan/catalog.json` (same key as `publish_catalog()`); mood-matched hero thumb; optional `use_fan_asset` via `GET /ops/fan-jobs` (note: endpoint paginates full table then filters in memory — acceptable at current volume; add status/workflow query params in PR-12b if missions scale).

---

### PR-13: `PR-gsc-handoff-docs`

**Files:** `docs/sessions/LATEST-SESSION.json`, SEO plan doc

**Depends:** PR-3 + hub deploy gate

**Description:** GSC checklist; session pointer update.

---

**Merge order:**

`PR-0` → `PR-1` + `PR-2` (parallel) → `PR-3` + `PR-4` → **hub deploy** → `PR-6a-prep` → `PR-5` + `PR-6a` + `PR-9` → `PR-7` → `PR-8` → `PR-6b` (optional) → `PR-10a` → `PR-10b` → `PR-10c` → `PR-11` → `PR-12` → `PR-13`

---

*End of design document (rev 4 — post code review `grok-review-7f138f76`).*