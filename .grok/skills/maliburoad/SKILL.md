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
5. If resuming interrupted work: `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md` + `summaryFile` in LATEST-SESSION.json

Report briefly: branch, last commit, `nextStep`, live URLs. Default roadmap = dual-track fan-weighted (persona D).

## Isolation

- **Do not** open, edit, or deploy `C:\dev\rinx`
- AWS prefix: `maliburoad-*` only · account `100002491542` · `us-east-1`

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
| **Done** | PR-11c API, PR-11d studio, PR-11e browse, PR-11g decoder, PR-11h v1, stability | `8101fea` live |
| **Fan (P0)** | — | PR-11d2 Download · PR-11j Watch CTA · Quick simplify |
| **Ops thin** | partial catalog.html | PR-11f-acts · PR-11f-hero 30–50 scenes |
| **Defer** | — | Full 886 ops editor · PR-11h v2 · facet chips before enrichment |

**Branch:** `pr-11-fan-catalog-design`

## Key commands

```powershell
cd C:\dev\maliburoad
git checkout pr-11-fan-catalog-design
node scripts/test-studio-deep.mjs
node scripts/test-studio-browse.mjs
pwsh scripts/deploy-aws.ps1
cd services/api && python -m pytest tests/test_fan.py tests/test_gen_live.py -q
```

## Conversion + guardrails

- Scorecard default: **60% Tubi / 40% Amazon**
- HITL before public outreach
- Full-bundle deploy only
- Never commit lambda boto3 pip debris

## Recover crashed session

- Bootstrap: `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`
- Pointer: `docs/sessions/LATEST-SESSION.json`
- Grok transcript: `grokTranscript` field in LATEST-SESSION.json (local)