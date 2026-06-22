# Corporate Hermes Plane for Markland Portfolio

| Field | Value |
|-------|-------|
| **Date** | 2026-06-21 (rev. 2 — post re-review) |
| **Status** | **Retired** — superseded by `2026-06-21-makato-operator-product-vertical-design.md` (B+D: Makato Operator) |
| **Author** | Systems Architecture (design session) |
| **Repos** | `C:\dev\maliburoad`, `C:\dev\markland-makato-harness` |
| **Classification** | Markland Corporate — private |
| **Prior art** | `markland-makato-harness/docs/superpowers/specs/2026-06-19-mid-roadmap-reevaluation-2-platform-v1.md`, `markland-makato-harness/docs/superpowers/specs/2026-06-18-executive-proprioception-agentic-engineering-design.md` |

---

## Overview

The Markland portfolio operates a **hub-and-spoke** architecture: Corporate Ops (god account `100002491542`) owns the S3 mirror and EventBridge bus; **Makato Harness** (`725652782233`) owns mission orchestration and **EPS** (Executive Proprioception System); verticals (Malibu Road `371397508650`, RINX PAC `234617061633`) own machine truth in-repo and in-account.

This design promotes **Hermes Agent** (`nousresearch/hermes-agent`) from a developer sidecar to a **Corporate Hermes Operator** — a long-running, AWS-hosted principal-facing agent with **cross-vertical anticipation** while preserving:

1. **Vertical machine truth** — catalog, scorecard, `LATEST-*` pointers remain authoritative in vertical repos/accounts.
2. **Harness mission orchestration** — SFN DAG, G0 gates, HITL inbox, `route_eps_reply.py` remain the execution plane for irreversible work.
3. **Hard RINX isolation** — RINX appears in EPS as pointer/status only; no shared corpus, secrets, IAM paths, or code imports with Malibu.

Hermes wins on **A (principal briefing)**, **B (Malibu HUNT augment)**, and **C (cross-repo continuity)**. Bespoke systems remain for fan hot path, placement execution, swarm G0 missions, and scripted deploys.

**Greenfield acknowledgment:** Grep across both repos finds **zero** existing `hermes` code. v1 is net-new container runtime, MCP bridge, auth hardening on existing public APIs, and inbox S3 mirroring — not a thin wrapper on shipped infra.

---

## Background & Motivation

### Current state (verified 2026-06-21)

| Component | Location | Evidence |
|-----------|----------|----------|
| Malibu green prod | `371397508650` | `infra/green/LATEST-PHASE2.json` — `status: 2f_complete` |
| Live URLs | hub/ops/api on `montgomerymarkland.com` | `docs/sessions/LATEST-SESSION.json` |
| Corporate connectivity | SES cross-account, EventBridge, ops S3 | `infra/connectivity/LATEST-CONNECTIVITY.json` |
| EPS weekly brief | Harness → corporate S3 → SES | `scripts/eps_weekly.ps1`, `config/eps-delivery.json` |
| Portfolio gate | G4/G5/G7 flipped; conversion ranking live | `LATEST-SESSION.json` `portfolioGate` |
| Mezzanine ECS pattern | `maliburoad-mezzanine` Fargate cluster (**green**, PowerShell deploy) | `infra/green/LATEST-MEZZANINE-DEPLOY.json` |
| God legacy mezzanine | Listed as pending migration/retire | `GOD-ACCOUNT-ALLOWLIST.json` `god_workloads_pending_migration` |
| Conversion scorecard | 60% Tubi / 40% Amazon | `services/api/app/scorecard.py` `DEFAULT_WEIGHTS` |
| Malibu API auth | **None** on `/ops/scorecard`, `/ops/catalog/*` | `services/api/app/main.py` — no auth middleware |
| Harness `POST /missions` | **No API Gateway authorizer** | `infra/terraform/apigateway.tf` |
| HITL inbox | Local JSON only; not S3-published | `sync_hitl_inbox.py` → `infra/LATEST-HITL-INBOX.json` |
| RINX | Member `234617061633`; EPS `blocked_malibu` | `snapshot.py` `_vertical_states()` |

EPS today delivers **SEE** (MAP SVG), **READ** (weekly HTML email), and **TACTILE** (reply routing → Harness mission via `route_eps_reply.py`). Modality assistants (`config/eps-modality-assistants.json`) can guide 2/3 coverage when portfolio is calm, but there is **no conversational principal operator**.

Hermes Agent provides session memory, skills, `session_search`, and a curated `MEMORY.md` (~2200 chars) — a better fit for **director corpus + principal dialogue** than extending EPS Python templates alone.

### Pain points

| Pain | Severity | Current workaround |
|------|----------|-------------------|
| Principal re-reads Grok/Cursor transcripts for portfolio context | High | Manual session files, bootstrap markdown |
| EPS weekly is batch; no interactive READ depth | Medium | Email reply → meta-directive mission (slow loop) |
| Malibu ops augment (hero drafts) lacks persistent operator | Medium | Ad-hoc Cursor sessions per task |
| Cross-vertical anticipation scattered | Medium | EPS snapshot `build_snapshot()` — no dialogue |
| Public Harness/Malibu APIs unauthenticated | High | Undocumented security debt — must fix before Hermes |

---

## Goals & Non-Goals

### Goals

| ID | Goal | Success metric |
|----|------|----------------|
| G1 | Deploy **hermes-corporate** profile in god/corporate AWS | ECS healthy; **0 public unauthenticated Hermes chat API**; webhook receivers (if any) validate secret tokens |
| G2 | Integrate EPS READ modality — Hermes consumes S3-canonical EPS artifacts | Principal asks "what changed since last brief?" with grounded S3-sourced answers |
| G3 | Hub-and-spoke visibility: Malibu, Harness, corporate_aws; RINX pointer-only | Hermes cites S3 spoke URIs; never loads RINX secrets/code |
| G4 | Layer A machine truth via read-only MCP tools | 100% tool calls audited; authenticated Malibu reads only |
| G5 | Layer B director corpus — partitioned S3 ingest → retrieval → MEMORY.md distillates | Corpus per vertical; `write_approval: true` on MEMORY writes |
| G6 | Optional **hermes-malibu-ops** sidecar (**Phase 5 — deferred from v1**) | Same image; green IAM boundary; see OQ5 |
| G7 | HITL courier links for TACTILE escalation (**Phase 4**) | Deep links after inbox S3 mirror + ops UI handler ship |

### Non-Goals

| ID | Non-Goal | Rationale |
|----|----------|-----------|
| NG1 | Replace Harness SFN mission DAG | Harness owns irreversible execution; Hermes proposes only |
| NG2 | Replace `maliburoad-swarm-mission` or fan API hot path | Latency + HITL gates incompatible with sidecar |
| NG3 | Placement execution (SES/X/Telegram send) | `hitl_on_public_send` — existing placement SFN |
| NG4 | Unified undifferentiated memory across verticals | Corporate promotion ≠ memory merge; RINX isolation |
| NG5 | RINX corpus, code paths, or shared secrets with Malibu | `AGENTS.md` hard isolation |
| NG6 | AgentCore production migration in v1 | ECS+EFS first; AgentCore optional v2 |
| NG7 | Bedrock KB + malibu-ops in v1 core timeline | KB trimmed to Phase 2; malibu-ops to Phase 5 — realistic 10–12 week v1 |

---

## Vertical naming — canonical slug map

EPS taxonomy uses underscores; S3 spokes and corpus use short slugs. Hermes config carries an explicit alias map to prevent KB/tool routing bugs:

| EPS node ID (`eps-modality-assistants.json`) | S3 spoke prefix | Corpus prefix | `malibu_pointer` key |
|----------------------------------------------|-----------------|---------------|----------------------|
| `malibu_road` | `ops/architecture/malibu/` | `hermes/corpus/maliburoad/` | `session`, `phase2`, etc. |
| `makato_harness` | `ops/architecture/` (bootstrap, harness deploy) | `hermes/corpus/harness/` | N/A — use `harness_deploy_pointer` |
| `corporate_aws` | `ops/architecture/LATEST-CORPORATE-AWS.json` | `hermes/corpus/corporate_aws/` | N/A — use `bootstrap_manifest` |
| `rinx_pac` | **None** | **None** | N/A — use `rinx_status_pointer` only |

```python
# config/hermes-vertical-aliases.json (new)
{
  "eps_to_corpus": {
    "malibu_road": "maliburoad",
    "makato_harness": "harness",
    "corporate_aws": "corporate_aws",
    "rinx_pac": null
  },
  "eps_to_spoke": {
    "malibu_road": "malibu"
  }
}
```

---

## Proposed Design

### Architecture — hub-and-spoke with corporate Hermes

```mermaid
flowchart TB
    subgraph Principal["Principal (Montgomery)"]
        SSM[SSM Port Forward]
        CF[Cloudflare Access — chat UI]
        EPS_MAIL[EPS Weekly Email READ]
    end

    subgraph CorporateGod["Corporate / God — 100002491542"]
        HERMES_CORP[ECS: hermes-corporate]
        MCP[MCP bridge process]
        EFS[(EFS: /opt/data)]
        CORP_S3[(markland-corporate-ops-100002491542)]
        EB[EventBridge: markland-corporate-events]
        BEDROCK[Bedrock LLM — SigV4]
    end

    subgraph HarnessAcct["Harness — 725652782233"]
        EPS_BUILD[build_eps_snapshot.py]
        SFN[mission-dag SFN]
        APIGW[API GW POST /missions — IAM auth NEW]
    end

    subgraph MalibuGreen["Malibu Green — 371397508650"]
        API[maliburoad-api Lambda]
        AUTH_ROUTE["GET /ops/hermes/* — service token NEW"]
    end

    Principal --> SSM
    Principal --> CF
    CF --> HERMES_CORP
    SSM --> HERMES_CORP
    EPS_MAIL -.->|READ context| HERMES_CORP

    HERMES_CORP --> MCP
    HERMES_CORP --> EFS
    HERMES_CORP --> BEDROCK
    HERMES_CORP --> CORP_S3
    MCP -->|S3 read| CORP_S3
    MCP -->|authenticated| AUTH_ROUTE
    AUTH_ROUTE --> API

    EB -->|PointerChanged| EPS_BUILD
    EPS_BUILD --> CORP_S3

    HERMES_CORP -->|propose only — principal confirms| APIGW
```

### Hermes runtime integration (greenfield)

The upstream `nousresearch/hermes-agent` image does **not** ship Markland MCP tools, skills, or HTTP API. v1 requires a custom runtime overlay:

```mermaid
flowchart LR
    subgraph ECSTask["ECS Task — markland-hermes-corporate"]
        H[Hermes Agent process]
        M[MCP bridge Python]
        S[Skills on EFS /opt/data/skills/]
        C[config on EFS /opt/data/config/]
    end

    H <-->|stdio or localhost HTTP| M
    M -->|boto3| CORP_S3
    M -->|requests + service token| MalibuAPI
    H -->|boto3 bedrock-runtime| Bedrock
```

| Component | Implementation |
|-----------|----------------|
| **Container image** | `FROM nousresearch/hermes-agent` + `COPY` MCP bridge, skills, `entrypoint.sh` |
| **MCP bridge** | Embedded Python in same task (not sidecar) — `src/harness/hermes/mcp_bridge.py` exposes tools to Hermes via stdio MCP protocol |
| **Skills mount** | EFS `/opt/data/skills/{eps_modality_route,malibu_scorecard_narrate,corpus_distill}.md` |
| **Config** | EFS `/opt/data/config/hermes-corporate.yaml` + S3 overlay `corporate/hermes/config.json` |
| **Health check** | `GET /v1/health` on localhost:8080 from bridge; ECS checks bridge port |
| **Session bootstrap** | `entrypoint.sh`: mount EFS → restore S3 workspace sync → start bridge → start Hermes |
| **Audit** | MCP bridge logs every tool call to `s3://.../hermes/audit/tool_calls/{date}.jsonl` |

**Phase 1 acceptance criteria:**

1. SSM port-forward to ECS task → `POST /v1/chat` with CF Access JWT → single turn response.
2. Tool call `portfolio_snapshot` fetches `s3://markland-corporate-ops-100002491542/ops/architecture/eps/LATEST-EPS.json`.
3. Audit JSONL row written with `tool`, `s3_uri`, `latency_ms`, `status`.

### Profile model

| Profile | Host account | ECS service | Corpus prefix | v1 scope |
|---------|--------------|-------------|---------------|----------|
| `hermes-corporate` | `100002491542` (primary) | `markland-hermes-corporate` | `hermes/corpus/{maliburoad,harness,corporate_aws}/` | **v1 — ships** |
| `hermes-malibu-ops` | `371397508650` (optional) | `maliburoad-hermes-ops` | `hermes/corpus/maliburoad/` (green bucket) | **Phase 5 — deferred** (OQ5) |

Environment variables per profile:

```yaml
HERMES_PROFILE: corporate
HERMES_DATA_DIR: /opt/data
CORPORATE_OPS_BUCKET: markland-corporate-ops-100002491542
EPS_PREFIX: ops/architecture/eps
SPOKE_PREFIX_MALIBU: ops/architecture/malibu
MEMORY_WRITE_APPROVAL: "true"
BEDROCK_MODEL_ID: anthropic.claude-3-5-sonnet-20241022-v2:0
RINX_MODE: pointer_only
# Explicitly absent: RINX_ROOT, RINX_REPO — no env path to C:\dev\rinx
VERTICAL_ALIASES_CONFIG: /opt/data/config/hermes-vertical-aliases.json
```

### Memory architecture — two layers

#### Layer A — Machine truth (S3-canonical only)

**Rule:** Corporate ECS tasks **never** read `C:\dev\...` paths or local harness `infra/` / `out/eps/`. All Layer A tools fetch from S3 or authenticated HTTP.

##### Local build artifact → S3 canonical mapping

| Local (Harness build machine) | S3 canonical URI | Publisher |
|------------------------------|------------------|-----------|
| `infra/LATEST-EPS.json` | `s3://markland-corporate-ops-100002491542/ops/architecture/eps/LATEST-EPS.json` | `eps_weekly.ps1` |
| `out/eps/weekly.html` | `s3://.../ops/architecture/eps/LATEST-EPS-WEEKLY.html` | `eps_weekly.ps1` |
| `out/eps/map.svg` | `s3://.../ops/architecture/eps/LATEST-EPS-MAP.svg` | `eps_weekly.ps1` |
| `config/eps-modality-assistants.json` | Bundled in container image (versioned) + optional S3 mirror | PR-H0 |
| Malibu `docs/sessions/LATEST-SESSION.json` | `s3://.../ops/architecture/malibu/LATEST-SESSION.json` | `publish-malibu-spokes.ps1` |
| Malibu `infra/green/LATEST-PHASE2.json` | `s3://.../ops/architecture/malibu/LATEST-PHASE2.json` | `publish-malibu-spokes.ps1` |
| Harness `infra/LATEST-DEPLOY.json` | `s3://.../ops/architecture/LATEST-HARNESS-DEPLOY.json` | `publish-bootstrap.ps1` |
| Bootstrap manifest | `s3://.../ops/architecture/LATEST-BOOTSTRAP.json` | `publish-bootstrap.ps1` |

Prefix roots from `config/eps-delivery.json`: `ops_bucket`, `ops_prefix`.

##### Layer A access table

| Source | S3 URI or authenticated route | Refresh |
|--------|------------------------------|---------|
| EPS snapshot | `s3://{ops_bucket}/{ops_prefix}/LATEST-EPS.json` | `eps_weekly.ps1` / `on_pointer_changed.py` |
| EPS weekly HTML | `s3://{ops_bucket}/{ops_prefix}/LATEST-EPS-WEEKLY.html` | Same |
| Malibu session | `s3://{ops_bucket}/ops/architecture/malibu/LATEST-SESSION.json` | PointerChanged + 24h SLA |
| Malibu phase2 | `s3://.../malibu/LATEST-PHASE2.json` | Same |
| Malibu mezzanine pointer | `s3://.../malibu/LATEST-MEZZANINE.json` | PR-M1 |
| Malibu mezzanine deploy | `s3://.../malibu/LATEST-MEZZANINE-DEPLOY.json` | PR-M1 |
| Malibu place workflow | `s3://.../malibu/LATEST-PLACE-WORKFLOW.json` | PR-M1 |
| Harness deploy | `s3://.../LATEST-HARNESS-DEPLOY.json` | `publish-bootstrap.ps1` |
| Malibu scorecard | `GET /ops/hermes/scorecard?limit=N` (**authenticated — PR-M2**) | 5 min cache; `limit` = last N events (not calendar window) |
| Malibu catalog hero | `GET /ops/hermes/catalog/hero` | 15 min cache |
| Malibu enrichment summary | `GET /ops/hermes/catalog/enrichment/summary` | 15 min cache |
| Malibu characters | `GET /ops/hermes/catalog/characters` | 15 min cache |
| RINX | EPS node only — see `rinx_status_pointer` | No filesystem/S3 rinx prefix |

**MCP tool contract (read-only, complete v1 set):**

```python
# markland-makato-harness/src/harness/hermes/tools/machine_truth.py

@tool("portfolio_snapshot")
def portfolio_snapshot() -> dict:
    """Fetch s3://{ops_bucket}/{ops_prefix}/LATEST-EPS.json via task role."""

@tool("eps_weekly_html")
def eps_weekly_html() -> str:
    """Fetch s3://.../LATEST-EPS-WEEKLY.html text."""

@tool("malibu_pointer")
def malibu_pointer(
    name: Literal[
        "session", "phase2", "status", "swarm",
        "mezzanine", "mezzanine_deploy", "place_workflow"
    ],
) -> dict:
    """Fetch s3://.../ops/architecture/malibu/LATEST-{NAME}.json (mapped filename)."""

@tool("malibu_scorecard")
def malibu_scorecard(*, limit: int = 500) -> dict:
    """GET https://api.montgomerymarkland.com/ops/hermes/scorecard?limit=N
    with X-Markland-Hermes-Token. Returns compute_scorecard() payload:
    conversion_score, weights, fan_funnel, by_segment, etc.
    Semantics: last N DynamoDB events (scan limit) — NOT a calendar window.
    v1 does not implement window_days; malibu_scorecard_narrate uses fan_funnel + by_segment."""

@tool("malibu_catalog_meta")
def malibu_catalog_meta() -> dict:
    """Aggregate GET /ops/hermes/catalog/hero + /ops/hermes/catalog/enrichment/summary
    + /ops/hermes/catalog/characters (list_characters summary)."""

@tool("harness_deploy_pointer")
def harness_deploy_pointer() -> dict:
    """Fetch s3://.../LATEST-HARNESS-DEPLOY.json."""

@tool("bootstrap_manifest")
def bootstrap_manifest() -> dict:
    """Fetch s3://.../LATEST-BOOTSTRAP.json."""

@tool("session_pointer")
def session_pointer(vertical: Literal["malibu", "harness"]) -> dict:
    """malibu → malibu/LATEST-SESSION.json; harness → LATEST-HARNESS-DEPLOY.json."""

@tool("rinx_status_pointer")
def rinx_status_pointer() -> dict:
    """Parse portfolio.nodes[id=='rinx_pac'] from S3 LATEST-EPS.json ONLY.
    MUST NOT: call build_snapshot(), read C:\\dev\\rinx, assumeRole 234617061633,
    or access any hermes/corpus/rinx_pac/ prefix.
    Returns: {id, label, state, status} — subset of EPS node."""
```

**`rinx_status_pointer` implementation rule (PR-H0 test assertions):**

```python
def rinx_status_pointer(s3_client, *, bucket: str, eps_key: str) -> dict:
    eps = json.loads(s3_client.get_object(Bucket=bucket, Key=eps_key)["Body"].read())
    node = next(n for n in eps["portfolio"]["nodes"] if n["id"] == "rinx_pac")
    return {k: node[k] for k in ("id", "label", "state", "status")}
# test: assert task role policy has no sts:AssumeRole for 234617061633
# test: assert no s3:GetObject on arn:...:rinx* buckets
```

**Note on EPS builder coupling:** `build_eps_snapshot.py` still reads `C:\dev\rinx` on developer machines during EPS **build**. Hermes runtime is decoupled — it consumes the **published** EPS artifact on S3 only.

#### Layer B — Director corpus (Phase 2)

| Vertical | S3 prefix | Ingest sources | Retrieval |
|----------|-----------|----------------|-----------|
| `maliburoad` | `hermes/corpus/maliburoad/` | Session summaries, deploy reports, principal emails | Bedrock KB partition `maliburoad` |
| `harness` | `hermes/corpus/harness/` | EPS specs, migration runbooks | KB partition `harness` |
| `corporate_aws` | `hermes/corpus/corporate_aws/` | Bootstrap, SCP docs, gate decisions | KB partition `corporate_aws` |
| `rinx_pac` | **None** | **Blocked** | EPS pointer strings only |

**v1 trim:** Layer B ships as S3 layout + manual seed only. Bedrock KB sync and ingest Lambda deferred to **Phase 2** (PR-H2, PR-H2b). v1 Hermes uses Layer A tools + bundled skills without KB retrieval.

### Scope A — Principal briefing (EPS READ)

Hermes **corporate** profile is the interactive READ layer on top of EPS batch delivery.

```mermaid
sequenceDiagram
    participant P as Principal
    participant H as hermes-corporate
    participant S3 as corporate-ops S3
    participant M as propose_meta_directive tool

    P->>H: "What triggered red edge Malibu?"
    H->>S3: portfolio_snapshot — LATEST-EPS.json
    H->>P: Narrative from edges + eps_modality_route skill

    P->>H: "Draft reassignment to malibu for hero curation"
    H->>H: eps_modality_route — salience_l2?
    H->>M: build JSON mission draft (NOT enqueue)
    M->>P: Structured proposal + "Confirm to enqueue?"
    alt principal confirms
        P->>H: "Confirm mission {draft_id}"
        H->>H: SigV4 POST /missions with IAM auth
    else guidance only
        H->>P: 2/3 assistant guidance text
    end
```

**Integration points (S3 paths only):**

| EPS artifact | S3 URI | Hermes use |
|--------------|--------|------------|
| EPS snapshot | `s3://.../eps/LATEST-EPS.json` | `portfolio_snapshot` |
| Weekly HTML | `s3://.../eps/LATEST-EPS-WEEKLY.html` | `eps_weekly_html` |
| Modality config | Bundled `config/eps-modality-assistants.json` | `eps_modality_route` skill |
| Assistants logic | `src/harness/eps/assistants.py` | Ported to skill — not invoked at runtime from repo |

#### Mission proposal semantics (`propose_meta_directive`)

Hermes conversational path parallels `route_eps_reply.py` but does **not** replace it for email TACTILE.

```python
@tool("propose_meta_directive")
def propose_meta_directive(
    *,
    intent: Literal["revise", "from_scratch", "reassign"],
    reason: str,
    artifact_id: str | None = None,
    target_vertical: Literal["malibu", "harness"] = "harness",
) -> dict:
    """Build mission JSON via build_meta_directive_mission(intent=..., ...).
    Intent vocabulary matches harness/eps/reply.py and mission.schema.json meta_directive enum.
    Returns draft_id + mission payload. Does NOT enqueue.
    Enqueue only after principal explicit confirm in chat."""
```

| Step | Behavior |
|------|----------|
| 1. Draft | Hermes calls `propose_meta_directive` → persists draft to S3 → returns `draft_id`, mission JSON, G0/salience warnings |
| 2. Confirm | Principal says "confirm {draft_id}" → Hermes calls `enqueue_proposed_mission(draft_id)` |
| 3. Enqueue | `enqueue_proposed_mission` → SigV4 `POST /missions` with IAM authorizer + API resource policy (PR-H4b) |
| 4. Email path | `route_eps_reply.py` remains authoritative for EPS email TACTILE — unchanged |

**Intent allowlist (matches `route_eps_reply.py` / `schemas/mission.schema.json`):** `revise`, `from_scratch`, `reassign` only. Hermes `eps_modality_route` skill may surface guidance with `"action": "proceed"` or `"defer_tactile"` from `assistants.py` snapshot output — those are **not** enqueue intents.

**Conversational → intent mapping (Hermes skill, not tool allowlist):**

| Principal phrasing | Mapped intent |
|--------------------|---------------|
| "revise", "fix in place", "too long" | `revise` |
| "from scratch", "unsalvageable", "rewrite" | `from_scratch` |
| "reassign", "not your job", "wrong agent" | `reassign` |

**`target_vertical` rule (matches `route_eps_reply.py`):** Only `malibu` and `harness`. `reassign` always targets Malibu repo (`build_meta_directive_mission` branch). Default `harness` for `revise` / `from_scratch`. No `corporate` vertical — corporate ops work routes through Harness repo paths (`docs/handoff/`, `infra/hermes/`) via harness missions.

#### Mission draft store (`draft_id` lifecycle)

| Field | Value |
|-------|-------|
| **Storage** | `s3://markland-corporate-ops-100002491542/hermes/drafts/{draft_id}.json` |
| **TTL** | 24 hours — S3 lifecycle rule expires objects; bridge rejects confirm after `expires_at` |
| **Single-use** | `status: pending` → `enqueued` on confirm; second confirm returns 409 |
| **Session binding** | `session_id` + HMAC (`corporate/hermes/draft-hmac` secret) in draft; confirm must match active CF Access / SSM session |
| **Principal gate** | Only whitelisted principal chat sessions may call `enqueue_proposed_mission` |
| **Payload** | `{draft_id, session_id, mission_json, intent, created_at, expires_at, status}` |

PR-H4b acceptance: propose → confirm within TTL → SigV4 enqueue → draft marked `enqueued`; expired draft → 410; wrong session HMAC → 403; replay → 409.

#### Telegram plane (Phase 4 — deferred from v1)

`telegramConfigured: true` in `LATEST-CONNECTIVITY.json` refers to **Malibu placement** Telegram (fan HITL), not a corporate principal bot.

**v1:** SSM port-forward + Cloudflare Access web chat only (Rollout Phase 1–2).

**Phase 4 pattern (when enabled):** Cloudflare Tunnel / Worker proxy:

```
Telegram servers → CF Worker (validates X-Telegram-Bot-Api-Secret-Token)
                 → CF Tunnel → private ECS /v1/telegram/webhook
```

This satisfies G1: no unauthenticated Hermes **chat** API, while allowing Telegram's required public HTTPS entry at the CF edge with secret-token validation. Alternative: Telegram published IP CIDR allowlist on a minimal API GW route — documented in runbook, not v1 default.

#### HITL courier links (Phase 4 — deferred from v1)

**Current gaps (verified):**

- `sync_hitl_inbox.py` writes local `infra/LATEST-HITL-INBOX.json` only — not S3
- `eps_weekly.ps1` runs sync but does not publish inbox to S3
- `ops/js/hitl.js` renders list items with **no `mission_id` deep-link handler**
- `load_harness_hitl_inbox()` reads `harness_inbox_s3_uri` (default empty) from `config.py`

**Target deep link (after PR-H5 ships):**

```
https://ops.montgomerymarkland.com/hitl.html?source=hermes&mission_id={id}
```

**PR-H5 deliverables:**

1. `sync_hitl_inbox.py --publish-s3` → `s3://markland-corporate-ops-100002491542/ops/architecture/harness/LATEST-HITL-INBOX.json`
2. Green Lambda env `HARNESS_INBOX_S3_URI=s3://.../LATEST-HITL-INBOX.json`
3. `ops/js/hitl.js` — parse `URLSearchParams`, scroll/highlight `mission_id`
4. Hermes skill `hitl_courier_link(mission_id)` generates deep URL from S3 inbox

### Scope B — Malibu HUNT augment (not hot path)

Aligned with `LATEST-SESSION.json` `nextStep: PR-0-director-cuts-hero-curation-PR-3-PR-CR-2`.

| Use case | Hermes role (v1) | Blocked / deferred | Explicitly NOT |
|----------|-------------------|-------------------|----------------|
| Hero draft assist | Suggest SEO titles, facet copy from `malibu_catalog_meta` + corpus seed | — | Auto-publish hero |
| Post-CR-2 mining operator | **Blocked on PR-CR-2** — script does not exist | `character-ref-mine.mjs` planned, not shipped (`characterRefFactoryCompleted`: CR-0, CR-1 only) | Run mining; approve anchors |
| Scorecard anomaly narration | `malibu_scorecard_narrate` skill vs 60/40 doctrine using `fan_funnel`, `by_segment`, `conversion_score` | Requires PR-M2; uses `limit` not calendar window | Mutate DynamoDB |
| Character ops narration (v1 substitute) | Narrate character sheets via `malibu_catalog_meta` → `/ops/hermes/catalog/characters` | Until PR-CR-2 mining | — |
| Swarm segment brief draft | Read scorecard `by_segment`; draft text only | — | Enqueue `maliburoad-swarm-mission` |

**PR-M3 (malibu-ops green sidecar):** Deferred to **Phase 5**. Depends on PR-CR-2 for mining assist scope (OQ5).

### Scope C — Cross-repo continuity

| Artifact | S3 URI (Hermes tool) |
|----------|---------------------|
| Bootstrap | `bootstrap_manifest()` → `LATEST-BOOTSTRAP.json` |
| Malibu session | `session_pointer("malibu")` |
| Harness deploy | `harness_deploy_pointer()` |
| Mezzanine infra | `malibu_pointer("mezzanine_deploy")` — cluster/subnet ARNs for narration |
| Deploy reports | `malibu_pointer("mezzanine")`, spoke `LATEST-*-DEPLOY.json` |

### Hosting — ECS Fargate + EFS (corporate primary)

#### Deploy tooling decision

| Account | Existing pattern | Hermes v1 choice |
|---------|-----------------|------------------|
| Malibu green `371397508650` | PowerShell — `deploy-mezzanine-pipeline.ps1`, `aws ecs` CLI | Reuse for optional Phase 5 malibu-ops |
| Harness `725652782233` | Terraform with `assume_role_arn` | **Not** host corporate Hermes here |
| God `100002491542` | Corporate S3, EventBridge, SES; **no** Harness Terraform | **PowerShell primary** — `scripts/deploy-hermes-corporate.ps1` matching mezzanine precedent; minimal Terraform only if org mandates |

**Rationale:** God account has no `infra/terraform/` VPC module today. Mezzanine ECS precedent is PowerShell-deployed with pointer in `LATEST-*-DEPLOY.json`. PR-H1 ships `deploy-hermes-corporate.ps1` + pointer schema, not a full Terraform greenfield in god account unless network bootstrap PR discovers reusable VPC.

#### God account network prerequisites

**PR-H0a (network discovery/bootstrap) — blocks PR-H1:**

**Do not use** `maliburoad/infra/mezzanine-pipeline/LATEST-DEPLOY.json` for god VPC discovery — that file was overwritten with **green** account subnets (`371397508650`) during mezzanine migration. God legacy ARNs live in `GOD-ACCOUNT-ALLOWLIST.json` but subnet IDs are not in-repo.

**PR-H0a live discovery** (`scripts/discover-god-network.ps1` via `markland-deploy` in god `100002491542`):

```powershell
# 1. Confirm god legacy cluster still exists (optional reuse)
aws ecs describe-clusters --clusters maliburoad-mezzanine --region us-east-1

# 2. If cluster active: derive VPC from service network config
aws ecs describe-services --cluster maliburoad-mezzanine --services <service-name> --region us-east-1

# 3. Else: discover default VPC or create markland-corporate-vpc
aws ec2 describe-vpcs --filters "Name=owner-id,Values=100002491542"
aws ec2 describe-subnets --filters "Name=vpc-id,Values=<vpc-id>"

# 4. Persist — never copy from green LATEST-MEZZANINE-DEPLOY.json
# Output: infra/hermes/GOD-NETWORK-DISCOVERED.json
```

Optional: snapshot read-only `infra/mezzanine-pipeline/LATEST-DEPLOY-GOD-LEGACY.json` if god mezzanine is retired mid-project.

| Prerequisite | Source / action |
|--------------|-----------------|
| VPC ID | Live `aws ec2 describe-vpcs` in god account, or ECS service `networkConfiguration` from god `maliburoad-mezzanine` cluster |
| Private subnets | Minimum 2 across AZs from **god** discovery output — not green subnets |
| NAT gateway | Required for Bedrock + Secrets Manager + S3 egress from private tasks |
| Security group | `sg-markland-hermes` — egress 443 only; ingress none (SSM agent for ECS Exec) |
| EFS mount targets | One per AZ in private subnets; access point `/hermes` → container `/opt/data` |
| ECS Exec / SSM | Enable for principal SSM port-forward access |
| Credentials | Direct `markland-deploy` IAM user in god account (same as `publish-bootstrap.ps1`) — **not** cross-account assume from harness |
| Discovery artifact | `infra/hermes/GOD-NETWORK-DISCOVERED.json` — consumed by `deploy-hermes-corporate.ps1` |

**Pointer schema** (`infra/hermes/LATEST-DEPLOY.json` — matches mezzanine convention):

```json
{
  "deployedAt": "ISO8601",
  "god_account": "100002491542",
  "clusterArn": "arn:aws:ecs:us-east-1:100002491542:cluster/markland-hermes",
  "serviceArn": "arn:aws:ecs:...:service/markland-hermes/markland-hermes-corporate",
  "taskDefinitionArn": "arn:aws:ecs:...:task-definition/markland-hermes-corporate:N",
  "efsFileSystemId": "fs-...",
  "subnetIds": ["subnet-..."],
  "securityGroupId": "sg-...",
  "image": "100002491542.dkr.ecr.us-east-1.amazonaws.com/markland-hermes-agent:latest",
  "mcpBridgePort": 8080,
  "published_to_s3": "s3://markland-corporate-ops-100002491542/ops/architecture/hermes/corporate/LATEST-DEPLOY.json"
}
```

| Resource | Corporate (`hermes-corporate`) |
|----------|-------------------------------|
| Cluster | `markland-hermes` (new, god) |
| Task CPU/Mem | 1 vCPU / 2 GB |
| Storage | EFS `markland-hermes-data` → `/opt/data` |
| LLM | Bedrock SigV4 |
| Ingress (v1) | SSM port forward + Cloudflare Access to `/v1/chat` |
| Logs | `/markland/hermes/corporate` |

**DNS/TLS (PR-H1b):** `hermes-internal.marklandmakato.one` — Cloudflare Access app + origin to ECS via Tunnel. Required before PR-H3 weekly HTML link.

### RINX isolation — enforced boundaries

Unchanged in intent; strengthened in tool contract (see `rinx_status_pointer` above). Corporate ECS task env must not include `RINX_ROOT`, `RINX_REPO`, or any path to `C:\dev\rinx`.

### What stays bespoke

| System | Owner | Reason |
|--------|-------|--------|
| `makato-harness-mission-dag` SFN | Harness | G0 gates, irreversible commits |
| `maliburoad-swarm-mission` | Malibu green | HITL placement + measure loop |
| Fan API (`POST /fan/jobs`) | Malibu Lambda | Hot path latency |
| `place-workflow.asl.json` | Malibu | SES/X/Telegram execution |
| `route_eps_reply.py` | Harness | Email TACTILE authoritative parser |

---

## API / Interface Changes

### New — Hermes MCP bridge (embedded in ECS task)

```typescript
interface MachineTruthTools {
  portfolio_snapshot(): Promise<EpsSnapshot>;
  eps_weekly_html(): Promise<string>;
  malibu_pointer(name: MalibuPointerName): Promise<JsonObject>;
  malibu_scorecard(opts?: { limit?: number }): Promise<Scorecard>;
  malibu_catalog_meta(): Promise<CatalogMeta>;
  harness_deploy_pointer(): Promise<JsonObject>;
  bootstrap_manifest(): Promise<BootstrapJson>;
  session_pointer(vertical: 'malibu' | 'harness'): Promise<SessionJson>;
  rinx_status_pointer(): Promise<RinxEpsNode>;
}

interface MissionTools {
  propose_meta_directive(opts: ProposeMetaDirectiveInput): Promise<MissionDraft>;
  enqueue_proposed_mission(draftId: string): Promise<EnqueueResult>;  // principal confirmed only
}

interface CorpusTools {
  corpus_search(query: string, vertical: Vertical, k?: number): Promise<Chunk[]>;  // Phase 2
  corpus_ingest_status(): Promise<IngestJobStatus[]>;  // Phase 2
}
```

### New — Hermes HTTP internal API (MCP bridge)

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| `POST` | `/v1/chat` | CF Access JWT | Principal message turn |
| `GET` | `/v1/health` | Private SG only | ECS health check |
| `POST` | `/v1/telegram/webhook` | CF Worker + secret token | Phase 4 only |
| `GET` | `/v1/memory` | CF Access JWT | Read MEMORY.md (audit) |

### New — Malibu authenticated Hermes routes (PR-M2 — blocks scorecard tools)

```python
# services/api/app/main.py — new router, NOT replacing public /ops/scorecard
@app.get("/ops/hermes/scorecard")
def hermes_scorecard(
    limit: int = Query(500, ge=1, le=2000),
    tubi_weight: float | None = Query(None, ge=0, le=1),
    amazon_weight: float | None = Query(None, ge=0, le=1),
    authorization: str = Header(..., alias="X-Markland-Hermes-Token"),
):
    verify_hermes_service_token(authorization)  # constant-time compare vs SM secret
    events = list_events(limit=limit)  # last N events — no calendar window filter in v1
    weights = _optional_weights(tubi_weight, amazon_weight)
    return {**compute_scorecard(events, weights=weights), "limit": limit, "semantics": "last_n_events"}

@app.get("/ops/hermes/catalog/hero")
def hermes_catalog_hero(authorization: str = Header(...)):
    verify_hermes_service_token(authorization)
    return hero_summary()

@app.get("/ops/hermes/catalog/enrichment/summary")
def hermes_enrichment_summary(authorization: str = Header(...)):
    verify_hermes_service_token(authorization)
    return enrichment_summary()

@app.get("/ops/hermes/catalog/characters")
def hermes_catalog_characters(authorization: str = Header(...)):
    verify_hermes_service_token(authorization)
    return list_characters()
```

**Cross-account path:** Corporate Hermes task calls green API **directly** over HTTPS with service token stored in `corporate/hermes/malibu-api-token` (god Secrets Manager). No scorecard mirror to corporate S3 in v1 — live API is authoritative.

**Threat:** Public `/ops/scorecard` remains unauthenticated until separate security hardening PR; Hermes **must not** use it. PR-M2 adds dedicated authenticated routes.

### New — Harness mission API auth (PR-H4b — blocks enqueue)

```hcl
# infra/terraform/apigateway.tf — addition (harness account 725652782233)

resource "aws_apigatewayv2_authorizer" "iam" {
  api_id           = aws_apigatewayv2_api.harness.id
  authorizer_type  = "AWS_IAM"
  identity_sources = ["$request.header.Authorization"]
  name             = "harness-iam-authorizer"
}

resource "aws_apigatewayv2_route" "post_missions" {
  api_id             = aws_apigatewayv2_api.harness.id
  route_key          = "POST /missions"
  authorization_type = "AWS_IAM"
  authorizer_id      = aws_apigatewayv2_authorizer.iam.id
  target             = "integrations/${aws_apigatewayv2_integration.enqueue.id}"
}

# Cross-account: god corporate role must be trusted on the API resource policy
resource "aws_apigatewayv2_api" "harness" {
  # ... existing ...
  # attach policy via aws_apigatewayv2_api policy document:
}

# Equivalent policy JSON (PR-H4b):
# {
#   "Version": "2012-10-17",
#   "Statement": [{
#     "Effect": "Allow",
#     "Principal": { "AWS": "arn:aws:iam::100002491542:role/markland-hermes-corporate-role" },
#     "Action": "execute-api:Invoke",
#     "Resource": "arn:aws:execute-api:us-east-1:725652782233:<api-id>/$default/POST/missions"
#   }]
# }
```

**Cross-account SigV4 requirements (both sides):**

| Side | Account | Policy |
|------|---------|--------|
| **Identity** | God `100002491542` | `markland-hermes-corporate-role` → `execute-api:Invoke` on harness API stage ARN |
| **Resource** | Harness `725652782233` | API Gateway resource policy allows god role on `POST /missions` only |

`enqueue_proposed_mission` signs with SigV4 (`service=execute-api`, `region=us-east-1`). PR-H4b integration tests: god role POST → 202; unsigned POST → 403; wrong account role → 403.

### Extended — EPS weekly HTML (PR-H3 — after PR-H1b DNS)

```html
<section id="hermes-read">
  <p>Interactive READ: open corporate Hermes (Cloudflare Access).</p>
  <a href="https://hermes-internal.marklandmakato.one/chat?context=eps-{brief_id}">Open Hermes session</a>
</section>
```

### Extended — `publish-malibu-spokes.ps1` (PR-M1)

```powershell
@{ Local = "infra\green\LATEST-MEZZANINE.json"; Remote = "LATEST-MEZZANINE.json" },
@{ Local = "infra\green\LATEST-MEZZANINE-DEPLOY.json"; Remote = "LATEST-MEZZANINE-DEPLOY.json" },
@{ Local = "infra\green\LATEST-PLACE-WORKFLOW.json"; Remote = "LATEST-PLACE-WORKFLOW.json" }
```

### Unchanged — Harness mission JSON schema

`build_meta_directive_mission()` output shape unchanged. Hermes adds proposal + confirm gate before SigV4 enqueue.

---

## Data Model Changes

### S3 layout (corporate ops bucket)

```
markland-corporate-ops-100002491542/
  ops/architecture/
    eps/                                    # existing
    malibu/                                 # existing + PR-M1 feeds
    harness/
      LATEST-HITL-INBOX.json                # NEW — PR-H5
    hermes/
      corporate/
        LATEST-DEPLOY.json
        LATEST-STATUS.json
        config.json                         # runtime flags — see Feature flags
      workspace/
      drafts/{draft_id}.json                # Mission propose/confirm — 24h TTL (PR-H4b)
      corpus/                               # Phase 2
      audit/tool_calls/{date}.jsonl
```

### Secrets Manager (god account)

| Secret | Contents |
|--------|----------|
| `corporate/hermes/bedrock` | Model ID, region |
| `corporate/hermes/malibu-api-token` | Service token for `/ops/hermes/*` |
| `corporate/hermes/cf-access` | CF Access service token |
| `corporate/hermes/telegram-bot-token` | Phase 4 |
| `corporate/hermes/memory-approval` | HMAC for MEMORY write approval |
| `corporate/hermes/draft-hmac` | HMAC key for mission draft session binding (PR-H4b) |

### Bedrock Knowledge Base — Phase 2 only

Deferred with PR-H2 / PR-H2b. PointerChanged → ingest trigger in PR-H2b.

---

## Alternatives Considered

(Unchanged — see rev. 0. Four alternatives with reject rationale remain valid.)

---

## Security & Privacy Considerations

### Threat model (updated)

| Threat | Severity | Mitigation |
|--------|----------|------------|
| Unauthenticated Hermes chat API | Critical | CF Access on `/v1/chat`; private ECS |
| Unauthenticated `POST /missions` enqueue | **Critical (existing)** | **PR-H4b** IAM authorizer; Hermes SigV4 only after principal confirm |
| Public Malibu `/ops/scorecard` exposure | **Critical (existing)** | Hermes uses `/ops/hermes/scorecard` only; separate hardening backlog |
| Hermes prompt-injected mission propose | High | S3 draft store + session HMAC + explicit confirm; intent allowlist `revise/from_scratch/reassign` |
| Cross-account mission enqueue denied | High | API GW resource policy + god role identity policy (PR-H4b) |
| RINX data exfiltration | Critical | `rinx_status_pointer` S3-only; no `234617061633` IAM |
| Telegram webhook forgery | Medium | Secret-token header at CF Worker; Phase 4 |
| Bedrock cost runaway | Medium | Token budget; CloudWatch alarm |

### AuthN / AuthZ summary

| Path | Auth |
|------|------|
| Principal → Hermes `/v1/chat` | Cloudflare Access JWT |
| Principal → Hermes (v1 fallback) | SSM port-forward + localhost |
| Hermes → corporate S3 | Task role `markland-hermes-corporate-role` |
| Hermes → Malibu API | `X-Markland-Hermes-Token` on `/ops/hermes/*` |
| Hermes → Harness enqueue | SigV4 IAM on `POST /missions` after confirm |
| Telegram → Hermes (Phase 4) | CF Worker secret token → Tunnel |

---

## Observability

(Unchanged from rev. 0 with addition: audit JSONL mandatory for all MCP tool calls.)

---

## Rollout Plan

### Phase 0 — Dev laptop + S3 tool validation (1 week)

- Local MCP bridge against live S3 via `markland-deploy`
- All Layer A tools fetch S3 URIs (not local paths)
- `rinx_status_pointer` unit tests with fixture EPS JSON

### Phase 1 — Corporate infra + runtime (3 weeks)

- PR-H0a network bootstrap, PR-H0 tools, PR-M2 Malibu auth routes
- PR-H0.5 container + MCP bridge + Bedrock smoke
- PR-H1 PowerShell deploy + PR-H1b DNS/TLS
- SSM-only principal access; **no Telegram**

### Phase 2 — EPS integration + corpus seed (2–3 weeks)

- PR-M1 spoke feeds, PR-H4 modality skill, PR-H3 weekly link
- PR-H4b mission auth + `propose_meta_directive`
- PR-H2 / PR-H2b Bedrock KB (optional trim if timeline pressure)

### Phase 3 — MEMORY distillate (1 week)

- PR-H6 with **SSM/CF Access approval** (not Telegram-dependent)
- Telegram approval callback added in Phase 4

### Phase 4 — Telegram + HITL courier (2 weeks)

- PR-H5: CF Tunnel webhook, inbox S3 publish, `hitl.js` deep links

### Phase 5 — malibu-ops green sidecar (2 weeks, optional)

- PR-M3 after PR-CR-2 for mining assist scope

### Feature flags (consolidated)

**Loader:** MCP bridge reads `corporate/hermes/config.json` (runtime) merged with `config/eps-delivery.json` (EPS-adjacent). EPS-adjacent flags win for weekly script; runtime flags win for container behavior.

| Flag | Default | Location | Consumer |
|------|---------|----------|----------|
| `hermes_corporate_enabled` | `false` | `corporate/hermes/config.json` | MCP bridge / ECS desired count |
| `hermes_eps_weekly_link` | `false` | `config/eps-delivery.json` | `send_eps_weekly_brief.py` |
| `hermes_malibu_ops_enabled` | `false` | `corporate/hermes/config.json` | Phase 5 only — **removed from** `LATEST-STATUS.json` to avoid triple-source conflict |
| `hermes_telegram_enabled` | `false` | `corporate/hermes/config.json` | Phase 4 webhook |
| `hermes_kb_enabled` | `false` | `corporate/hermes/config.json` | Phase 2 KB sync |

**Conflict rule:** EPS weekly reads `eps-delivery.json` only for `hermes_eps_weekly_link`. All other flags from `corporate/hermes/config.json`. PR-H1 creates seed `config.json`; PR-H3 documents merge in `send_eps_weekly_brief.py` header.

### Rollback

1. Set `hermes_corporate_enabled: false` in S3 config.
2. Scale ECS service to 0.
3. EPS weekly omits Hermes section (`hermes_eps_weekly_link: false`).
4. EFS preserved; fan path and Harness missions unaffected.

---

## Open Questions

| # | Question | Status | Resolution |
|---|----------|--------|------------|
| ~~OQ1~~ | God vs harness hosting | **Decided** | God `100002491542` — see Key Decisions |
| OQ2 | Bedrock model: Claude 3.5 Sonnet vs Hermes 3? | Open | Claude v1; Hermes 3 eval in Phase 0 |
| OQ3 | Telegram vs Signal for principal mobile? | Open | Telegram at Phase 4; SSM/CF v1 |
| OQ4 | Gmail vs SES ingest? | Open | SES only v1 |
| OQ5 | malibu-ops same cluster as mezzanine? | Open — **Phase 5 gate** | Default: separate `maliburoad-hermes` cluster |
| OQ6 | Hindsight vs Bedrock KB? | Open — **Phase 2 gate** | Bedrock KB default; Hindsight v2 eval |

---

## References

(Unchanged from rev. 0.)

---

## Key Decisions

| Decision | Rationale |
|----------|-----------|
| **Promote Hermes to corporate ECS+Fargate+EFS in god account `100002491542`** | Corporate S3/EventBridge already in god per `GOD-ACCOUNT-ALLOWLIST.json`; **OQ1 closed** |
| **PowerShell deploy for god account, not Harness Terraform** | Matches mezzanine precedent; god has no VPC terraform module |
| **Greenfield MCP bridge + custom image overlay** | Zero existing hermes code; upstream image lacks Markland tools |
| **Layer A tools use S3 URIs only — never local repo paths** | Corporate ECS cannot read `C:\dev\...` |
| **`rinx_status_pointer` reads S3 EPS node only** | Decoupled from `build_snapshot()` local RINX path |
| **PR-M2 blocks scorecard tools; PR-H4b blocks mission enqueue** | Existing APIs are public — must harden before Hermes |
| **Mission intents: `revise`, `from_scratch`, `reassign` only** | Matches `reply.py`, `mission.schema.json`; `proceed`/`defer` are guidance-only |
| **S3 mission draft store with 24h TTL + session HMAC** | Prompt-injection gate before SigV4 enqueue |
| **Cross-account SigV4: identity + API resource policy** | God role → harness `POST /missions`; authorizer alone insufficient |
| **Scorecard v1 uses `limit` not `window_days`** | Matches `list_events(limit)` — calendar window deferred to v2 GSI |
| **God VPC via live AWS discovery (PR-H0a)** | Green `LATEST-DEPLOY.json` has green subnets — not authoritative for god |
| **`propose_meta_directive` + principal confirm before enqueue** | Parallel to `route_eps_reply.py` without bypassing G0 |
| **Telegram + HITL courier deferred to Phase 4** | G1 conflict with private-only; inbox S3 mirror not shipped |
| **v1 trim: no KB, no malibu-ops** | Realistic 10–12 week timeline |
| **Vertical alias map** | Resolves `malibu_road` vs `maliburoad` vs `malibu` naming |
| **AgentCore deferred to v2** | Reduces v1 risk |

---

## PR Plan

| Order | PR | Repo | Components | Depends | Description |
|-------|-----|------|------------|---------|-------------|
| 1 | **PR-H0** | harness | `src/harness/hermes/tools/machine_truth.py`, `config/hermes-vertical-aliases.json`, `tests/test_hermes_machine_truth.py` | — | **All** read tools; S3 fixture tests; `rinx_status_pointer` IAM assertions |
| 2 | **PR-M2** | maliburoad | `main.py`, `config.py`, `tests/test_hermes_routes.py` | — | `/ops/hermes/scorecard?limit=`, `/catalog/hero`, `/catalog/enrichment/summary`, `/catalog/characters` |
| 3 | **PR-H0a** | harness | `scripts/discover-god-network.ps1`, `infra/hermes/GOD-NETWORK-DISCOVERED.json` | — | Live god-account VPC/subnet discovery — **not** green mezzanine pointer |
| 4 | **PR-H0.5** | harness | `docker/hermes-agent/Dockerfile`, `mcp_bridge.py`, `entrypoint.sh`, `skills/`, smoke test | PR-H0, PR-M2 | Container + MCP bridge + Bedrock smoke |
| 5 | **PR-H1** | harness | `scripts/deploy-hermes-corporate.ps1`, `infra/hermes/LATEST-DEPLOY.json`, IAM policy JSON | PR-H0a, PR-H0.5 | God ECS cluster, EFS, task def — **PowerShell** |
| 6 | **PR-H1b** | harness | Cloudflare Access app, Tunnel config, `hermes-internal.marklandmakato.one` | PR-H1 | DNS/TLS for chat UI + weekly link |
| 7 | **PR-M1** | harness | `scripts/publish-malibu-spokes.ps1` | — | Mirror mezzanine, mezzanine_deploy, place_workflow |
| 8 | **PR-H4** | harness | `skills/eps_modality_route.md`, port of `assistants.py` | PR-H0 | Modality routing skill |
| 9 | **PR-H4b** | harness | `apigateway.tf` IAM authorizer + **API resource policy**, `propose_meta_directive`/`enqueue_proposed_mission`, S3 draft store, god task role policy, tests from `test_eps_reply.py` | PR-H0.5, PR-H1 | Cross-account SigV4; intents `revise/from_scratch/reassign`; draft TTL |
| 10 | **PR-H3** | harness | `send_eps_weekly_brief.py`, `eps-delivery.json`, seed `corporate/hermes/config.json` | PR-H1b | Weekly Hermes link; flag loader |
| 11 | **PR-H2** | harness | S3 corpus layout, ingest Lambda scaffold | PR-H1 | **Phase 2** — KB optional |
| 12 | **PR-H2b** | harness | EventBridge rule PointerChanged → ingest | PR-H2 | **Phase 2** KB sync trigger |
| 13 | **PR-H6** | harness | MEMORY distillate skill, SSM/CF approval script | PR-H1 | Approval via CF Access v1; Telegram in H5 |
| 14 | **PR-H5** | harness + maliburoad | `sync_hitl_inbox.py` S3 publish, `hitl.js` deep link, CF Tunnel webhook | PR-H1b, PR-H4 | **Phase 4** Telegram + HITL courier |
| 15 | **PR-M3** | maliburoad | `deploy-hermes-ops-green.ps1` | PR-H1, PR-M2, **PR-CR-2** | **Phase 5** malibu-ops; mining assist blocked until CR-2 |
| 16 | **PR-H7** | both | `docs/runbooks/HERMES-CORPORATE-OPS.md`, `AGENTS.md` | PR-H4b | Runbook, rollback, RINX deny list |

**Merge sequence:**

```
PR-H0 → PR-M2 → PR-H0a → PR-H0.5 → PR-H1 → PR-H1b
  ∥ PR-M1
→ PR-H4 → PR-H4b → PR-H3
→ [Phase 2: PR-H2 → PR-H2b]
→ PR-H6
→ [Phase 4: PR-H5]
→ [Phase 5: PR-M3 after PR-CR-2]
→ PR-H7
```

**Estimated timeline:** **10–12 weeks** calendar for v1 (Phases 0–3). Phases 4–5 add 4+ weeks. Prior 6–8 week estimate was optimistic given greenfield runtime + API auth + god networking.