# Google Search Console — Hero SEO Handoff (PR-13)

**Status:** Ready after hub deploy with `seo_published` heroes  
**Canonical property:** `https://www.montgomerymarkland.com`  
**Sitemap URL:** `https://www.montgomerymarkland.com/sitemap.xml`  
**Design reference:** `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` §2

---

## Prerequisites (Montgomery HITL)

1. **Hero curation** — Review heroes in Ops › Hero scenes; set `marketing_blurb` where possible.
2. **SEO publish** — Toggle **Publish to SEO** only when:
   - `needs_review: false`
   - `marketing_blurb` present (recommended)
   - `is_spoiler: false`
3. **Catalog publish** — Save hero patches (writes `hub/data/fan-catalog.json` mirror via `publish_catalog()`).
4. **Hub deploy gate** (green `371397508650`):

   ```powershell
   pwsh scripts/deploy-hub-green.ps1
   ```

   Chain: `fetch-hero-thumbs` → `build:hub` → `verify:seo` → S3 sync → CloudFront invalidation.

5. **Verify locally before deploy** (no AWS creds OK — skips thumb fetch):

   ```bash
   npm run build:hub
   npm run verify:seo
   ```

---

## Sitemap URL inventory

### Static hub pages (always present)

| URL | Priority |
|-----|----------|
| `https://www.montgomerymarkland.com/` | 1.0 |
| `https://www.montgomerymarkland.com/watch.html` | 0.9 |
| `https://www.montgomerymarkland.com/decode.html` | 0.8 |
| `https://www.montgomerymarkland.com/studio.html` | 0.8 |
| `https://www.montgomerymarkland.com/review.html` | 0.7 |
| `https://www.montgomerymarkland.com/about.html` | 0.6 |
| `https://www.montgomerymarkland.com/like/mulholland-drive.html` | 0.85 |
| `https://www.montgomerymarkland.com/like/fear-and-loathing.html` | 0.85 |
| `https://www.montgomerymarkland.com/privacy.html` | 0.3 |
| `https://www.montgomerymarkland.com/terms.html` | 0.3 |

### Hero scene landers (dynamic — `ops.seo_published` only)

Pattern: `https://www.montgomerymarkland.com/scene/{seo_slug}.html`

**Build-time source:** `GET /fan/catalog/hero-pages` or `hub/data/fan-catalog.json` filtered by:

- `ops.seo_published === true`
- `ops.needs_review === false`
- `is_spoiler === false`
- `ops.seo_slug` set

**Not in sitemap:** `/studio.html?scene={id}` (deep link / CTA only).

**Ceiling:** 10 hub + ≤32 hero = **≤42 URLs**.

---

## GSC submission checklist (manual HITL — no API automation)

- [ ] Confirm property `www.montgomerymarkland.com` verified in Search Console
- [ ] Fetch `https://www.montgomerymarkland.com/sitemap.xml` — expect hub URLs + hero `/scene/*.html` when published
- [ ] Submit sitemap: **Sitemaps → Add new sitemap** → `sitemap.xml`
- [ ] Request indexing for 2–3 priority hero landers (optional spot-check)
- [ ] After 7 days: check **Coverage** — target ≥16 indexed hero URLs within 30 days (50% of 32 heroes SEO-published)
- [ ] Monitor `fan_scene_lander_visit` in Ops scorecard (Hero SEO card)

---

## Rollback

1. Ops: set `seo_published: false` on affected heroes → Save & publish
2. `npm run build:hub` → `deploy-hub-green.ps1`
3. GSC: removed URLs drop from sitemap on next crawl (no automatic removal API)

---

## API verification

```bash
curl -s https://api.montgomerymarkland.com/fan/catalog/hero-pages | jq '.count, .pages[].path'
```

Expected: `count` matches number of `seo_published` heroes in prod catalog.

---

*PR-13 — docs only. No automated GSC submission.*