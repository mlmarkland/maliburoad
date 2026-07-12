# Malibu Road Swarm Platform — project rules (Grok / Cursor)

Repo: `C:\dev\maliburoad` · GitHub: `mlmarkland/maliburoad`  
Canonical domain: `montgomerymarkland.com` (GoDaddy → AWS) · Redirect: `maliburoadmovie.com` (optional)

## Cardinal rules (Principal — binding)

1. **Beat the NLE or scrap it.**
2. **End goal:** agentic + generative **new versions of any movie**.
3. **Agency:** **96%** now · **99%** final.
4. **AVN replaces the NLE** (go-forward; Malibu = first tenant).
5. **Swarm learns full AVN** (audio + visual + narrative), not voice bank alone.
6. **AVN Desk = Makato umbrella**, multi-tenant — not Malibu-only.

Detail: `docs/CARDINAL-RULES.md`

## Identity

- **Film:** *Malibu Road* — independent psychedelic neo-noir thriller (2021, R, ~95 min)
- **Director:** Montgomery Markland
- **Platform job:** Convert trailer awareness → Tubi/Amazon watches + review advocacy via agentic swarm marketing
- **Makato job (umbrella):** AVN perception → swarm that can re-version film; Malibu is tenant dogfood

## Corporate governance (PD-1 B→A)

- Tag PRs: `executor: malibu`
- Do not deploy harness/terraform or edit `markland-makato-harness` from this repo
- Canonical governance: harness `docs/superpowers/specs/2026-06-23-markland-corporate-verticals-governance-design.md`
- **Product-first sequencing:** harness `docs/superpowers/specs/2026-06-24-makato-product-first-customer-sequencing-design.md` — Phase A product finish before Malibu customer adoption; film conversion OPS is **Phase C**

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

**Current step:** **master** (`85e20ab`) · Malibu wave 1–5 + CR-2 deployed green · Harness `6bb7d84` OP8.5→OP10 corporate formation + Stripe billing **code-complete** (prod flags OFF). Green prod `371397508650`. Phase A `customer_ready: false` — G3 dogfood pending. **Next paths (pick one):** Principal G3 week · harness staging wire · Atlas/KYB · Malibu Phase C hero/GSC. Handoff: `docs/sessions/2026-06-24-op8.5-corporate-formation-handoff.md`. Commands: `/maliburoad-bootstrap` · `/full-throttle` · `/execute-plan`.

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
- **Research before redeploy** — never blind-fire image/endpoint/infra redeploy loops. Capture exact errors → AWS docs/forums/GitHub + in-repo use cases → one deliberate fix. Skill: `.grok/skills/research-before-redeploy/SKILL.md`. Full throttle does not override this.

## Deploy (when code exists)

- Public hub: S3 + CloudFront (`montgomerymarkland.com`)
- API: Lambda + API Gateway (`api.montgomerymarkland.com`)
- Ops: CloudFront + Access (`ops.montgomerymarkland.com`)
- Always full-bundle deploy; no partial uploads