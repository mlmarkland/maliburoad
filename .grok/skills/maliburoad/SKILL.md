---
name: maliburoad
description: Bootstrap and continue work on Malibu Road Swarm Platform — agentic film marketing for montgomerymarkland.com. Use when resuming Malibu Road sessions, hub/command center, fan studio, mezzanine pipeline, AWS swarm, Tubi/Amazon conversion scorecard, or any task in C:\dev\maliburoad. Triggers Malibu Road, maliburoad, montgomerymarkland.com, swarm marketing, Tubi Amazon conversion, PR-11, fan catalog, mezzanine. Use when the user runs /maliburoad-bootstrap. NEVER load rinx-pac skill or touch C:\dev\rinx.
---

# Malibu Road Swarm Platform

## Session bootstrap (run first)

1. Read `C:\dev\maliburoad\AGENTS.md`
2. Read `C:\dev\maliburoad\docs\CONTEXT-PORT.md`
3. Read `C:\dev\maliburoad\infra\LATEST-STATUS.json`
4. Read `C:\dev\maliburoad\docs\sessions\LATEST-SESSION.json`
5. If resuming interrupted work, also read the `summaryFile` named in LATEST-SESSION.json

Report briefly: branch, last commit, `nextStep`, live URLs. Ask what to do next unless the user already gave a task.

## Isolation

- **Do not** open, edit, or deploy `C:\dev\rinx`
- **Do not** use RINX domains, secrets, or IAM roles
- AWS prefix: `maliburoad-*` only · account `100002491542` · `us-east-1`

## Live surfaces

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Fan Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| Ops | https://ops.montgomerymarkland.com |

## Current roadmap (PR-11)

**Plan:** `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md`

| Status | PR |
|--------|-----|
| Done | PR-11i mezzanine pipeline, PR-11c catalog API, PR-11d studio Quick/Custom UI |
| Next | PR-11e thumbs/timeline · PR-11f ops catalog · PR-11g decoder · PR-11h gen adapters |

**Branch:** `pr-11-fan-catalog-design`

## Key commands

```powershell
cd C:\dev\maliburoad
git checkout pr-11-fan-catalog-design
npm run build:hub
pwsh scripts/deploy-aws.ps1
pwsh scripts/start-cloud-mezzanine.ps1 -SkipDriveIngest -SkipMediaConvert -NoWait
cd services/api && python -m pytest tests/test_fan.py -q
```

## Conversion + guardrails

- Scorecard default: **60% Tubi / 40% Amazon**
- HITL before public outreach
- Run commands yourself; full-bundle deploy only
- Never commit `services/lambda/mezzanine_*/boto3*` pip debris

## Recover crashed session

- Session pointer: `docs/sessions/LATEST-SESSION.json`
- Grok transcript path is in `grokTranscript` field (local, not in repo)