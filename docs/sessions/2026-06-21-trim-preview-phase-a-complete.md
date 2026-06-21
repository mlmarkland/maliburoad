# Session — Trim preview + Phase A polish (2026-06-21)

| Field | Value |
|-------|-------|
| **Branch** | `master` |
| **Head** | `d4d239f` |
| **Green prod** | `371397508650` |
| **Prior pointer** | `docs/sessions/2026-06-21-master-merge-ci-mobile-grok.md` |

---

## Shipped

### PR-studio-trim-preview (a · b · c)

| PR | Commit | What |
|----|--------|------|
| **a** API | `43c9dce` | `GET /fan/assets/{id}/preview-clip` — SHA-256 S3 cache, FFmpeg low-res extract, 60/hr rate limit, 10 pytest |
| **a fix** | `6cbb217` | Route generation through `maliburoad-fan-extract` Lambda (API has no FFmpeg); reject cache objects &lt; 2KB |
| **b** Hub | `1ba3514` | `#timeline-preview` video, debounced fetch on trim settle, loading/error states |
| **c** Mobile | `d4d239f` | Trim-step preview trigger, mobile layout/hint, deep test waits for playable src (21 checks) |

**Endpoint:** `GET /api.montgomerymarkland.com/fan/assets/{asset_id}/preview-clip?start_tc=&end_tc=`

**Cache:** `fan/preview-cache/{sha256[:32]}.mp4` on `maliburoad-fan-derived-371397508650`

### Phase A (also this week)

| PR | Commit | What |
|----|--------|------|
| `PR-studio-rate-ux` | `7a32e4d` | `GET /fan/rate-limit` + studio quota meter |
| `PR-studio-grok-stepper` | `72e74a6` | `POST /fan/jobs/plan` pre-flight chip + in-job Grok phases |

---

## Verification

| Check | Result |
|-------|--------|
| `pytest` (api) | **265** passed (incl. `test_preview_clip.py`) |
| `npm run test:studio-mobile` | **14** passed |
| `npm run test:studio-mobile-deep` | **21** passed (trim preview loaded on trim step) |
| Prod preview smoke | `scene-002` 00:00:06–00:00:11 → ~216KB MP4, cache hit |

**Deploy:** `deploy-api-green.ps1`, `deploy-fan-extract-lambda-only.ps1`, `deploy-hub-green.ps1`

---

## Phase A status (Guided Remix persona spec §5)

| ID | Deliverable | Status |
|----|-------------|--------|
| A1 | Mezzanine trim scrubber | **Done** |
| A2 | Grok stepper + pre-flight | **Done** |
| A3 | Rate-limit meter | **Done** |
| A4 | Prompt + length UX pass | **Next** |
| A5 | Sample prompt chips | Pending |

---

## Next

1. **Ops (canonical):** hero curation → facet enrichment → GSC sitemap
2. **Fan eng:** `PR-studio-prompt-visibility` (Phase A4)
3. **Later:** `PR-studio-remix-history` (Phase B)

---

## Resume

```
/maliburoad-bootstrap
Continue Malibu Road — hero curation → GSC sitemap
```