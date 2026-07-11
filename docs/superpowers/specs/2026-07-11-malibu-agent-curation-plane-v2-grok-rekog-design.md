# Agent Curation v2 — Grok 4.5 + Rekognition + Nightly SFN

**Date:** 2026-07-11  
**Status:** Live (Principal: full autopublish + Grok 4.5)  
**Parent:** `2026-07-11-malibu-agent-curation-plane-design.md`

## Rekognition setup

**You do not need to open the console.** Rekognition DetectFaces is on-demand; no training, no project.  
IAM is applied via `scripts/patch-lambda-agent-curation-iam.ps1` on `maliburoad-lambda-role`:
- `rekognition:DetectFaces`
- `s3:GetObject` / `PutObject` on creatives thumbs + character virtual refs
- SM read for `maliburoad-imagine*` + `maliburoad/gen/agent_curation*`

Agent uses **AWS Rekognition** for face pixels + **Collection** `maliburoad-hero-faces` for cross-scene match; **Grok 4.5** (xAI) for naming, bios, blurbs, titles.  
Design decision: `2026-07-11-face-id-tooling-rekognition-design.md` — Rekognition is the best tool for this stack.

## Secrets

| Secret | Purpose | Status |
|--------|---------|--------|
| `maliburoad-imagine` | xAI API key for Grok Imagine + chat | exists (source) |
| `maliburoad/gen/agent_curation` | Same key JSON for curation isolation | created green `371397508650` via `ensure-agent-curation-secret.ps1` |

Default model: `grok-4` (+ fallbacks) via `https://api.x.ai/v1/responses` (chat completions fallback). Override: `AGENT_CURATION_GROK_MODEL`.

## Components

| # | Component | Code / ops |
|---|-----------|------------|
| 1 | Grok caption agent | `caption_seo.py` + `xai_client.py` |
| 2 | Rekognition mining | `rekognition_faces.py` → AC-3 |
| 3 | Grok character resolve | `characters.py` |
| 4 | Virtual refs (Imagine) | `characters._try_virtual_ref` |
| 5 | Scorecard loop | `scorecard_loop.py` (AC-4, runs first) |
| 6 | EventBridge nightly | `maliburoad-agent-curation-nightly` → `cron(0 10 * * ? *)` → Lambda `agent_curation_run` |
| 7 | GSC helper | desktop `Malibu-GSC-Submit-Checklist` + `gsc-submit-checklist.ps1` |

## Desktop shortcuts

| Shortcut | Action |
|----------|--------|
| `Malibu-Agent-Curation-Run` | `run-agent-curation.py` + `deploy-hub-green.ps1` |
| `Malibu-Agent-Curation-KILL-SWITCH` | sets `autopublish:false` + `AGENT_CURATION_AUTOPUBLISH=0` |
| `Malibu-GSC-Submit-Checklist` | manual GSC submit for ~40 landers |

## Kill-switch

`AGENT_CURATION_AUTOPUBLISH=0` / desktop kill-switch → `infra/green/AGENT-CURATION-FLAGS.json` `autopublish: false`, `publish_s3: false`.
