# Scene Scout Loop Preview & Scrub Verify (IFP-2c UX)

| Field | Value |
|-------|-------|
| **Date** | 2026-06-25 |
| **Status** | Draft — awaiting principal sign-off |
| **Repo** | `C:\dev\maliburoad` (spoke UI + loop asset pipeline) |
| **Harness touch** | `markland-makato-harness` — optional `loop_preview_key` on retrieve hits |
| **Surface** | `https://ops.montgomerymarkland.com/film-intel.html` (Scene Scout) |
| **Principal decision** | **Option C** — thumbnail-sized inline loop in search rows; expanded loop + optional scrub in reject panel |

---

## 1. Problem

Scene Scout retrieve hits include characters, timecodes, and act/era metadata, but the **static thumb** is a single frame at scene midpoint. That frame may not show the attributed character(s) and cannot convey mood, tone, or stylistic enrichment. Operators cannot make confident reject decisions from metadata + one arbitrary frame.

**Goal:** Human-recognizably **complete** scene verification at low resolution and low bandwidth — without loading the full mezzanine or blocking on on-demand FFmpeg for every search.

---

## 2. Recommendation (Option C)

| Layer | UX | Load profile |
|-------|-----|--------------|
| **Search result row** | Muted **looping WebM** (~320px wide) in the thumb slot; metadata unchanged | ~50–150 KB per visible row; lazy via `IntersectionObserver` |
| **Reject panel (on select)** | **Larger loop** (card width) + enrichment summary | Reuses same loop URL; no extra fetch |
| **Reject panel (on demand)** | **Scrub** toggle → cached `preview-clip` MP4 + range transport | One fetch per scene per session; only when operator expands scrub |

Pre-baked loops handle ~90% of verify-before-reject. Scrub is the forensic tool for act-boundary disputes and frame-level character checks.

**Format:** WebM (VP9), not GIF — better compression and fewer artifacts on film grain.

---

## 3. Existing primitives (reuse)

| Primitive | Location | Reuse |
|-----------|----------|-------|
| Scene thumb extract | `docker/scene-detect/run_detect.py`, `scripts/generate_fan_thumbs.py` | Same mezzanine + `start_tc`/`end_tc` bounds |
| Preview-clip scrub | `GET /fan/assets/{id}/preview-clip`, `app/fan/preview_clip.py` | Reject-panel scrub only; cache in S3 `fan/preview-cache/` |
| Studio trim player | `hub/js/studio.js` `refreshPreviewClip()` | Debounce + generation token pattern |
| Director viewport transport | `ops/js/viewport.js` | Scrub range, ±1s steps, loop — scoped to clip duration |
| Scene Scout UI | `ops/js/film-intel.js`, `ops/film-intel.html` | Result cards + reject panel |
| Retrieve hit shape | `harness/fractalizer/read_api.py` | Add optional `loop_preview_key` |
| Thumb presign API | `GET /fan/assets/{id}/thumb` | Mirror for loop presign |

---

## 4. Asset pipeline

### 4.1 Catalog field

Add optional per-scene field on green catalog entries:

```json
{
  "id": "scene-274",
  "thumb_key": "fan/thumbs/scene-274.webp",
  "loop_preview_key": "fan/loops/scene-274.webm"
}
```

- **Bucket:** `maliburoad-creatives-source-{green_account}` (same as thumbs)
- **Prefix:** `fan/loops/{scene_id}.webm`
- **Absent key:** UI falls back to static thumb (current behavior)

### 4.2 Encode profile

FFmpeg extract from mezzanine MP4 at scene `start_tc` for `duration_sec`:

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Width | 320px (`scale=320:-2`) | Readable faces at thumbnail size; ~80 KB for 6s |
| Frame rate | 8 fps | Motion readable; halves bytes vs 15fps |
| Video codec | VP9 (`libvpx-vp9 -crf 42 -b:v 0`) | Smaller than H.264 at low rez |
| Audio | none (`-an`) | Scout is visual verify |
| Duration cap | `min(duration_sec, 15)` | Long scenes: first 15s loop is enough for scan |
| Faststart | N/A (WebM) | Whole file is tiny |

**Target size:** 40–150 KB per scene (836 scenes → ~50–120 MB total).

### 4.3 Generation paths

1. **Backfill script** `scripts/generate_scene_loop_previews.py` — batch from catalog + mezzanine (mirrors `generate_fan_thumbs.py --scenes`)
2. **Scene-detect optional flag** `GENERATE_LOOP_PREVIEWS=1` — emit `loop_preview_key` on cloud detect pass (defer if detect runtime budget is tight; backfill is sufficient for v1)
3. **Idempotent:** skip if S3 object exists and `ContentLength >= 2048` unless `--force`

### 4.4 Harness corpus (optional v1)

Extend `SceneRecord` + `scene_from_catalog_entry()` with `loop_preview_key`. Include in `FractalizerReader.retrieve()` hits so spoke UI can know availability without N catalog lookups. **Not required** if spoke always presigns via fan API by `scene_id`.

---

## 5. API

### 5.1 Single presign

```
GET /fan/assets/{asset_id}/loop-preview
→ { "asset_id", "url", "expires_in", "duration_sec", "start_tc", "end_tc" }
```

- 404 if no `loop_preview_key`
- Same `validate_asset_id` + `presigned_thumb_url` helper pattern (creative source bucket)
- CORS: existing fan asset origins (ops + hub)

### 5.2 Batch presign (search page)

```
GET /fan/assets/loop-previews?ids=scene-274,scene-275,...
→ { "loops": [{ "asset_id", "url", "duration_sec" }], "errors": [{ "asset_id", "error" }] }
```

Mirror `GET /fan/assets/thumbs?ids=`. Scene Scout calls once after retrieve with all `scene_id`s (max 20).

### 5.3 Scrub (unchanged)

```
GET /fan/assets/{asset_id}/preview-clip?start_tc=&end_tc=
```

Reject panel passes hit `start_tc` / `end_tc`. On-demand only.

---

## 6. UI — Scene Scout (`film-intel`)

### 6.1 Search result row (inline loop)

Replace static thumb with:

```html
<div class="scene-loop-wrap scene-loop-wrap--sm">
  <video class="scene-loop" muted loop playsinline preload="none" …></video>
</div>
```

| Behavior | Detail |
|----------|--------|
| Load URL | From batch `loop-previews` after retrieve |
| Autoplay | Only when row intersects viewport (`IntersectionObserver`, threshold 0.35) |
| Pause | When row leaves viewport (save CPU on long lists) |
| Fallback | Static thumb if loop missing or WebM error |
| Click row | Selects hit for reject (unchanged); does not stop loop |

CSS: reuse `scene-thumb-wrap` dimensions (~120×68 or existing thumb aspect); `object-fit: cover`.

### 6.2 Reject panel (expanded)

On `selectHit(hit)`:

| Block | Content |
|-------|---------|
| **Hero loop** | Same WebM, larger (`scene-loop-wrap--lg`, ~100% card width, max-height 40vh) |
| **Metadata** | Existing title, characters, timecode line, chips |
| **Scrub** | `<details>` or toggle **“Scrub scene”** — collapsed by default |

### 6.3 Scrub sub-panel (lazy)

When operator opens scrub:

1. Show loading on first `preview-clip` fetch
2. Bind `<video>` to presigned MP4 URL
3. Range input `0…1000` mapped to clip duration; ±1s buttons
4. Optional “Loop scene” checkbox (default on) — same bounds as hit TCs
5. Display playhead TC = `start_tc + offset`
6. Cache clip URL in `Map<scene_id, url>` for session

**Do not** load preview-clip for all search hits — only on scrub expand.

### 6.4 HTML changes (`film-intel.html`)

Add to reject panel inside `#reject-form`:

- `#reject-loop-wrap` (large video)
- `#reject-scrub-details` (`<details>` with video + transport)

No Director viewport dock on this page — keeps bundle small.

---

## 7. Data flow

```mermaid
sequenceDiagram
  participant Op as Operator
  participant SS as Scene Scout
  participant API as Malibu API
  participant S3 as Green S3

  Op->>SS: Search "raymond"
  SS->>API: POST /ops/film/retrieve
  API-->>SS: hits[] with scene_ids + metadata
  SS->>API: GET /fan/assets/loop-previews?ids=...
  API->>S3: presign loop_preview_key
  API-->>SS: loop URLs
  SS->>Op: Inline loops autoplay (visible rows)

  Op->>SS: Click hit → reject panel
  SS->>Op: Large loop (same URL)

  Op->>SS: Open "Scrub scene"
  SS->>API: GET preview-clip?start_tc&end_tc
  API->>S3: cache hit or FFmpeg/Lambda
  API-->>SS: MP4 presign URL
  SS->>Op: Scrub transport
```

---

## 8. Error handling

| Case | UX |
|------|-----|
| No `loop_preview_key` | Static thumb + label “No loop preview” |
| Presign 404 | Same fallback |
| WebM decode error | Fallback thumb; no console spam |
| Preview-clip rate limit (429) | “Scrub limit — try again in a few minutes” |
| Preview-clip cache miss (slow) | Spinner up to 30s; “Generating preview…” |
| Autoplay blocked | Show play overlay on large loop; inline may stay paused |

---

## 9. Testing

| Layer | Tests |
|-------|-------|
| API | `test_loop_preview.py` — presign, batch, missing key, invalid id |
| Encode script | Smoke one scene from fixture mezzanine; assert WebM size &lt; 200 KB |
| Ops JS | Manual dogfood: search raymond → loop shows Raymond motion; scrub seek |
| Harness | Optional: retrieve hit includes `loop_preview_key` when fixture has field |

---

## 10. Rollout

| Step | Action |
|------|--------|
| 1 | Backfill `fan/loops/*.webm` for green catalog (836 scenes) |
| 2 | Patch catalog JSON with `loop_preview_key` |
| 3 | Deploy API (`loop-preview` endpoints) |
| 4 | Deploy ops static (`film-intel.js`, `ops.css`, `film-intel.html`) |
| 5 | Optional harness deploy if retrieve carries `loop_preview_key` |
| 6 | CloudFront invalidation `/film-intel.html`, `/js/film-intel.js`, `/css/ops.css` |

**No hub deploy.** Ops-only.

---

## 11. Out of scope (v1)

- GIF output
- Inline scrub in search rows (panel only)
- Full Director viewport on film-intel page
- Regenerating loops on every fractalizer index run (manual/backfill on mezzanine cut only)
- Audio in loop previews

---

## 12. PR plan (implementation)

| PR | Repo | Scope |
|----|------|-------|
| **PR-SS-LOOP-1** | maliburoad | `generate_scene_loop_previews.py`, catalog `loop_preview_key`, backfill green |
| **PR-SS-LOOP-2** | maliburoad | `loop-preview` + batch API, tests |
| **PR-SS-LOOP-3** | maliburoad | Scene Scout UI — inline loop, expanded reject, lazy scrub |
| **PR-SS-LOOP-4** | harness (optional) | `loop_preview_key` on `SceneRecord` + retrieve hits |

PR-SS-LOOP-1 and PR-SS-LOOP-2 can ship in parallel after loop-1 script is ready. PR-SS-LOOP-3 depends on PR-SS-LOOP-2. PR-SS-LOOP-4 is optional convenience.

---

## 13. Success criteria

1. Search **raymond** → `scene-274` row shows a **looping** preview where Raymond is visible at least once during the loop.
2. Selecting the hit enlarges the same loop in the reject panel with full metadata.
3. Opening scrub loads a seekable clip bounded to scene TCs without downloading the full film.
4. Total extra bandwidth for a 5-hit search (loops only) stays under ~500 KB.
5. Reject workflow unchanged — reason + submit still required.

---

## 14. Open questions (defaults chosen)

| Question | Default |
|----------|---------|
| Long scenes (&gt;15s) | Loop first 15s only |
| VP9 vs H.264 MP4 | VP9 WebM for size; fallback thumb if browser fails |
| Operator auth on fan loop endpoints | Same as thumb — public presign with CORS; ops sends token anyway |

---

**Next step after approval:** invoke `writing-plans` skill for PR-SS-LOOP-1…3 implementation plan.