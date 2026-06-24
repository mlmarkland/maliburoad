---
name: maliburoad
description: Bootstrap and continue work on Malibu Road Swarm Platform — agentic film marketing for montgomerymarkland.com. Use when resuming Malibu Road sessions, hub/command center, fan studio, mezzanine pipeline, AWS swarm, Tubi/Amazon conversion scorecard, or any task in C:\dev\maliburoad. Triggers Malibu Road, maliburoad, montgomerymarkland.com, swarm marketing, Tubi Amazon conversion, PR-11, fan catalog, mezzanine. Use when the user runs /maliburoad-bootstrap. NEVER load rinx-pac skill or touch C:\dev\rinx.
---

# Malibu Road Swarm Platform

## Session bootstrap (run first)

1. Read `C:\dev\maliburoad\AGENTS.md`
2. Read `C:\dev\maliburoad\docs\CONTEXT-PORT.md`
3. Read `C:\dev\maliburoad\docs\sessions\LATEST-SESSION.json`
4. Read `C:\dev\maliburoad\docs\superpowers\specs\2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`
5. Read `C:\dev\maliburoad\docs\superpowers\specs\2026-06-21-malibu-road-conversion-phase-design.md` (conversion phase PR plan)
6. If resuming interrupted work: `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md` + `summaryFile` in LATEST-SESSION.json

Report briefly: branch, last commit, `nextStep`, live URLs. Default roadmap = dual-track fan-weighted (persona D).

## Isolation

- **Harness / corporate deploy** → open `C:\dev\markland-makato-harness` + `/makato-harness-bootstrap` (never deploy harness/terraform from maliburoad). Maliburoad is Phase C film only for corporate programs.
- **Do not** open, edit, or deploy `C:\dev\rinx`
- AWS prefix: `maliburoad-*` · prod green `371397508650` · blue `100002491542` · `us-east-1`
- Full throttle: `/full-throttle` · deploy green: `pwsh scripts/deploy-aws-green.ps1`

## Live surfaces

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Fan Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| Ops catalog | https://ops.montgomerymarkland.com/catalog.html |

## Roadmap (UX Reevaluation 1 — 2026-06-15)

**Authority:** `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`

| Track | Status | Next |
|-------|--------|------|
| **Done** | Fan track, Guided Remix, Grok Advanced v1 + unification, Phase A complete | Green `371397508650` live |
| **Fan (P0)** | **Complete** | Download · Watch CTA · Quick simplify · PR-10d · no-watermark |
| **Ops thin** | **Live** | Hero **32** auto-stub (1 reviewed) · facet stubs · Enrichment 886 queue |
| **Eng** | **CI green** | master 265 pytest · PR #4 274 pytest · hub-mobile 14/21 · desktop deep 7 |
| **Wave 1** | **Deployed green** | PR-2 sort · PR-1 hero SEO · PR-5 prompt · PR-6a-prep · [PR #4](https://github.com/mlmarkland/maliburoad/pull/4) ready |
| **Char refs** | **Planned** | `2026-06-21-character-reference-factory` spec+plan · PR-CR-0..4 after PR #4 merge |
| **Next** | Merge PR #4 → PR-0 → hero curation → PR-3 → PR-CR-0 |
| **Defer** | — | PR-11h v2 · advanced studio · blue teardown (HITL) · CI grok-live scheduled |

**Branch:** `master`  
**Bootstrap:** `/maliburoad-bootstrap`

## Key commands

```powershell
cd C:\dev\maliburoad
git checkout master
npm run test:studio-mobile
npm run test:studio-mobile-deep
npm run test:api
node scripts/test-grok-live-checklist.mjs
node scripts/test-studio-deep.mjs
node scripts/test-studio-browse.mjs
npm run build:hub
pwsh scripts/deploy-hub-green.ps1
pwsh scripts/deploy-aws-green.ps1
gh run list --limit 3
```

## Conversion + guardrails

- Scorecard default: **60% Tubi / 40% Amazon**
- HITL before public outreach
- Full-bundle deploy only
- Never commit lambda boto3 pip debris

## Recover crashed session

- Bootstrap: `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`
- Pointer: `docs/sessions/LATEST-SESSION.json`
- Latest summary: `docs/sessions/2026-06-21-conversion-wave1-overnight.md`
- Grok transcript: `grokTranscript` field in LATEST-SESSION.json (local)