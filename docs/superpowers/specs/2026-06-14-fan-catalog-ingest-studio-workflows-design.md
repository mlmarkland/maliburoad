# Fan Catalog Ingest + Dual Studio Workflows — Design Spec

| Field | Value |
|-------|-------|
| **Date** | 2026-06-14 |
| **Status** | Approved — principal review 2026-06-14 |
| **PR ID** | PR-11 (Fan Catalog & Studio UX) |
| **Owner** | Montgomery Markland |
| **Depends on** | PR-10 (Fan Studio MVP) |
| **Plan** | `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md` |
| **Surfaces** | `www.montgomerymarkland.com/studio.html` · `scripts/ingest-fan-catalog.ps1` · `ops/catalog.html` |

---

## Locked decisions (2026-06-14)

| Topic | Decision |
|-------|----------|
| Video source | **Mezzanine HLS only** — no pre-sliced scene MP4s |
| Mezzanine quality (v1) | **1080p · 24 fps** streaming master; 2K/4K ladders deferred |
| Scene detection | **Aggressive** PySceneDetect → ops trim |
| Quick preset scenes | **Spoiler-free only** (7 slots); spoilers in Custom gallery post-Decoder |
| Decoder ritual | 60s dwell + theory-wall scroll + ≥3 checklist → button → cookie + localStorage |
| Decoder persistence | `maliburoad_decoder` cookie 1yr; PR-stub-account links later |
| Audio UI | **“Retain Original Audio if Supported”** — adapter capability matrix governs fallback |
| Gen adapters (6) | Grok Imagine, Runway, Luma, Kling, Pika, Midjourney |
| Offload policy | Short extract on AWS FFmpeg; gen/remix via adapters; full-film async queue |
| User adapter hooks | Ops BYOK secrets + webhooks; reuse principal’s existing API accounts |

---

## 1. Objective

Give Montgomery a **clear, repeatable place to drop film assets** (stills, one-sheets, mezzanine video) so the platform can ingest them safely, and expand Fan Studio with **two creation paths**:

1. **Quick Create** — three lanes (Still · One-sheet · Scene/Trailer/Movie) + style pack + output mode (static / animated / video).
2. **Custom Create** — source tabs + gallery + timeline slice against **mezzanine only** (no pre-slices).

**Video strategy:** mezzanine-first HLS ingest; scenes are **timecode ranges** auto-detected then ops-tweaked — not hand-uploaded short MP4s. Heavy remix/full-film jobs offload to external generative APIs via adapter plane.

Fan lane stays self-serve; staff HITL placement unchanged.

---

## 2. Problem today (PR-10 gaps)

| Gap | Impact |
|-----|--------|
| Assets referenced by `source_key` but **not uploaded** to S3 | Worker falls back to YouTube trailer thumb |
| No canonical **folder convention** for principal uploads | Ad-hoc keys, hard to scale catalog |
| Studio UI is **template-first**, not preset-first | Extra clicks; no “top 5” fast path |
| Source picker is per-template, not **unified by media type** | Confusing when same still works for meme + quote |
| `fan-scenes.json` is static JSON, disconnected from mezzanine | Movie lane can’t ship real clips until ingest + FFmpeg |

---

## 3. Recommended approach (3 options)

| Option | Summary | Pros | Cons |
|--------|---------|------|------|
| **A — Extend creatives-source `fan/` tree** | Single private bucket; principal uploads via existing presigned PUT + new ingest script | Reuses PR-1 upload plane; one IAM story | Mezzanine lives next to staff masters |
| **B — New `maliburoad-fan-source` bucket** | Fan-only mirror bucket synced from principal drops | Hard isolation | Extra bucket, sync job, duplicate storage |
| **C — Local `assets/fan/` in repo** | Commit JPEGs to git | Simple for dev | Wrong for masters/video; bloats repo |

**Recommendation: Option A.** Use `maliburoad-creatives-source-{account}` with a strict `fan/` prefix, staff-only write, fan API read whitelist. Matches PR-10 design note and existing `upload-creative.ps1`.

---

## 4. Where to put assets (principal ingest guide)

### 4.1 Local staging folder (your machine)

Mirror this on disk before upload — e.g. `C:\Film\MalibuRoad\fan-ingest\`:

```
fan-ingest/
├── README.md                    # copy of section 4 from this spec
├── stills/
│   ├── hotel-lobby.jpg          # 1920×1080+ still frames
│   ├── identity-loop.jpg
│   └── mirror-fracture.jpg
├── onesheets/
│   ├── malibu-road-onesheet.jpg
│   └── malibu-road-vertical.png
├── trailers/
│   └── official-15s.mp4         # pre-cut social-safe segments only
└── film/
    ├── mezzanine/
    │   ├── master.m3u8          # HLS mezzanine (not MP4 master)
    │   └── segments/            # .ts segments
    └── scenes.csv               # optional bulk scene editor → scenes.json
```

**Do not** put unreleased BTS, raw camera originals, or full ProRes masters in `fan/`. Staff-only paths stay under `staff/`, `onesheets/`, `trailers/master/` outside `fan/`.

### 4.2 S3 canonical keys (after upload)

Bucket: `s3://maliburoad-creatives-source-100002491542/`

| Media type | S3 prefix | Example key | Formats |
|------------|-----------|-------------|---------|
| **Stills / frames** | `fan/stills/` | `fan/stills/hotel-lobby.jpg` | JPG, PNG, WebP |
| **One-sheets** | `fan/onesheets/` | `fan/onesheets/malibu-road.jpg` | JPG, PNG |
| **Trailer clips** | `fan/trailers/` | `fan/trailers/official-15s.mp4` | MP4 (≤60s) |
| **Movie mezzanine** | `fan/film/mezzanine/` | `fan/film/mezzanine/master.m3u8` | HLS only |
| **Thumbnails (generated)** | `fan/thumbs/` | `fan/thumbs/hotel-lobby.webp` | WebP 400px |
| **Catalog manifest** | `fan/catalog.json` | `fan/catalog.json` | JSON |

Scene metadata (timecodes, spoiler tier) stays in **`fan/film/scenes.json`** (API + hub copy), not inferred from filenames alone.

### 4.3 How you upload (staff commands)

**Single file** (existing):

```powershell
pwsh scripts/upload-creative.ps1 `
  -File "C:\Film\MalibuRoad\fan-ingest\stills\hotel-lobby.jpg" `
  -Key "fan/stills/hotel-lobby.jpg"
```

**Batch ingest + catalog rebuild** (new in PR-11):

```powershell
pwsh scripts/ingest-fan-catalog.ps1 `
  -SourceDir "C:\Film\MalibuRoad\fan-ingest" `
  -RebuildCatalog
```

Script responsibilities:

1. Validate filenames, dimensions, duration caps.
2. Upload missing/changed files via presigned PUT.
3. Generate `fan/thumbs/*.webp` (Pillow Lambda or local).
4. Write `fan/catalog.json` + sync `services/api/data/fan-catalog.json` + `hub/data/fan-catalog.json`.
5. Print summary table (asset id, key, status).

**Movie video:** Upload mezzanine with AWS CLI multipart (HLS tree), not the single-file script:

```powershell
aws s3 sync "C:\Film\MalibuRoad\fan-ingest\film\mezzanine" `
  "s3://maliburoad-creatives-source-100002491542/fan/film/mezzanine/" `
  --exclude "*" --include "*.m3u8" --include "*.ts"
```

Mezzanine is **never** exposed via presigned GET to browsers. Workers read with Lambda IAM only.

---

## 5. Catalog data model

### 5.1 `fan/catalog.json` (master manifest)

```json
{
  "version": "1",
  "updatedAt": "2026-06-14",
  "assets": {
    "stills": [
      {
        "id": "hotel-lobby",
        "title": "Malibu Hotel Lobby",
        "source_key": "fan/stills/hotel-lobby.jpg",
        "thumb_key": "fan/thumbs/hotel-lobby.webp",
        "aspect": "16:9",
        "tags": ["noir", "hotel"],
        "allowedTemplates": ["meme_card", "quote_card", "poster_style"]
      }
    ],
    "onesheets": [
      {
        "id": "malibu-road",
        "title": "Official One-Sheet",
        "source_key": "fan/onesheets/malibu-road.jpg",
        "thumb_key": "fan/thumbs/malibu-road.webp",
        "allowedTemplates": ["poster_style", "meme_card"]
      }
    ],
    "scenes": [
      {
        "id": "malibu_dawn",
        "title": "Malibu Dawn",
        "start_tc": "00:02:15",
        "end_tc": "00:03:15",
        "spoiler_tier": 0,
        "thumb_key": "fan/thumbs/scene-malibu-dawn.webp",
        "mezzanine_playlist": "fan/film/mezzanine/master.m3u8"
      }
    ]
  },
  "presets": [
    {
      "id": "preset-neoir-poster-9x16",
      "label": "Neo-noir poster · vertical",
      "description": "Official one-sheet → neo-noir 9:16 share card",
      "template_id": "poster_style",
      "style_id": "neo_noir",
      "aspect": "9:16",
      "source_type": "onesheet",
      "asset_id": "malibu-road",
      "featured": true,
      "sort": 1
    }
  ]
}
```

### 5.2 Preset count rule

Ship **5–7 `featured: true` presets** in v1. Examples:

| # | Preset label | Bundled intent |
|---|--------------|----------------|
| 1 | Neo-noir poster · vertical | onesheet → poster_style neo_noir 9:16 |
| 2 | Psychedelic poster · square | onesheet → poster_style psychedelic 1:1 |
| 3 | Hotel meme · classic | still hotel-lobby → meme_card classic 1:1 |
| 4 | Identity quote · neon | still identity-loop → quote_card neon 4:5 |
| 5 | Malibu dawn clip · raw | scene malibu_dawn → scene_clip raw 9:16 |
| 6 | First trip clip · captioned | scene first_trip → scene_clip captioned 9:16 |
| 7 | Trailer recut · vertical | trailer official-15s → trailer_recut vertical 9:16 |

Principal can reorder via `sort` without code changes.

---

## 6. Studio UX — dual workflows

### 6.1 Mode selector (top of studio)

```
┌─────────────────────────────────────────────────────────────┐
│  Fan Studio                                                  │
│  ┌──────────────────┐  ┌──────────────────┐                 │
│  │ ● Quick Create   │  │ ○ Custom Create  │                 │
│  └──────────────────┘  └──────────────────┘                 │
└─────────────────────────────────────────────────────────────┘
```

### 6.2 Workflow A — Quick Create (preset dropdown)

```
Quick Create
  [ Neo-noir poster · vertical          ▼ ]   ← 5–7 presets
  [ optional: Your meme text___________ ]       ← only if preset allows
  [ Create → preview → share ]
```

- One dropdown (`#preset-id`) populated from `GET /fan/presets`.
- Optional text field shown only when preset’s template requires it.
- `POST /fan/jobs` body: `{ "preset_id": "preset-neoir-poster-9x16" }`.
- Server resolves preset → template + style + aspect + asset; no client-side assembly.

### 6.3 Workflow B — Custom Create (three source lanes)

```
Custom Create
  Source:  [ Stills ] [ One-sheets ] [ Movie ]   ← tabs
  ┌────┐ ┌────┐ ┌────┐ ┌────┐
  │thumb│ │thumb│ │thumb│ │thumb│                 ← grid from catalog
  └────┘ └────┘ └────┘ └────┘
  Template: [ Meme card ▼ ]   (filtered by asset)
  Style:    [ Classic ▼ ]
  Aspect:   [ 1:1 ▼ ]
  Text:     [________________]
  [ Create → preview → share ]
```

| Tab | Catalog slice | Picker UI | Video behavior |
|-----|---------------|-----------|----------------|
| **Stills** | `assets.stills` | Thumbnail grid | Image templates only |
| **One-sheets** | `assets.onesheets` | Thumbnail grid | Poster / meme / quote |
| **Movie** | `assets.scenes` | Scene cards + spoiler badge | scene_clip, trailer_recut |

- Selecting an asset **filters** template dropdown to `allowedTemplates`.
- Movie tab uses scene cards (duration, spoiler tier); no arbitrary scrubber in v1.
- `POST /fan/jobs` body:

```json
{
  "workflow": "custom",
  "source_type": "still",
  "asset_id": "hotel-lobby",
  "template_id": "meme_card",
  "style_id": "classic",
  "aspect": "1:1",
  "user_text": "when the loop hits different"
}
```

### 6.4 Preview thumbnails in UI

Studio loads thumbs via **`GET /fan/assets/{id}/thumb`** → short-lived presigned URL or public CloudFront path on derived/thumb bucket. Never expose `fan/film/mezzanine` URLs to the client.

---

## 7. API changes (PR-11)

| Endpoint | Purpose |
|----------|---------|
| `GET /fan/catalog` | Full manifest (assets + presets metadata) |
| `GET /fan/presets` | Featured presets only (5–7) |
| `GET /fan/assets` | `?type=still\|onesheet\|scene` — list for custom tabs |
| `GET /fan/assets/{id}/thumb` | Presigned thumb URL |
| `POST /fan/jobs` | Accept `preset_id` **or** `workflow: custom` + `source_type` + `asset_id` |
| `POST /fan/catalog/refresh` | Ops-only: rebuild catalog from S3 inventory (optional) |

Validation rules:

- `preset_id` and custom fields are **mutually exclusive**.
- `asset_id` must exist in catalog and match `source_type`.
- `template_id` must be in asset’s `allowedTemplates`.
- Scene spoiler tier > user max (from cookie/decode engagement later) → 403.

---

## 8. Architecture

```
Principal laptop (fan-ingest/)
        │
        ▼
scripts/ingest-fan-catalog.ps1 ──presigned PUT──► creatives-source/fan/**
        │                                              │
        │                                              ├─ stills/, onesheets/, trailers/
        │                                              ├─ film/mezzanine/ (HLS, Lambda-only read)
        │                                              └─ catalog.json + thumbs/
        ▼
GET /fan/catalog ◄── API reads manifest + validates keys exist
        │
        ▼
studio.html ── Quick (preset) or Custom (3 tabs) ── POST /fan/jobs
        │
        ▼
fan worker (existing PR-10) ──► fan-derived (watermarked output)
```

---

## 9. PR plan (DAG)

| PR | Scope |
|----|-------|
| **PR-11a** | S3 layout docs + `ingest-fan-catalog.ps1` + `fan/catalog.json` schema |
| **PR-11b** | Upload principal starter pack (3 stills, 1 onesheet, scenes.json) |
| **PR-11c** | API catalog/presets/assets endpoints + job resolver |
| **PR-11d** | Studio UI dual workflow (Quick + Custom tabs) |
| **PR-11e** | Thumb generator + `GET /fan/assets/{id}/thumb` |
| **PR-11f** | Mezzanine sync docs + PR-10d FFmpeg worker hook-up |

**Exit criteria:**

- [ ] Principal uploads 3 stills + 1 onesheet via ingest script; catalog shows them in API.
- [ ] Quick Create: pick preset #1 → job completes → share works.
- [ ] Custom Create: Stills tab → pick still → meme → job completes.
- [ ] Movie tab lists scenes; clip job uses mezzanine (after PR-10d).
- [ ] Network tab shows **no** mezzanine playlist URL.

---

## 10. Security & policy (unchanged from PR-10)

- Fan API whitelist: only keys listed in `catalog.json` or legacy `fan-templates.json` sources.
- `fan/film/mezzanine/**` — Lambda read only; never presigned to browser.
- Rate limit 5 jobs/hr/IP; Turnstile remains PR-10f.
- Block face-swap / deepfake params in user text.

---

## 11. Principal checklist (first ingest session)

1. Create local `fan-ingest/` folder per §4.1.
2. Export **3–5 stills** (JPG, ≥1920 wide) into `stills/`.
3. Export **1–2 one-sheets** into `onesheets/`.
4. Run `ingest-fan-catalog.ps1 -RebuildCatalog`.
5. (When ready) Sync HLS mezzanine to `fan/film/mezzanine/`.
6. Edit `fan/film/scenes.json` timecodes to match your mezzanine.
7. Open `/studio.html` → verify thumbs in Custom tabs + presets in Quick dropdown.

---

## 12. Differentiation vs staff creative lane

| Dimension | Staff (`/creative/upload-url`) | Fan catalog (PR-11) |
|-----------|-------------------------------|---------------------|
| Who uploads | Principal / craft agents | Principal only (ingest script) |
| Key prefix | Any valid key | `fan/**` only for studio |
| Write path | Ad-hoc + jobs | Manifest-driven catalog |
| Consumer pick | N/A | Presets + 3 source tabs |

---

## 13. Video ingest decision (locked)

**Skip pre-slices.** PR-11 ships **mezzanine HLS only** for film/trailer/scene source. Scenes = `start_tc` / `end_tc` into mezzanine; auto scene detection + ops tweak (§24). Short 3–8s Imagine-style clips are **cut from mezzanine at job time**, not uploaded as files.

---

---

## 15. HLS explained + FFmpeg mezzanine implications

### What is HLS?

**HTTP Live Streaming (HLS)** is how video is delivered in small chunks over HTTPS:

- A **playlist** file (`master.m3u8`) lists available quality levels.
- Each level points to **segment files** (`.ts`, ~2–10 seconds each).
- The player downloads segments sequentially; the CDN caches them like static files.

Apple invented it; it works everywhere (Safari, Chrome, Lambda, S3). It is **not** a single downloadable movie file — it is a **bundle of files** that together represent the film.

### Why we considered HLS for the mezzanine

| Benefit | Why it matters |
|---------|----------------|
| **Seek-friendly** | FFmpeg/Lambda can extract `start_tc→end_tc` without loading a 2GB MP4 |
| **CDN-native** | S3 + CloudFront serve segments; no special video server |
| **Quality ladders** | 1080p / 720p / 480p for slow mobile networks |
| **No browser URL to master** | Workers read segments with IAM; fans never get the playlist |

### What “FFmpeg mezzanine build” means

An ingest step that takes your **source master** (ProRes, MP4, whatever you have) and outputs:

```
fan/film/mezzanine/
  master.m3u8
  1080p.m3u8 + 1080p_000.ts, 1080p_001.ts, …
  720p.m3u8  + …
```

Typical command shape: `ffmpeg -i source.mp4 -codec: copy -start_number 0 -hls_time 6 -hls_list_size 0 …`

### Implications of including FFmpeg in ingest

| Area | Implication |
|------|-------------|
| **Time** | 95-min film → 15–45 min encode on a decent workstation; longer on Lambda (need Fargate/EC2 for batch) |
| **Storage** | ~1.5–3× source size (multiple rungs + segments) |
| **Complexity** | Ingest script must verify segment integrity, keyframe alignment for clean cuts |
| **Ops** | Re-ingest when color master changes; version mezzanine (`mezzanine/v2021/`) |
| **Studio** | Enables **timeline slice UI** (in/out handles) against the same asset fans/team use |
| **Without FFmpeg** | Simpler: upload **full MP4** + **pre-cut scene MP4s**; worker copies subclips via `-ss/-t` on MP4 (slower seeks, larger single object) |

### Decision (principal input 2026-06-14, revised)

> Full movie is already widely available. **IP hiding is not the goal.** Processing convenience and generative remix are.

**Catalog will include:**

- `assets.film.mezzanine` — HLS tree (`fan/film/mezzanine/`), canonical source for all video
- `assets.film.full` — pointer to same mezzanine, **`is_spoiler: true`**
- `assets.scenes[]` — **timecode-only** rows (`slice_mode: "mezzanine"`), no pre-cut MP4s
- `assets.trailers[]` — timecode ranges into mezzanine or separate trailer mezzanine

**PR-11 delivery:** mezzanine encode in ingest + scene auto-detection pass + timeline UI in Studio/Ops.

---

## 16. Metadata enrichment system (auto → manual passes)

Every ingested file gets a **`metadata` block** in `fan/catalog.json`, built in passes:

| Pass | Trigger | Auto fields | Manual (ops) |
|------|---------|-------------|--------------|
| **0 — Ingest** | `ingest-fan-catalog.ps1` | `id`, `source_key`, `ingested_at`, `file_size`, `content_hash`, `mime` | — |
| **1 — Probe** | Same script (Pillow/ffprobe) | `width`, `height`, `aspect`, `duration_sec`, `codec`, `created_at` (file mtime) | — |
| **2 — Suggest** | Lambda or local script | `suggested_title`, `suggested_tags`, `dominant_colors`, `suggested_templates` | — |
| **3 — Curate** | Ops catalog UI | — | `title`, `marketing_blurb`, `decode_blurb`, `characters[]`, `cast[]`, `director`, `start_tc`, `end_tc`, `duration_sec`, `is_spoiler`, `pinned_preset`, `sort_order`, `allowedTemplates` |

**`created_at`** = filesystem creation time at ingest (used for default preset selection).  
**`ingested_at`** = S3 upload timestamp (audit).  
Team can override display order without re-uploading.

### Example asset with metadata

```json
{
  "id": "hotel-lobby",
  "source_type": "still",
  "source_key": "fan/stills/hotel-lobby.jpg",
  "thumb_key": "fan/thumbs/hotel-lobby.webp",
  "is_spoiler": false,
  "metadata": {
    "ingested_at": "2026-06-14T12:00:00Z",
    "created_at": "2026-01-15T09:30:00Z",
    "width": 1920,
    "height": 1080,
    "suggested_title": "Hotel Lobby",
    "marketing_blurb": null,
    "decode_blurb": null,
    "characters": [],
    "cast": [],
    "director": "Montgomery Markland",
    "start_tc": null,
    "end_tc": null,
    "duration_sec": null,
    "tags": ["noir", "hotel"],
    "enrichment_pass": 2
  },
  "ops": {
    "pinned_as_preset_still": false,
    "sort_order": null
  }
}
```

---

## 17. Quick Create — three-lane presets (brainstorm outcome)

### Approaches considered

| Approach | UX | Verdict |
|----------|-----|---------|
| **A — 7 marketing-named recipes** | One dropdown, poetic labels | High copy maintenance |
| **B — 3 type dropdowns + style row** | Still / One-sheet / Scene each pick asset | **Selected** — matches ingest mental model |
| **C — Template-first** (PR-10) | Pick meme then hunt source | Too many clicks |

### Recommended Quick Create layout

```
Quick Create — pick your lane, we handle the style

  STILL         [ Malibu Hotel Lobby  ▼ ]  [🎲 Random]
  ONE-SHEET     [ Official One-Sheet  ▼ ]  [🎲 Random]
  SCENE         [ Malibu Dawn         ▼ ]  [🎲 Random]   ← max 7 scenes in list

  Output mode   [ Static image ▼ | Animated photo | Short video | Long remix ]
                ☑ Retain Original Audio if Supported   ☐ Generate new audio

  Style pack    [ Share-ready noir    ▼ ]   ← template+style+aspect bundle

  [ Create ]
```

### Output modes (per lane)

| Mode | Input types | On-platform | Off-platform (adapter) |
|------|-------------|-------------|------------------------|
| **Static image** | still, onesheet | Pillow/Bedrock style (PR-10 worker) | — |
| **Animated photo** | still, onesheet | Ken Burns / subtle motion (FFmpeg or API) | Runway image-to-video (≤5s) |
| **Short video** | scene, trailer slice (3–60s) | FFmpeg extract + watermark | **Grok Imagine** + Runway (3–8s extensions) |
| **Long remix** | scene, trailer, full film | Queue + webhook; watermark on return | See §25 gen adapters |

**Audio option** (video modes only):

- UI label: **“Retain Original Audio if Supported”** (not a guarantee).
- `audio_mode: "retain_if_supported" | "generate"` on job payload.
- Server reads `gen_adapter_capabilities[adapter].audio_retain` — if false and user checked retain, job proceeds with adapter default + warning in preview message.
- Generate routes to ElevenLabs or adapter-native audio when supported.

### Initial marketing copy (lanes + style packs)

**Lane labels (fixed UI chrome):**

| Lane | Header | Subcopy |
|------|--------|---------|
| Still | **Frame it** | Turn a film still into a shareable meme or quote card |
| One-sheet | **Poster pulse** | Neo-noir one-sheet energy for Stories and X |
| Scene | **Clip the trip** | A watermarked moment from the film — spoiler-safe picks first |

**Style packs (dropdown, v1 seed):**

| id | Label | Resolves to |
|----|-------|-------------|
| `pack-noir-share` | Share-ready noir | poster neo_noir 9:16 (onesheet) / meme noir 1:1 (still) / scene raw 9:16 |
| `pack-psychedelic` | Psychedelic glow | poster psychedelic 1:1 |
| `pack-meme-classic` | Classic meme | meme_card classic 1:1 |
| `pack-quote-neon` | Neon quote | quote_card neon 4:5 |
| `pack-vertical-clip` | Vertical clip | scene_clip captioned 9:16 |

Style pack resolver picks template/aspect **compatible with selected lane** (server-side).

### Default selection rule (earliest `created_at`)

For each of the **3 type dropdowns**, default selected asset:

```
DEFAULT(asset, type) =
  ops.pinned_preset_{type}  if set on ops catalog page
  else earliest created_at among assets of that type in catalog
```

First files dropped into ingest automatically become defaults — no manual preset wiring required for day one.

**Scene preset dropdown:** only the **first 7 non-spoiler scenes** by `sort_order` (if set) else `created_at` — never spoiler scenes in Quick Create.

### Random option

Each type dropdown includes **`__random__`**:

- Server picks uniformly from eligible assets of that type (respecting spoiler gate for scenes).
- Logged as `asset_id: "random"` → resolved id in job record for analytics.

---

## 18. Custom Create — Movie tab gallery

### Visibility rules

| Surface | Scenes shown | Full movie |
|---------|--------------|------------|
| **Custom → Movie tab** | All scenes where `is_spoiler: false` | Hidden until Decoder unlock |
| **Quick → Scene dropdown** | First 7 non-spoiler scenes (same sort rules) | N/A |
| **After Decoder unlock** | All scenes + full-film card | `assets.film.full` visible |

### Layout

| Viewport | Visible items | Navigation |
|----------|---------------|------------|
| **Mobile** | 1–3 scene cards (CSS `clamp`, typically 1 portrait / 2–3 landscape) | Horizontal swipe carousel |
| **Desktop** | 9 scene cards per page | Paginated gallery; pages = `ceil(scene_count / 9)` |

Non-deterministic scene count: gallery pages grow with ingest — no fixed cap.

**Full movie card** (spoiler, post-decoder): single tile “Full feature · 95 min” with slice UI entry point.

### Spoiler defaults (ops)

| Asset kind | `is_spoiler` default | Ops UI |
|------------|---------------------|--------|
| **Scene** | `false` | Toggle “Mark as spoiler” per scene |
| **Full film** | `true` | Always shown as spoiler in ops; fan sees after Decoder |
| **Stills / one-sheets** | `false` | Optional toggle for plot-reveal frames |

Replaces `spoiler_tier` integer with boolean + optional `spoiler_reason` string for ops notes.

---

## 19. Decoder unlock (“Becoming a Decoder”)

### Trigger (v1 — locked: B + C)

User qualifies when **all three**:

1. **Time on page** ≥ **60 seconds** on `/decode.html` (active tab, not background)
2. **Scroll engagement** — theory wall entered viewport (IntersectionObserver on `.card-grid`)
3. **Checklist** — ≥ **3** rewatch checklist items checked → enables button **“Unlock the deeper cut”** (not passive auto-unlock)

Recommended timing: **60s** balances “actually read” vs. friction; tune via `DECODER_MIN_DWELL_SEC` env (range 45–90).

### Persistence

Use **cookie** (1 year, `SameSite=Lax`, `Secure`) **and** `localStorage` mirror:

```
Set-Cookie: maliburoad_decoder=1; Max-Age=31536000; Path=/; Secure; SameSite=Lax
```

Survives browser close. Future **PR-12 stub account** can link decoder state to user id.

### Client behavior

```javascript
document.cookie = "maliburoad_decoder=1; max-age=31536000; path=/; samesite=lax";
localStorage.setItem("maliburoad_decoder", "1");
maliburoadTrack("decoder_unlock");
```

### Studio UX

On next visit to `/studio.html` with decoder flag:

- **Toast** (noir-styled, auto-dismiss 4s): **“Spoilers Unlocked!”** + subtle neon burst
- Movie tab reveals spoiler scenes + full-film tile
- Quick scene dropdown stays **spoiler-free**; spoiler content only in Custom Movie gallery

### API

`GET /fan/assets?type=scene` accepts header `X-Decoder: 1` or cookie → includes `is_spoiler: true` assets.  
Without flag: filter `is_spoiler: false` only.

---

## 20. Ops catalog management (preset pins)

New ops page: **`ops/catalog.html`** (or tab under command center)

| Action | Effect |
|--------|--------|
| **Pin as default still / onesheet / scene** | Sets `ops.pinned_as_preset_{type}` on asset |
| **Mark spoiler** | Sets `is_spoiler: true` |
| **Edit marketing blurb** | Pass 3 metadata |
| **Reorder scenes** | `sort_order` for preset dropdown + gallery |
| **Preview thumb** | Presigned thumb |
| **Timeline slice (team)** | Set `start_tc` / `end_tc` on new scene row from full mezzanine |

Persisted via `PATCH /ops/catalog/assets/{id}` → writes `fan/catalog.json` back to S3 (HITL-style, principal auth).

---

## 21. Automated slicing (fan + ops)

**Robust path** (preferred over hand-cutting every scene):

```
Full mezzanine (MP4 or HLS)
  → Studio/Ops timeline UI (in + out handles, max 60s fan / configurable ops)
  → POST /fan/jobs { source_type: "film", start_tc, end_tc, ... }
  → FFmpeg worker extracts → watermarked MP4 → fan-derived
```

Catalog entry `slice_mode: "mezzanine" | "dynamic"` only — **no `precut`**.

---

## 22. Roadmap (canonical)

| PR | Scope | Status |
|----|-------|--------|
| PR-1–4, PR-9, PR-10 | Creative, ops, HITL, adapters, SEO, fan studio MVP | **Done** |
| **PR-11** | Mezzanine ingest, catalog, dual workflow, scene detect | **Next** |
| PR-11a | S3 layout + mezzanine FFmpeg + ingest script | Planned |
| PR-11b | Aggressive scene detect + stills/onesheets ingest | Planned |
| PR-11c | Catalog API, presets, job resolver, audio_mode | Planned |
| PR-11d | Studio Quick/Custom UI + output modes | Planned |
| PR-11e | Thumbs + timeline slice UI | Planned |
| PR-11f | ops/catalog.html pins + metadata curate | Planned |
| PR-11g | Decoder UX (decode.html ritual + toast) | Planned |
| PR-11h | Gen adapters (6 providers + BYOK hooks) | Planned |
| PR-10d | FFmpeg scene extract worker | Planned |
| PR-10f | Turnstile + moderation | Planned |
| **PR-5** | AI caption translation lane | **Deferred end** |
| **PR-stub-account** | Optional accounts; decoder + job history | **Deferred end** |

---

## 23. Automated scene detection (mezzanine → scene catalog)

**Mode: aggressive** (locked) — prefer more draft scenes; ops trims false positives.

```
Mezzanine ingest (1080p24)
  → Pass 2b: PySceneDetect (low threshold) + FFmpeg scene filter
  → Draft scenes.json — full scene candidates across entire film
  → Ops catalog: tweak in/out, mark spoiler, decode_blurb, cast, characters
  → Publish to fan catalog
```

Partial scene set at first ingest is fine; re-run detect after mezzanine updates. Ops never uploads per-scene MP4s.

---

## 24. Trailer lane

Trailers share the movie pipe: `assets.trailers[]` with mezzanine timecodes (or separate `fan/trailers/mezzanine/` if trailer master differs). Quick Create **Scene** dropdown includes trailer rows; Custom tab **Movie** shows trailers + scenes + (post-decoder) full film.

---

## 25. Video source specs + generative adapters

### Mezzanine quality ladder (v1 → later)

| Tier | Resolution | FPS | When |
|------|------------|-----|------|
| **Streaming (v1)** | 1080p | **24** | PR-11 launch — canonical mezzanine |
| HD | 2K | 24 | Later — add HLS rung when needed |
| UHD / DCP | 4K | 24 | Later — theatrical-grade source |

**FPS policy:** source is **24 fps** (film native). Adapters often output 24 or 30 fps — normalize on ingest of adapter returns. Optional **30/60 fps upsample** via FFmpeg (`minterpolate` or `fps=30`) when platform requires (TikTok/Reels); apply only on derived outputs, not mezzanine master.

**24 fps compatibility:** Runway/Luma/Kling generally accept 24 fps input; export may be 24 or 30. Document per-adapter in capability matrix. Social platforms accept 24 fps; vertical platforms may prefer 30 — upsample at watermark step if needed.

### Processing split: offload vs AWS muscle

| Job type | Where | Why |
|----------|-------|-----|
| Mezzanine encode | Local workstation or **ECS Fargate** batch | Long-running; not Lambda |
| Scene detect | Fargate / ingest script | CPU-bound |
| Extract + watermark ≤60s | **Lambda or ECS** | We have the muscle; fast UX |
| Animated photo (Ken Burns) | Lambda FFmpeg | Lightweight |
| Short gen 3–8s | **Grok Imagine** (+ fallbacks) | Quality + offload |
| Long remix / full film | **Adapter async** + Step Functions | Never block request thread |

**Principle:** offload when it improves quality or avoids timeout; keep extract/watermark on AWS for latency.

### Gen adapter plane (6 providers)

Pattern mirrors `place/adapters.py` → `services/api/app/gen/adapters.py`

| ID | Provider | Best for | Audio retain? | Typical duration |
|----|----------|----------|---------------|----------------|
| `grok_imagine` | **Grok Imagine** | Short 3–8s clips, extensions | TBD — matrix | 3–8s |
| `runway` | Runway Gen-4 | Image→video, extend | Partial | 3–10s |
| `luma` | Luma Dream Machine | Cinematic still→video | Partial | 5–10s |
| `kling` | Kling | Longer scenes | Partial | 5–30s |
| `pika` | Pika | Stylized effects | Partial | 3–15s |
| `midjourney` | Midjourney | Stills / emerging video | No | Image-first |

`GEN_MODE=stub|live` · capabilities in `gen_adapter_capabilities.json` · UI disables “Retain Original Audio if Supported” when adapter lacks support.

**Full-film remix:** always async — `POST /fan/jobs` → `status: queued_external` → adapter webhook → `PUT fan-derived` → job `complete`.

### BYOK + user adapter hooks (principal’s existing accounts)

Ops stores per-adapter secrets in `maliburoad/gen/*` (Secrets Manager):

```
maliburoad/gen/grok_imagine_api_key
maliburoad/gen/runway_api_key
…
```

**Webhook callbacks:** each adapter registers `https://api.montgomerymarkland.com/gen/webhook/{adapter}` — verifies signature, resumes Step Function, attaches output to fan job.

**“Use my existing adapters” flow:**

1. Principal adds API keys in **ops/catalog.html → Integrations** (or `scripts/sync-gen-secrets.ps1`).
2. Job router picks `preferred_adapter` from style pack or user override.
3. Fallback chain: `grok_imagine` → `runway` → `luma` (configurable).
4. Callback normalizes fps/watermark on return regardless of provider.

Future: fan-facing adapter picker (advanced) — v2; v1 is ops-configured routing.

---

## 26. Future-proofing notes

- **Job graph:** `fan_job` records `output_mode`, `audio_mode`, `gen_adapter`, `external_job_id` for replay/debug.
- **Cost guard:** per-IP limits stricter for `long_remix`; Turnstile on external gen (PR-10f).
- **Catalog versioning:** `catalog.json` version field; ingest never deletes, only deprecates assets.
- **Mezzanine versions:** `fan/film/mezzanine/v2021/` when master changes.
- **Account stub:** decoder cookie migrates to `user_id` without re-ritual.

---

## 27. Decision log (resolved)

| # | Question | Resolution | Date |
|---|----------|------------|------|
| 1 | Spoiler scenes in Quick preset dropdown? | **No** — spoiler-free only; spoilers in Custom gallery after Decoder | 2026-06-14 |
| 2 | Imagine provider? | **Grok Imagine** — sixth adapter alongside Runway/Luma/Kling/Pika/Midjourney | 2026-06-14 |
| 3 | Scene detect threshold? | **Aggressive** — more drafts, ops trims | 2026-06-14 |
| 4 | Mezzanine quality v1? | **1080p 24fps**; 2K/4K later | 2026-06-14 |
| 5 | Decoder dwell time? | **60s** + scroll + checklist (A/B 45 later) | 2026-06-14 |
| 6 | Audio retain label? | **“Retain Original Audio if Supported”** | 2026-06-14 |

---

## 28. References

- PR-10 spec: `docs/superpowers/specs/2026-06-14-fan-generative-share-design.md`
- PR-11 plan: `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md`
- Roadmap status: `infra/LATEST-STATUS.json`
- Upload script: `scripts/upload-creative.ps1`
- Studio UI: `hub/studio.html`, `hub/js/studio.js`
- Fan worker: `services/api/app/fan/worker.py`
- Placement adapter pattern: `services/api/app/place/adapters.py`