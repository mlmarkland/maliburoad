# Week PR — SES production gate

| Field | Value |
|-------|-------|
| **Date** | 2026-06-18 |
| **Status** | **Complete** — dual SES exit verified 2026-06-18; account production access 2026-06-24 |
| **Branch** | `pr-11-fan-catalog-design` → `pr-week-ses-production-gate` |
| **Account** | Green `371397508650` · SES reputation plane god `100002491542` |
| **Parent** | `2026-06-18-phase-1b-placement-live-pr.md` |

## Decision

**All placement, swarm, and EPS outbound work deferred until SES production is live.**

SES is the shared communications substrate for:

- Malibu HITL placement (staff email channel)
- Makato EPS weekly brief (principal inbox)
- Future review-advocacy nudges

X and Telegram remain **dry-run/stub** until `ses:sent:*` is verified in green with HITL test bundle.

## Account production access (2026-06-24)

Amazon approved **production sending** on the Markland corporate root (god account `100002491542`):

| Quota | Value |
|-------|-------|
| Max sends / 24h | **50,000** |
| Max send rate | **14 / second** |
| Domain | `marklandmakato.one` |
| Canonical status | `markland-makato-harness/docs/handoff/SES-PRODUCTION-STATUS.json` |

Dual exit (2026-06-18) proved cross-account + EPS paths; production access removes the **account-level sandbox** limit (unverified recipients, low volume). Use full To+CC for EPS weekly (`eps_weekly.ps1 -Send`).

## Dual SES exit (week gate)

Week is **not** complete until **both**:

1. **Malibu placement** — HITL test bundle → `placement_results.email` starts with `ses:sent:`
2. **Harness EPS** — `pwsh scripts/eps_weekly.ps1 -Send` succeeds (prefer over `send_eps_principal_only.py`)

Shared reputation plane: domain `marklandmakato.one` verified in **god account** `100002491542`; Malibu green Lambda uses **cross-account role** `maliburoad-ses-sender` (`scripts/setup-ses-cross-account.ps1`).

## Connectivity stack (shipped with week PR)

| # | Component | Path |
|---|-----------|------|
| 1 | EventBridge bus | `markland-corporate-events` · `scripts/setup_corporate_eventbridge.ps1` |
| 2 | Pointer publisher | `maliburoad/scripts/publish-pointer-event.ps1` |
| 3 | EPS rebuild on event | `markland-makato-harness/scripts/on_pointer_changed.py` |
| 4 | Truth-lag SLA 24h | `harness/eps/connectivity.py` → `must_decide` |
| 5 | Green pointer ingest | `LATEST-PHASE2.json` + `LATEST-STATUS.json` in `build_eps_snapshot` |
| 6 | Corporate sync | `scripts/sync_corporate_aws_from_malibu.py` |
| 7 | L5 scope collision | `scripts/check_migration_scope_collision.py` |
| 8 | Reassign → Malibu repo | `route_eps_reply.py` + `build_meta_directive_mission` |
| 9 | Conversion loop | `placement_ses_live` event → `mission_priority_score` |
| 10 | Harness HITL inbox UI | `ops/hitl.html` · `GET /ops/connectivity/harness-inbox` |

## In scope this week (PR stack)

| PR | Scope | Exit criterion |
|----|-------|----------------|
| **PR-SES-a** | Domain `marklandmakato.one` — verified in god SES (DKIM/SPF/DMARC) | SES console: **Verified** · `infra/AWS-INVENTORY.json` |
| **PR-SES-a2** | Cross-account SES role `maliburoad-ses-sender` | `scripts/setup-ses-cross-account.ps1` |
| **PR-SES-b** | `scripts/sync-placement-secrets.ps1` → Lambda env + `SES_CROSS_ACCOUNT_ROLE_ARN` | `GET /place/adapters/status` → email configured |
| **PR-SES-c** | Ops `hitl.html` — `placement_mode=live` toggle with confirmation (email channel only) | Principal can flip live; X/Telegram disabled in UI |
| **PR-SES-d** | HITL test bundle → live SES send to principal CC list | `placement_results.email` starts with `ses:sent:` |
| **PR-SES-e** | EPS ingest hook — log send to `maliburoad-events` + optional Harness mission ref | Scorecard secondary track event `placement_ses_live` |
| **PR-SES-f** | Docs + `LATEST-SESSION.json` deferrals updated | This file + session pointer committed |

## Formerly deferred (until SES production live) — status 2026-06-24

| Item | Vertical | Was blocked by | Current status |
|------|----------|----------------|----------------|
| PR-1b-d X live post | Malibu | Reputation baseline | **Shipped** — `x:posted:2068149692651720893` (2026-06-20) |
| PR-1b-e Telegram live | Malibu | Same | **Shipped** — `telegram:sent:5` (2026-06-20) |
| Agentic swarm Phase 1 deploy | Malibu | SES in mission loop | **Shipped** — smoke 2026-06-20 |
| EPS weekly email pipeline (SES send) | Harness | Shared domain warm-up | **Unblocked** — use full CC; schedule weekly |
| X + Telegram `placement_mode=live` | Malibu | SES exit gate | **Live** — `placementMode: live` |
| Campaign mode (non-test bundles) | Malibu | HITL after first send | **Unblocked SES** — Principal HITL for first campaign |
| Blue stack teardown | Corporate | Irreversible HITL | Still deferred (not SES) |
| RINX Phase 3 migration | RINX | Malibu sign-off | Still deferred (not SES) |
| PR-11h v2 Pika | Malibu | Fan metrics gate | Still deferred (not SES) |
| Full 886 LLM enrichment batch | Malibu | Ops tab first | Still deferred (not SES) |

## Still separate: Malibu D2C email plane

Fan newsletters on `montgomerymarkland.com` (green account native SES) remain **not configured** — see `infra/green/EMAIL-PLANES.json` → `malibu_d2c`. Corporate plane on `marklandmakato.one` is production-ready.

## HITL

- First live send: **test bundle only** → `montgomery@marklandmakato.one` + CC list
- EPS TACTILE card fires on first `ses:sent:*` (Harness `must_decide` ingest)
- No autonomous email — `committed` bundle status required
- Campaign mode: Principal approval before non-test audience bundles

## Verify

```powershell
cd services/api && python -m pytest tests/test_adapters.py tests/test_hitl.py -q
# After deploy:
curl https://api.montgomerymarkland.com/place/status
# Approve test bundle in ops hitl → confirm ses:sent: in placement_results
```

## Unblocks when done

1. ~~Phase 1b remainder (X, Telegram)~~ — shipped 2026-06-20
2. ~~Agentic swarm Phase 1 end-to-end mission~~ — shipped 2026-06-20
3. Harness EPS weekly email production send with full CC — **ready** (quota 50k/day)
4. Principal campaign mode for cult-indie segment tests — **SES unblocked**; HITL remains