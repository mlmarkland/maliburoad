# Fan Catalog Ingest + Dual Studio Workflows — Implementation Plan (PR-11)

**Design:** `docs/superpowers/specs/2026-06-14-fan-catalog-ingest-studio-workflows-design.md`  
**Status:** Approved 2026-06-14 — locked decisions in spec §Locked decisions  
**UX sequencing (2026-06-15):** `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md` — dual-track, fan-weighted default (persona D)

---

## Canonical roadmap snapshot

| Phase | PRs |
|-------|-----|
| Done | PR-1–4, PR-9, PR-10, PR-11a–d, PR-11e browse, PR-11g, PR-11h v1, PR-11i mezzanine |
| **Next (fan track)** | **PR-11d2** Download → **PR-11j** Watch CTA → Quick simplify → PR-10d FFmpeg |
| **Next (ops thin)** | **PR-11f-acts** → **PR-11f-hero** (30–50 scenes) → PR-11e-browse-c facets |
| Deferred | Full PR-11f 886 review UI, PR-11h v2 Pika/FPS, PR-11-advanced-studio uploads |
| Deferred end | PR-5 (caption lane), PR-stub-account |

---

## Task DAG

```
PR-11a (mezzanine 1080p24 HLS ingest + catalog schema)
  └─► PR-11b (aggressive scene detect + stills/onesheets ingest)
        └─► PR-11c (catalog API + presets + audio_mode retain_if_supported)
              ├─► PR-11d (studio Quick/Custom + output modes)
              ├─► PR-11e (thumbs + timeline slice UI)
              ├─► PR-11f (ops/catalog.html — pins, metadata, integrations BYOK)
              └─► PR-11g (Decoder UX — 60s + checklist + cookie + toast)
                    └─► PR-11h (gen adapters: grok_imagine + 5 + webhooks)
                          └─► PR-10d (FFmpeg extract worker on mezzanine)
```

---

## PR-11a — Mezzanine ingest

**Source rules:** 1080p · 24 fps · HLS (`fan/film/mezzanine/`). No 2K/4K until later rung add.

**Files:**
- `scripts/ingest-fan-catalog.ps1` — images + mezzanine trigger
- `scripts/build-mezzanine.ps1` — FFmpeg HLS encode (local or Fargate)
- `services/api/data/fan-catalog.schema.json`
- `fan-ingest/README.md`

**No pre-slice MP4s** — scenes are timecode-only.

---

## PR-11b — Aggressive scene detect

- PySceneDetect low threshold on mezzanine
- Draft `fan/film/scenes.json` — full film coverage over time
- Ops trims false positives in catalog UI

---

## PR-11c — Catalog API

**Endpoints:** `GET /fan/catalog`, `/fan/presets`, `/fan/assets`, `POST /fan/jobs`

**Job fields:** `preset_id` | custom workflow · `output_mode` · `audio_mode: retain_if_supported|generate` · `gen_adapter`

---

## PR-11d — Studio UI

- Quick: 3 lanes + Random + style pack + output mode
- Custom: tabs + gallery (9/page) + carousel mobile
- Quick scene dropdown: **7 non-spoiler only**
- Audio checkbox: **Retain Original Audio if Supported**

### PR-11d2 — Native download button (P0 — UX Reevaluation 1)

**Logged:** 2026-06-14 — promoted to **next fan slice** by UX Reevaluation 1 (2026-06-15).

**Problem:** Studio has no labeled Download control. Users save via right-click on `<video>` or the **Share…** Web Share path (`hub/js/share-sheet.js`), which fetches a presigned S3 `preview_url` into memory and does not trigger the familiar OS/browser **Save as** dialog. Share also hard-codes filename `malibu-road-fan.png` even for MP4 output.

**Target UX:** Explicit **Download** button in the preview share sheet → standard browser download (user sees default Downloads folder / save picker they expect everywhere else).

**Implementation sketch:**

- Add **Download** to `renderShareButtons()` in `hub/js/share-sheet.js` (beside Share… / Copy link).
- `fetch(previewUrl)` → blob (required: cross-origin S3 ignores bare `<a download href>`).
- `URL.createObjectURL(blob)` → programmatic `<a download="malibu-road-{jobId}.{mp4|png}">` click → revoke object URL.
- Extension from `job.output_type` or URL (`.mp4` / `.png` / `.webp`).
- Track `fan_download_click` via existing `/fan/events` pattern.
- Optional: show brief status (“Downloading…”) on large generative videos.

**Files:** `hub/js/share-sheet.js`, `hub/js/studio.js` (pass `jobId`, `output_type` into share sheet), `hub/css/studio.css` if needed.

**Depends on:** nothing — can ship as small polish before or alongside PR-11e.

### PR-11-advanced-studio — Uploads + reference chaining (backlog)

**Logged:** 2026-06-14 — Grok Imagine parameter review + user request.

**Scope:**

- **Reference image upload** — Studio file picker → S3 staging → Grok `reference_images` on `/videos/generations` (reference-to-video mode). Prompt uses `<IMAGE_1>` tokens per xAI docs.
- **Video upload** — User-supplied source MP4 for edit/extend (alternative to mezzanine slice).
- **Use last generation** — Buttons on preview share sheet: “Use as reference image” / “Use as edit source” from completed `preview_url` (presigned fan-derived output).
- **Expandable style prompts** — `services/api/data/gen_style_prompts.json` (add keys freely); optional ops UI to edit style → prompt fragments.

**Not in scope (clarified):** `style_id` is **not** a native Grok API field — it is woven into the `prompt` string for all Grok modes (generations, edits, extensions). `aspect_ratio` / `resolution` apply only to `/videos/generations` (Animated); long remix edit/extend inherit mezzanine slice geometry.

**Depends on:** PR-11d-follow-up download (helpful for local re-upload fallback).

### PR-11h-gc — External gen poll timeouts (implemented)

`app/gen/gc.py` sets `external_timeout_sec` / `external_deadline_at` when a job enters `queued_external`. Timeout scales by:

| Factor | Effect |
|--------|--------|
| Ingest | `still` (7m) < `scene` (12m) < `film` (30m) base |
| Output mode | `long_remix` 2× multiplier + per-extension hop bonus |
| Slice `duration_sec` | +4s timeout per second of trim (cap 15m) |
| Prompt length | +1s per 2 chars (cap 4m) via `build_prompt()` |
| Cap | 5m min · 2h max — then `fail_external_job_gc()` stops polling (chains cleared) |

Studio reads `external_deadline_at` and stops client polling when expired.

### PR-11e-preview-aspect — Live preview frame matches aspect ratio (done)

**Shipped:** 2026-06-15 — preview panel follows aspect dropdown.

**Problem:** `#preview-frame` is hard-coded `aspect-ratio: 1` in `hub/css/studio.css`. Changing Quick/Custom aspect dropdown does not reshape the preview/playback window — Cinemascope jobs still preview in a square.

**Target UX:** Selected aspect (2.39:1, 9:16, 16:9, etc.) drives preview panel `aspect-ratio` + `object-fit: contain` before and after generation. Consider moving aspect control nearer preview column in layout rearrange.

**Files:** `hub/css/studio.css`, `hub/js/studio.js` (`syncPreviewAspect()` on aspect/model change), optional `hub/studio.html` layout.

### PR-11e-failure-toast — Graceful timeout / complexity failures (done)

**Shipped:** 2026-06-15 — prominent dismissible failure modal + hints.

**Problem:** GC and adapter failures only update the small `#quick-status` / `#custom-status` line. Timeouts (“too complex”, slice too long, prompt too rich) are easy to miss.

**Target UX:** Prominent dismissible banner or modal (reuse/extend `#decoder-toast` pattern): title, human reason, actionable hints (shorter slice, simpler prompt, try 480p, pick still vs film). Trigger on `status: failed` and client-side deadline expiry.

**Files:** `hub/studio.html`, `hub/css/studio.css`, `hub/js/studio.js`, optionally map `error.code` from Grok into friendlier copy in API `message`.

### PR-11e-scene-browse — Mezzanine slice discovery (done)

**Shipped:** 2026-06-15 — see `docs/superpowers/specs/2026-06-15-studio-scene-browse-design.md` and commit `b002a80`.

**Was backlog:**

**Logged:** 2026-06-14 — future PR; 886 scenes ≈ 99 gallery pages at 9/page.

**Problem:** Custom Movie tab is paginated arrows only — no search, sort, or content-type filters.

**Target UX (minimum):**

- Text search (title, characters, decode_blurb from catalog metadata)
- Sort: `created_at`, duration, pinned, spoiler-safe first
- Filters: non-spoiler default, duration band, pinned/featured, optional character/tag (when ops metadata filled)
- Jump-to-page or virtualized scroll instead of linear arrow paging

**Depends on:** PR-11f ops metadata richness; may share API query params on `GET /fan/catalog` or client-side filter of loaded catalog.

---

## PR-11f — Ops catalog + BYOK

**UX Reevaluation 1:** Ship thin slices first — **PR-11f-acts** (3 act TCs) and **PR-11f-hero** (30–50 scenes). Defer full 886 review UI, split/merge, bulk enrichment.

- `ops/catalog.html` — pins, spoiler, metadata (characters, cast, director, decode_blurb, timecodes)
- **Integrations** tab — API keys for 6 gen adapters
- `scripts/sync-gen-secrets.ps1`

---

## PR-11g — Decoder

- `decode.html` — checklist, 60s dwell, theory-wall IO, unlock button
- Cookie `maliburoad_decoder=1` + localStorage
- Studio toast: **Spoilers Unlocked!**

---

## PR-11h — Gen adapters

| Adapter | Webhook | Audio retain |
|---------|---------|--------------|
| grok_imagine | `/gen/webhook/grok_imagine` | matrix TBD |
| runway | `/gen/webhook/runway` | partial |
| luma | `/gen/webhook/luma` | partial |
| kling | `/gen/webhook/kling` | partial |
| pika | `/gen/webhook/pika` | partial |
| midjourney | `/gen/webhook/midjourney` | no |

`gen_adapter_capabilities.json` drives UI + routing fallback chain.

**Offload:** gen/remix async; FFmpeg extract stays on AWS.

**FPS:** normalize adapter output; optional 30/60 upsample on derived export.

---

## Verification

- [ ] Mezzanine 1080p24 HLS in S3; ffprobe confirms
- [ ] Aggressive detect produces draft scenes; ops can trim
- [ ] Quick Create uses earliest `created_at` default per lane
- [ ] Random resolves and logs real asset id
- [ ] Decoder cookie persists across browser restart
- [ ] Spoiler scenes excluded from Quick preset dropdown
- [ ] `retain_if_supported` disables gracefully when adapter cannot retain
- [ ] Grok Imagine webhook completes job → watermarked fan-derived

---

## Deferred (roadmap end)

- **PR-11f-full** — bulk 886 review, split/merge, LLM enrichment dashboard
- **PR-11h v2** — Pika live, Midjourney video, FPS normalize
- **PR-11-advanced-studio** — upload reference, use-last-generation
- **PR-5** — AI caption translation lane
- **PR-stub-account** — optional accounts linking decoder + jobs
- **2K/4K mezzanine rungs** — when cool