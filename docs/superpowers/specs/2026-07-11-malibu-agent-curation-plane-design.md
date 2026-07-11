# Malibu Agent Curation Plane (96% agent)

**Date:** 2026-07-11  
**Status:** Approved — Principal  
**Decision D:** Anything may autopublish (no pre-publish HITL)  
**Repo:** `C:\dev\maliburoad`

---

## Goal

Agents produce and **autopublish** scene chop/rank, SEO, enrichment, character ID, and character reference cards (source + virtual). Human role is post-hoc monitor/kill-switch/rollback — not field-by-field approval.

**Success bar:** ≥96% of catalog field writes agent-authored over 7d; Principal actions ≤ kill-switch / batch rollback.

## Non-goals

- Perfect film scholarship  
- Manual Ops as primary path  
- RINX coupling  
- 95-min full-film marketing claim  

## Architecture

```
Mezzanine/catalog → Agent curation run (scripts + optional SFN)
  → Chop/rank · Caption/SEO · Enrich · Character ID · Ref cards
  → Merge fan/catalog.json
  → s3://maliburoad-creatives-source-*/fan/catalog.json
  → hub build + CF (optional per run)
  → scorecard by_scene feedback → next run
```

**Kill-switch:** `AGENT_CURATION_AUTOPUBLISH=0` (env or `infra/green/AGENT-CURATION-FLAGS.json`) freezes publisher writes.

## Autopublish policy (D)

| Action | Default |
|--------|---------|
| `needs_review=false` | Agent may when confidence ≥ T |
| `seo_published=true` | Agent may with blurb+slug |
| Character cards | Autopublish |
| Catalog delete | Never; S3 version only |

## PR slices

| PR | Deliverable |
|----|-------------|
| AC-0 | Orchestrator, flags, dual-write publisher, status JSON |
| AC-1 | Caption/SEO agent over heroes (titles, blurbs, SEO) |
| AC-2 | Chop/rank + non-timecode titles |
| AC-3 | Character ID + ref cards (source + virtual hooks) |
| AC-4 | Scorecard-driven re-enrich loop |

## Existing leverage

- `hero.py`, character_ref_*, mezzanine, scorecard funnel, hub landers, PlaceWorkflow  
- Creatives SSOT: `maliburoad-creatives-source-371397508650/fan/catalog.json`

## Rollback

S3 object versioning on creatives-source + hub static; re-publish prior catalog key version; set kill-switch.

---

*Approved Principal 2026-07-11 — implement AC-0…*
