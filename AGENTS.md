# Malibu Road Swarm Platform — project rules (Grok / Cursor)

Repo: `C:\dev\maliburoad` · GitHub: `mlmarkland/maliburoad`  
Canonical domain: `montgomerymarkland.com` (GoDaddy → AWS) · Redirect: `maliburoadmovie.com` (optional)

## Identity

- **Film:** *Malibu Road* — independent psychedelic neo-noir thriller (2021, R, ~95 min)
- **Director:** Montgomery Markland
- **Platform job:** Convert trailer awareness → Tubi/Amazon watches + review advocacy via agentic swarm marketing

## Hard isolation from RINX

RINX PAC (`C:\dev\rinx`, `rinx.win`) is a **separate closed project**. Malibu Road work must:

- **Never** modify, deploy, or read secrets from RINX infrastructure
- **Never** import code from `rinx` packages or share databases/DNS/Terraform state
- **May** read RINX patterns for inspiration and reimplement cleanly here

## North star

| System | Job |
|--------|-----|
| Public hub | WATCH — smart router to Tubi (60%) / Amazon (40%) |
| Command center | SCORE — conversion scorecard + HITL |
| Swarm plane | HUNT — scout, craft, place, measure by TAM segment |

## Conversion scorecard

Default weights: **60% Tubi** · **40% Amazon**. Review velocity (RT/Letterboxd/IMDb) = secondary track. Adjustable in command center.

## Engineering focus

Read at session start:
- `docs/CONTEXT-PORT.md`
- `docs/sessions/LATEST-SESSION.json`
- `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`
- `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md`
- `infra/green/LATEST-STATUS.json` (prod truth; `infra/LATEST-STATUS.json` = blue legacy)

**Bootstrap command:** `/maliburoad-bootstrap`  
**Bootstrap file:** `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`  
**Session pointer:** `docs/sessions/LATEST-SESSION.json`

**Current step:** **master** (`88b6d99`) · Overnight Tier 1+2 merged · Malibu wave3+CR-2 deployed green · Harness `7ec841a` OP6/H7op/OP7/OP8/OP11/OP13 + corporate EPS automation. Green prod `371397508650`. Next OPS: hero curation → `seo_published` → GSC (`docs/gsc-handoff.md`). Next ENG: harness OP7 corpus ingest live · PR-10a after G-act. Commands: `/maliburoad-bootstrap` · `/full-throttle` · `/execute-plan`.

## AWS

- **Green prod:** `371397508650` · **Blue legacy:** `100002491542` · Region: `us-east-1`
- Prefix: `maliburoad-*` for all resources
- New VPC, IAM, Secrets (`maliburoad/*`), Terraform state, ECS — no RINX overlap
- Agent stack: Bedrock multi-agent + AgentCore + Step Functions + Strands SDK

## Guardrails

- **HITL required** before any public outreach (posts, ads, mass email)
- **No voter/FEC/PAC** concepts in this codebase
- **Run commands yourself** — do not tell the user what to run unless blocked on auth
- **Domains live** — `montgomerymarkland.com` (hub), `api.montgomerymarkland.com`, `ops.montgomerymarkland.com`

## Deploy (when code exists)

- Public hub: S3 + CloudFront (`montgomerymarkland.com`)
- API: Lambda + API Gateway (`api.montgomerymarkland.com`)
- Ops: CloudFront + Access (`ops.montgomerymarkland.com`)
- Always full-bundle deploy; no partial uploads