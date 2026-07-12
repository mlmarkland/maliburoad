---
name: maliburoad
description: Bootstrap and continue work on Malibu Road — first Makato tenant dogfood (film vertical). Hub/studio, mezzanine, AVN perception stress-test, catalog identity. Use when resuming maliburoad sessions or /maliburoad-bootstrap. Product is Makato (harness); Malibu is tenant. NEVER load rinx-pac skill or touch C:\dev\rinx for film work.
---

# Malibu Road — Makato tenant dogfood (film)

**Product:** Makato (AI C-Suite). **This repo:** tenant spoke `malibu_road` / stress-test for **AVN** (Audio·Visual·Narrative) perception.  
**Not** the product root — invent contracts in harness + elevate from dogfood.

## Cardinal rules (binding)

1. **Beat the NLE or scrap it**
2. **End goal** — Agentic + generative **new versions of any movie**
3. **Agency** — **96%** now · **99%** final
4. **AVN replaces the NLE** (go-forward; Malibu = first tenant)
5. **Full AVN learning** — swarm uses **audio + visual + narrative**, not voice bank alone
6. **AVN Desk = Makato umbrella** multi-tenant

Full text: `docs/CARDINAL-RULES.md`

## Session bootstrap (run first)

1. Read `C:\dev\maliburoad\docs\CONTEXT-PORT.md` (product hierarchy + cascade pointer)
2. Read `C:\dev\maliburoad\AGENTS.md`
3. Read AVN design: `docs/superpowers/specs/2026-07-11-makato-agentic-perception-plane-design.md`
4. Read cascade plan (apex): `C:\dev\markland-makato-harness\docs\superpowers\plans\2026-07-11-makato-cascading-implementation-plan.md`
5. Read `docs/sessions/LATEST-SESSION.json`
6. Optional film marketing: conversion phase specs (Phase C — **GSC/marketing low priority**)

Report briefly: branch, last commit, AVN pointers (transcript/bindings/scene-tag), live URLs. Default next = suite fusion (Galaxy/EPS), not GSC.

## Isolation

- **Harness / Operator / EPS / Galaxy** → `C:\dev\markland-makato-harness` + `/makato-harness-bootstrap`
- **Do not** open, edit, or deploy `C:\dev\rinx` from Malibu film sessions
- AWS: green `371397508650` · blue `100002491542` · `us-east-1` · prefix `maliburoad-*`
- Full throttle: `/full-throttle` · green: `pwsh scripts/deploy-aws-green.ps1`

## Live surfaces

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Fan Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| AVN Desk (Makato; tenant dogfood host) | https://ops.montgomerymarkland.com/avn.html |
| Legacy catalog | https://ops.montgomerymarkland.com/catalog.html |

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
- **Research before redeploy** — no blind SageMaker/Lambda/image loops; docs + logs + in-repo use cases first (`.grok/skills/research-before-redeploy/SKILL.md`)

## Recover crashed session

- Bootstrap: `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`
- Pointer: `docs/sessions/LATEST-SESSION.json`
- Latest summary: `docs/sessions/2026-06-21-conversion-wave1-overnight.md`
- Grok transcript: `grokTranscript` field in LATEST-SESSION.json (local)