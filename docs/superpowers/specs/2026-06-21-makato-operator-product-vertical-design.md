# Makato Operator — Product Vertical Design

| Field | Value |
|-------|-------|
| **Date** | 2026-06-21 (rev. 3 — EBF/AB + crypto + TACTILE tier B) |
| **Status** | Draft — approved (B+D, ranking 1; AB TACTILE = option B) |
| **Owner** | Principal (Montgomery Markland) |
| **Classification** | Markland Corporate — product vertical |
| **Supersedes** | `docs/superpowers/specs/2026-06-21-corporate-hermes-plane-design.md` (runtime path **retired**) |
| **Repos** | `markland-makato-harness` (primary), `maliburoad` (Malibu adapter + dogfood tenant) |
| **Prior art** | `markland-makato-harness/docs/superpowers/specs/2026-06-19-mid-roadmap-reevaluation-2-platform-v1.md`, `maliburoad/docs/superpowers/specs/2026-06-14-maliburoad-swarm-platform-design.md` (Bedrock/AgentCore doctrine) |

---

## Overview

**Makato Operator** is a new **commercial corporate vertical** in the Markland hub-and-spoke portfolio: an EPS-native conversational agent that provides interactive **READ** over live machine truth, **HITL-gated TACTILE** mission proposals, and tenant-partitioned director corpus — built entirely on **Harness + Bedrock + Strands** with **zero dependency on Hermes Agent / Nous Research upstream** (decision **D**).

**Montgomery / Markland portfolio** is **customer zero** (`tenant_markland`). **Malibu Road** supplies the first **adapter pack** (film/creative ops). External customers are the revenue target (decision **B**).

**Portfolio ranking (decision 1):** Makato Operator is the **primary corporate sprint**. Malibu conversion work (PR-0 hero, PR-3 SEO, PR-CR-2, conversion wave 2) continues **in parallel at reduced velocity** — not deferred, not cancelled.

Salvaged from the retired Hermes design: Layer A/B memory model, S3-canonical machine truth, mission propose → confirm → SigV4 enqueue, vertical alias map, RINX pointer-only deny rules, authenticated Malibu read routes. **Not** salvaged: Hermes container, MCP-on-Hermes, EFS gateway, Hermes skill format.

### Customer personas — two addressable bases

| Persona | ID | Who | Primary plane | Billing |
|---------|-----|-----|---------------|---------|
| **Executives / Builders / Founders** | **EBF** | Human principals running portfolios | Conversational Operator (chat + HITL) | **Stripe** subscription + overage |
| **Agentic Builders** | **AB** | External AI agents (Cursor, Grok, custom swarms) | **Proprioception API** (M2M, read-first) | **Crypto micropay** (x402 + USDC on Base) |

**EBF positioning:** “Your portfolio operator” — EPS READ depth, director corpus, HITL-gated TACTILE.

**AB positioning:** “Proprioception API for agents” — pay-per-read canonical pointers/scorecards so agents stop hallucinating infra state.

**TACTILE for AB (decision B):** AB v1 is **READ-only** on the crypto API. **Premium TACTILE** (delegated `propose_meta_directive`) unlocks via **one-time purchase or subscription**; principal still confirms before Harness enqueue. Rejected alternatives: **A** READ-only forever (no AB TACTILE revenue); **C** agent micropay mission propose without HITL (abuse risk).

**Markland builder exemption:** `tenant_markland` has `billing_exempt: true` — **no Stripe, no crypto, no x402** during internal build/dogfood. Payment middleware short-circuits to `allow` for all tool tiers including TACTILE. External tenants use normal billing rails.

---

## Background & Motivation

### Why not Hermes (D)

| Concern | Hermes path | Makato Operator path |
|---------|-------------|----------------------|
| IP ownership | Third-party runtime (Nous) | Own agent loop, tools, adapters, billing |
| Portfolio overlap | Fourth agent runtime alongside Harness + Malibu swarm + Cursor | Extends Harness spine; adapters plug into verticals |
| Monetization | Internal operator spec; no product surface | Product vertical from day one |
| Roadmap risk | Upstream image/skill/MCP changes | Bedrock + Strands under our control |

### Why product vertical (B)

The sellable asset is not “a chatbot.” It is **executive proprioception as a service**:

- Portfolio SEE/READ/TACTILE over **real** infra pointers (EPS model)
- Hub-and-spoke integration contract per customer environment
- HITL mission plane (safe execution vs autonomous agents)
- Vertical **adapter packs** (film/creative first)

### Current state (2026-06-21)

| Asset | Status | Operator leverage |
|-------|--------|-------------------|
| EPS snapshot + weekly brief | Live | Layer A machine truth |
| Harness mission DAG + `route_eps_reply.py` | Live | TACTILE enqueue path |
| Corporate ops S3 mirror + EventBridge | Live | Spoke reads, tenant corpus root |
| Malibu green prod + scorecard | Live | Adapter pack + dogfood |
| `POST /missions` API GW | **Unauthenticated** | Must harden before Operator enqueue |
| Malibu `/ops/*` routes | **Unauthenticated** | PR-M2 equivalent required |
| Strands / AgentCore in Malibu | Designed, not in Operator repo | Reuse patterns, reimplement in harness |

---

## Goals & Non-Goals

### Goals

| ID | Goal | Success metric |
|----|------|----------------|
| G1 | **Independence (D)** — no Hermes/Nous in production | Zero `nousresearch/hermes-agent` images in prod inventory |
| G2 | **Product shape (B)** — multi-tenant from day one | Every API call, S3 key, audit row carries `tenant_id` |
| G3 | **Customer zero** — Montgomery uses Operator daily | **1 intensive week** (5 consecutive days, all 3 dogfood workflows per session) within 90 days of P0 |
| G4 | **Revenue path** — design-partner LOI or paid pilot | 1 external tenant or LOI before P3 billing ships |
| G5 | **Malibu adapter** — scorecard + catalog + session pointers | 3 dogfood workflows pass E2E |
| G6 | **Ranking 1** — Operator primary; Malibu parallel reduced | Sprint plan shows Operator ≥60% corporate eng capacity |
| G7 | **Dual persona** — EBF chat + AB Proprioception API | Both planes share tool registry; separate auth/billing middleware |
| G8 | **Markland billing exempt** | `tenant_markland` never hits payment loop in prod or dev |

### Non-Goals

| ID | Non-Goal |
|----|----------|
| NG1 | Hermes runtime, gateway, or skill compatibility |
| NG2 | Replace Harness SFN mission DAG or EPS weekly batch |
| NG3 | Replace Malibu fan API, placement SFN, or swarm G0 hot path |
| NG4 | RINX corpus, secrets, or cross-tenant data with Malibu |
| NG5 | Full Bedrock KB + Stripe in P0 (phased) |
| NG6 | Cancelling Malibu conversion — only **reduced velocity** |
| NG7 | Crypto-only billing for EBF humans | Stripe remains EBF rail |
| NG8 | AB mission enqueue without principal confirm | TACTILE always HITL-gated |

---

## Proposed Design

### Hub-and-spoke placement

```mermaid
flowchart TB
    subgraph corporate [Corporate plane — god 100002491542]
        S3[(markland-corporate-ops S3)]
        EB[markland-corporate-events]
    end

    subgraph operator [makato_operator — NEW vertical]
        OP[Makato Operator service]
        ADP[Adapter SDK]
        TEN[Tenant registry]
        OP --> ADP
        OP --> TEN
    end

    subgraph harness [makato_harness — 725652782233]
        EPS[EPS build + publish]
        MIS[Mission DAG]
        API[API GW POST /missions]
    end

    subgraph malibu [malibu_road — 371397508650]
        MAPI[api.montgomerymarkland.com]
    end

    EPS --> S3
    OP -->|read spokes| S3
    OP -->|adapter| MAPI
    OP -->|propose confirm| API
    API --> MIS
    EB --> EPS
```

**EPS taxonomy addition:**

| Node ID | Label | State source |
|---------|-------|--------------|
| `makato_operator` | Makato Operator | `infra/operator/LATEST-STATUS.json` + S3 mirror |

Edges: `corporate_aws` → `makato_operator` → `makato_harness` (Operator consumes EPS, proposes missions to Harness).

### Runtime architecture (D-compliant)

```mermaid
sequenceDiagram
    participant U as Principal / Customer
    participant CF as Cloudflare Access
    participant GW as Operator API GW
    participant AG as Strands agent Lambda
    participant BR as Bedrock Claude
    participant S3 as Tenant S3 + corporate spokes
    participant M as Malibu adapter
    participant H as Harness POST /missions

    U->>CF: Chat turn
    CF->>GW: JWT + tenant_id
    GW->>AG: Invoke with session_id
    AG->>BR: Reason + tool selection
    AG->>S3: portfolio_snapshot, pointers
    AG->>M: scorecard, catalog (service token)
    AG->>U: READ narrative
    U->>AG: Confirm mission draft_id
    AG->>H: SigV4 enqueue (IAM)
```

| Component | Technology | Account |
|-----------|------------|---------|
| Agent loop | **Strands Agents SDK** + Bedrock Converse API | Harness `725652782233` (v1) |
| Chat API | API Gateway HTTP + Lambda | Harness |
| Auth | Cloudflare Access + `tenant_id` claim mapping | Edge |
| Session store | DynamoDB `makato-operator-sessions` | Harness |
| Tenant corpus | S3 `tenants/{tenant_id}/corpus/` | God bucket or dedicated product bucket |
| Machine truth | S3 corporate spokes (read-only task role) | God `100002491542` |
| Mission drafts | S3 `tenants/{tenant_id}/drafts/{draft_id}.json` | God or harness |
| Audit | S3 `tenants/{tenant_id}/audit/tool_calls/{date}.jsonl` | God |
| Billing (P3) | Stripe + usage table | Harness |

**Hosting evolution:** P0 Lambda; P2+ optional AgentCore runtime for long sessions and tracing — same Strands code, portable per Malibu swarm design.

### Multi-tenancy model (B — day one)

```python
@dataclass(frozen=True)
class TenantContext:
    tenant_id: str           # e.g. "markland", "acme-studio"
    persona: Literal["ebf", "ab"] | None  # None = EBF default for chat
    tier: Literal["internal", "design_partner", "paid"]
    billing_exempt: bool     # True for tenant_markland — skip all payment rails
    tactile_tier: Literal["none", "read_only", "premium"]  # AB: read_only until unlock
    adapter_packs: tuple[str, ...]
    corpus_prefix: str
    secrets_namespace: str
```

| Tenant | tier | persona | billing_exempt | tactile_tier | adapters |
|--------|------|---------|----------------|--------------|----------|
| `markland` | internal | ebf + ab (dogfood) | **true** | premium (exempt) | `film_malibu`, `corporate_eps` |
| (future EBF) | paid | ebf | false | premium (Stripe) | configurable |
| (future AB) | paid | ab | false | read_only → premium (unlock) | `corporate_eps` + packs |

**Isolation rules:**

- No cross-tenant S3 reads; IAM policies scoped per `tenant_id` prefix.
- RINX: **no adapter pack** for external tenants in v1; `markland` tenant may read `rinx_pac` EPS node from S3 snapshot only (pointer strings).
- Malibu API token per tenant in Secrets Manager.

### Memory — two layers (salvaged from Hermes design)

#### Layer A — Machine truth (read-only)

All tools fetch **S3-canonical** URIs or authenticated adapter HTTP — never local `C:\dev\...` paths.

| Tool | Source |
|------|--------|
| `portfolio_snapshot` | `s3://markland-corporate-ops-100002491542/ops/architecture/eps/LATEST-EPS.json` |
| `eps_weekly_html` | `.../LATEST-EPS-WEEKLY.html` |
| `spoke_pointer(vertical, name)` | `ops/architecture/{vertical}/LATEST-*.json` |
| `rinx_status_pointer` | EPS node `rinx_pac` only — no RINX account IAM |

Vertical alias map (unchanged semantics):

| EPS node | Corpus slug | Spoke folder |
|----------|-------------|--------------|
| `malibu_road` | `maliburoad` | `malibu/` |
| `makato_harness` | `harness` | (bootstrap, deploy) |
| `makato_operator` | `operator` | `operator/` |
| `corporate_aws` | `corporate_aws` | corporate root |
| `rinx_pac` | **null** | **none** |

#### Layer B — Director corpus (P2)

- Prefix: `s3://.../tenants/{tenant_id}/corpus/{vertical}/`
- Ingest: HITL-approved export → normalized markdown
- Retrieval: Bedrock Knowledge Base per tenant (P2)
- Curated hot facts: DynamoDB `operator-memory-{tenant_id}` — not Hermes 2.2k char limit

### Adapter SDK

Adapters are plugins implementing:

```python
class OperatorAdapter(Protocol):
    adapter_id: str
    def list_tools(self) -> list[ToolDefinition]: ...
    def invoke(self, tool_name: str, args: dict, ctx: TenantContext) -> dict: ...
```

**P0 adapters:**

| Pack | ID | Tools |
|------|-----|-------|
| Corporate EPS | `corporate_eps` | `portfolio_snapshot`, `eps_weekly_html`, `spoke_pointer` |
| Film / Malibu | `film_malibu` | `malibu_scorecard`, `malibu_catalog_meta`, `malibu_session_pointer` |

Malibu routes (rename from Hermes design):

- `GET /ops/operator/scorecard?limit=N` — `X-Markland-Operator-Token`
- `GET /ops/operator/catalog/hero`
- `GET /ops/operator/catalog/enrichment/summary`
- `GET /ops/operator/catalog/characters`

### Mission propose / confirm (Harness integration)

Identical safety model to retired Hermes rev. 2:

| Step | Behavior |
|------|----------|
| Propose | `propose_meta_directive(intent=revise\|from_scratch\|reassign)` → S3 draft, 24h TTL |
| Confirm | Principal explicit confirm → `enqueue_proposed_mission(draft_id)` |
| Enqueue | SigV4 `POST /missions` with **IAM authorizer + API resource policy** |

`target_vertical`: `malibu` | `harness` only. Email TACTILE via `route_eps_reply.py` remains authoritative.

### Dogfood workflows (P0 acceptance)

1. **Portfolio delta** — “What changed since last EPS brief?” grounded in S3 EPS + spokes.
2. **Scorecard narration** — Malibu conversion vs 60/40 using authenticated scorecard API.
3. **Mission propose** — Draft `reassign` for hero curation → confirm → Harness enqueue.

### Ingress — dual planes

| Surface | Persona | v1 | Later |
|---------|---------|-----|-------|
| Web chat | EBF | `operator.marklandmakato.one` + CF Access | Customer subdomains |
| Chat API | EBF | `POST /v1/tenants/{tenant_id}/chat` | Partner API keys |
| Proprioception API | AB | `GET /v1/proprioception/{tenant}/tools/{tool}` | OpenAPI + agent SDK |
| Telegram | EBF | — | P4+ via CF Tunnel |

### Proprioception API (AB plane) — P3b

Machine-to-machine READ over Layer A tools. **No chat wrapper.**

```mermaid
sequenceDiagram
    participant AG as External agent
    participant API as Proprioception API
    participant X402 as x402 settle
    participant T as Tool registry

    AG->>API: GET portfolio_snapshot
    API-->>AG: 402 Payment Required (USDC amount)
    AG->>X402: Pay / facilitator settle
    AG->>API: Retry + Payment-Signature
    API->>T: Invoke (read_only scope)
    API-->>AG: JSON + receipt_id
```

| Tool tier | Example micropay (USDC, Base) |
|-----------|-------------------------------|
| `spoke_pointer` | $0.01 |
| `portfolio_snapshot` | $0.03 |
| `malibu_scorecard` (adapter) | $0.05 |

**Billing middleware order:** `billing_exempt` check → persona rail (Stripe vs x402) → `tactile_tier` gate.

**AB guardrails:** Per-wallet daily cap; tool allowlist; no fan/placement/HITL-send tools; RINX pointer-only.

### Premium TACTILE unlock (AB — option B)

| Step | Behavior |
|------|----------|
| Default AB | `tactile_tier: read_only` — Proprioception API only |
| Unlock | One-time purchase **or** subscription → `tactile_tier: premium` |
| Delegate token | Principal issues `X-Markland-Tactile-Delegate` (scoped, TTL, intent allowlist) |
| Propose | Agent calls `propose_meta_directive` with delegate token |
| Confirm | **Principal** confirms via EBF chat/email webhook — not agent self-confirm |
| Enqueue | Same SigV4 `POST /missions` path as EBF |

EBF humans get TACTILE via Stripe subscription tiers (included in Studio tier). AB agents never self-enqueue.

---

## Commercial model (B)

### Positioning

| Persona | Tagline |
|---------|---------|
| EBF | Executive proprioception for creative principals |
| AB | Proprioception API for agentic builders — grounded infra truth, micropay per read |

### Pricing hypothesis (validate in design-partner phase)

**EBF (Stripe)**

| Tier | Price model | Includes |
|------|-------------|----------|
| Principal | $99–199/mo (TBD) | 1 seat, N READ turns/mo, 1 adapter pack |
| Studio | $499+/mo | 5 seats, corpus ingest, TACTILE mission proposes |
| Overage | Per 1k Bedrock tokens + mission proposes | Metered |

**AB (crypto micropay)**

| SKU | Price model | Includes |
|-----|-------------|----------|
| READ calls | Per-tool USDC (x402) | Layer A + adapter reads |
| Proprioception pack | Bundled discount | snapshot + 3 spokes |
| **Premium TACTILE** | One-time **or** monthly USDC/Stripe | Delegate token + propose API (confirm still principal) |

**Internal:** `tenant_markland` — all tiers, **$0**, `billing_exempt: true`.

### Revenue gates

| Gate | Criterion |
|------|-----------|
| **G4a** | 1 design-partner LOI signed |
| **G4b** | Montgomery ≥3 sessions/week for 4 weeks |
| **P3 trigger** | G4a OR G4b |

### GTM

- **Case study:** Malibu Road swarm platform + conversion scorecard
- **Wedge:** Indie film directors, agency principals, small studio ops leads
- **Not in v1:** RINX, voter/FEC, or PAC positioning

---

## Malibu parallel track (ranking 1)

Operator primary does **not** cancel Malibu conversion. Reduced-velocity bundle:

| Priority | Malibu work | Cadence |
|----------|-------------|---------|
| P0 (keep warm) | PR-M2 equivalent → `/ops/operator/*` auth | 1 PR early (security debt) |
| P1 (reduced) | PR-0 director cuts, hero curation | Montgomery HITL — calendar-bound |
| P2 (reduced) | PR-3 SEO landers | After PR-0 |
| P3 (reduced) | PR-CR-2 mining | When Operator P0 stable |
| Deferred stretch | Conversion wave 2 scorecard expansions | Post Operator P1 |

**Corporate eng split target:** ~60% Operator / ~40% Malibu maintenance + HITL-driven PRs.

---

## Security & Privacy

| Threat | Mitigation |
|--------|------------|
| Cross-tenant data leak | IAM prefix isolation; integration tests per tenant |
| Unauthenticated mission enqueue | PR-OP4 IAM + resource policy before prod |
| Public Malibu API scrape | `/ops/operator/*` service token only |
| Prompt-injected mission | Draft store + session HMAC + confirm gate |
| RINX exfiltration | EPS pointer tool only; no `234617061633` in task roles |
| Tenant corpus PII | HITL ingest manifest; encryption at rest (S3-SSE) |

---

## Observability

| Signal | Destination |
|--------|-------------|
| Tool calls | Per-tenant audit JSONL on S3 |
| Bedrock tokens | CloudWatch + usage table (billing P3) |
| Mission drafts | S3 lifecycle + confirm metrics |
| EPS freshness | `truthLagSlaHours` from connectivity spec |
| Alarms | Bedrock spend, error rate, draft confirm failures |

---

## Rollout plan

| Phase | Weeks | Deliverable |
|-------|-------|-------------|
| **P0** | 4–6 | Strands agent, tenant model, corporate_eps + film_malibu adapters, 3 dogfood workflows, CF Access chat |
| **P1** | 2–3 | Mission auth + propose/confirm; EPS node `makato_operator`; spoke publish |
| **P2** | 4–6 | Corpus ingest + Bedrock KB per tenant |
| **P3** | 3–4 | Stripe billing (EBF) + usage dashboard |
| **P3b** | 2–3 | x402 Proprioception API (AB READ) + public pricing |
| **P4** | 4+ | Design-partner onboarding (EBF + AB) |
| **P4b** | 2 | Premium TACTILE unlock + delegate tokens (AB option B) |

**First revenue target:** 9–14 months from P0 start.

### Feature flags

`config/operator-delivery.json` (harness):

| Flag | Default |
|------|---------|
| `operator_enabled` | `false` |
| `operator_chat_enabled` | `false` |
| `operator_mission_propose_enabled` | `false` |
| `operator_billing_enabled` | `false` |
| `operator_proprioception_api_enabled` | `false` |
| `operator_crypto_settle_enabled` | `false` |
| `operator_ab_tactile_premium_enabled` | `false` |
| `tenant_markland_billing_exempt` | `true` |

---

## Alternatives considered

| Alternative | Verdict |
|-------------|---------|
| **A — Hermes corporate ECS** | Rejected (D) — third-party runtime, weak IP |
| **C — Dogfood thin v0 then productize** | Superseded by B+D — product shape from day one |
| **EPS-only templates (no agent)** | Rejected — no interactive READ; Operator fills gap |
| **Fork Hermes** | Rejected (D) — AGPL/maintenance burden; build on Strands instead |

---

## Open questions

| # | Question | Default |
|---|----------|---------|
| OQ1 | Dedicated product AWS account vs harness account? | Harness v1; split at P3 |
| OQ2 | Operator S3 in god bucket vs `makato-operator-*` bucket? | God `tenants/` prefix v1 |
| OQ3 | AgentCore migration timing? | P2 eval after P0 stable |
| OQ4 | External subdomain branding? | `operator.marklandmakato.one` v1 |
| OQ5 | Design-partner ICP — film only or agency ops too? | Film-first |

---

## References

- Retired: `docs/superpowers/specs/2026-06-21-corporate-hermes-plane-design.md`
- Platform v1: `markland-makato-harness/docs/superpowers/specs/2026-06-19-mid-roadmap-reevaluation-2-platform-v1.md`
- Malibu swarm stack: `docs/superpowers/specs/2026-06-14-maliburoad-swarm-platform-design.md`
- Connectivity: `infra/connectivity/LATEST-CONNECTIVITY.json`
- EPS assistants: `markland-makato-harness/config/eps-modality-assistants.json`

---

## Key Decisions

| Decision | Rationale |
|----------|-----------|
| **B+D — Product vertical + independence** | Revenue path + no Nous/Hermes upstream |
| **Ranking 1 — Operator primary** | Corporate sprint focus; Malibu parallel reduced not cancelled |
| **Name: Makato Operator** | Principal-approved |
| **Strands + Bedrock on Harness** | Reuse Malibu agent doctrine; own the loop |
| **Multi-tenant day one** | Product shape (B); `tenant_markland` = customer zero |
| **Retire Hermes runtime design** | Salvage contracts only |
| **Adapter pack model** | Monetizable vertical extensions |
| **Malibu `/ops/operator/*` auth** | Security debt fix + adapter surface |
| **Mission propose/confirm unchanged** | Proven safety from Hermes red-team |
| **RINX pointer-only** | Hard isolation preserved |
| **Revenue gate before P3 billing** | LOI or Montgomery usage proof |
| **Two personas: EBF + AB** | Same core; Stripe vs crypto rails |
| **AB TACTILE = option B** | READ micropay default; premium unlock + principal confirm |
| **`tenant_markland` billing exempt** | Builder dogfood without payment loop |

---

## PR Plan

| Order | PR | Repo | Depends | Description |
|-------|-----|------|---------|-------------|
| 1 | **PR-OP0** | harness | — | `src/harness/operator/` scaffold: TenantContext, Strands loop, Lambda handler |
| 2 | **PR-OP1** | harness | PR-OP0 | Machine-truth tools: `portfolio_snapshot`, `spoke_pointer`, `rinx_status_pointer` + S3 tests |
| 3 | **PR-M2op** | maliburoad | — | `/ops/operator/*` authenticated routes (scorecard, catalog) |
| 4 | **PR-OP2** | harness | PR-OP1, PR-M2op | `film_malibu` adapter pack |
| 5 | **PR-OP3** | harness | PR-OP2 | API GW chat route, CF Access, DynamoDB sessions, `operator.marklandmakato.one` |
| 6 | **PR-OP4** | harness | PR-OP3 | Mission IAM auth, draft store, `propose_meta_directive` / `enqueue_proposed_mission` |
| 7 | **PR-OP5** | harness | PR-OP4 | EPS node `makato_operator`, `LATEST-STATUS.json`, S3 mirror, `publish-operator-spoke.ps1` |
| 8 | **PR-OP6** | harness | PR-OP5 | P0 E2E: 3 dogfood workflows + feature flags |
| 9 | **PR-OP7** | harness | PR-OP6 | Corpus S3 layout + ingest scaffold (P2) |
| 10 | **PR-OP8** | harness | PR-OP7 | Bedrock KB per tenant (P2) |
| 11 | **PR-OP9** | harness | G4 gate | Stripe + usage metering (P3) |
| 12 | **PR-OP10** | harness | PR-OP9 | Design-partner onboarding runbook (P4) |
| 13 | **PR-OP11** | harness | PR-OP6 | x402 middleware + Proprioception API (AB READ) — P3b |
| 14 | **PR-OP12** | harness | PR-OP11 | Premium TACTILE unlock + delegate tokens (AB option B) — P4b |
| 15 | **PR-OP13** | harness | PR-OP0 | `billing_exempt` + `tenant_markland` bypass in all middleware |
| 16 | **PR-H7op** | both | PR-OP6 | Runbook, `AGENTS.md` pointer, retire Hermes spec banner |

**Malibu reduced-velocity (parallel):**

| PR | When |
|----|------|
| PR-0 hero curation | Montgomery HITL — calendar |
| PR-3 SEO | After PR-0 |
| PR-CR-2 | After PR-OP6 stable |

**Merge sequence:**

```
PR-OP0 → PR-OP1 ∥ PR-M2op → PR-OP2 → PR-OP3 → PR-OP4 → PR-OP5 → PR-OP6
  ∥ (reduced) PR-M2op then PR-0 / PR-3 / PR-CR-2 as HITL allows
→ [P2: PR-OP7 → PR-OP8]
→ [P3 after G4: PR-OP9 → PR-OP10]
→ [P3b: PR-OP11 → PR-OP12]
→ PR-OP13 (early — can merge with PR-OP0)
→ PR-H7op
```

**Estimated timeline:** P0–P1 **8–10 weeks**; first revenue **9–14 months**.