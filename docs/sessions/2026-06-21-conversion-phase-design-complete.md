# Conversion phase design + desktop deep QA — session complete

| Field | Value |
|-------|-------|
| **Date** | 2026-06-21 |
| **Branch** | `master` |
| **Head** | `994ba8c` (pre-docs) → this commit |
| **Session** | `019ee773-3aba-77b3-a082-313797bd14d1` |

---

## Shipped this session

| Item | Artifact |
|------|----------|
| Desktop deep QA | `npm run test:studio-deep` — 7 checks (trim preview, style-pack, timeline) |
| Trim preview retry | `hub/js/studio.js` — reload on error state (`994ba8c`, hub deployed) |
| Conversion phase design | `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` (rev 4) |
| Code review | `docs/superpowers/reviews/2026-06-21-malibu-road-conversion-phase-code-review.md` |

---

## Design authority (rev 4)

**Bundle:** Hero curation → SEO landers → prompt visibility → remix history → full-film MVP → scorecard → swarm hero assets.

**Start PRs:** `PR-0` (director cuts) · `PR-1` + `PR-2` (parallel hero Ops + browse sort)

**Catalog baseline:** 32 heroes · 1 reviewed · 886 scenes · `acts_mode: placeholder_thirds`

**Merge order:**

```
PR-0 → PR-1 + PR-2 → PR-3 + PR-4 → hub deploy
     → PR-6a-prep → PR-5 + PR-6a + PR-9 → PR-7 → PR-8 → PR-10a/b/c → PR-11 → PR-12 → PR-13
```

---

## Code review highlights (grok-review-7f138f76)

- Swarm catalog key: `fan/catalog.json` (not `config/`)
- `hero_summary()` must expose `marketing_blurb` for Ops hero tab
- History scan: use `fan_gallery.py` paginated pattern, not `rate_limit.py`
- New **PR-6a-prep**: Dynamo scan hardening + optional preview-clip rate store

---

## CI / smoke

| Suite | Count |
|-------|-------|
| api pytest | 265 |
| hub-mobile smoke | 14 |
| hub-mobile deep | 21 |
| studio desktop deep | 7 |

---

## Next

1. Montgomery hero review (target 16/32 for live facets)
2. Implement **PR-0** + **PR-1** per design PR Plan
3. `/execute-plan` optional for parallel PR stack