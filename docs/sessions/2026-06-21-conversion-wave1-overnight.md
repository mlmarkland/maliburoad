# Conversion wave 1 — overnight implementation

**Date:** 2026-06-21 (overnight)  
**Branch:** `night/conversion-wave1`  
**PR:** https://github.com/mlmarkland/maliburoad/pull/4 (ready for review, CI green)  
**Commits:** `cceaa72` (session-expansion doc on master) · `cd2bc49` (wave-1 implementation) · `b6ff7a3` (session pointer)

## Shipped to green prod

| Surface | Deploy script | Status |
|---------|---------------|--------|
| API Lambda | `deploy-api-green.ps1` (×2; first hit ResourceConflict) | Live — `resolved_prompt` verified |
| Hub | `deploy-hub-green.ps1` | Live — Advanced prompt preview UI |
| Ops catalog | `deploy-ops-green.ps1` | Live — hero SEO fields panel |

## PR scope delivered

- **PR-2** — `_sort_scenes()` hero ordering; browse hero badges
- **PR-6a-prep** — paginated Dynamo IP scan in `rate_limit.py`
- **PR-1** — Ops hero `marketing_blurb`, `seo_slug`, `seo_published`; `hero_summary()` extended; slug sync on title/review
- **PR-5** — `resolved_prompt` / `prompt_source` on `POST /fan/jobs/plan`; `#advanced-prompt-preview` in Studio

## Test matrix

| Suite | Result |
|-------|--------|
| pytest | **274** pass (+9) |
| `npm run test:studio-mobile` | **14** pass |
| `npm run test:studio-deep` | **7** pass |
| GitHub Actions PR #4 | **success** |
| Prod plan API | `resolved_prompt` + `prompt_source` OK |

## Not done (by design)

- No merge to `master` yet — PR #4 open, ready for review
- No `seo_published=true` on any hero
- No PR-3 SEO landers / sitemap expansion
- No public outreach

## Blocked on Montgomery

1. **PR-0** — set 3 director act timecodes (`acts_mode: director_cuts`)
2. **Hero curation** — 31/32 heroes still `needs_review: true`; titles + marketing blurbs
3. **SEO publish** — toggle `seo_published` only after review + blurb (ops panel ready)
4. **GSC** — manual sitemap submit after PR-3

## Next after merge

Merge PR #4 → **PR-0** director cuts → Montgomery hero curation → **PR-3** SEO landers → **PR-9** scorecard funnel fields