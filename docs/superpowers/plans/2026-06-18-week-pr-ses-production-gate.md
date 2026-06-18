# Week PR — SES production gate (defer stack until live)

| Field | Value |
|-------|-------|
| **Date** | 2026-06-18 |
| **Status** | Approved deferral — implement this week only |
| **Branch** | `pr-11-fan-catalog-design` → `pr-week-ses-production-gate` |
| **Account** | Green `371397508650` |
| **Parent** | `2026-06-18-phase-1b-placement-live-pr.md` |

## Decision

**All placement, swarm, and EPS outbound work defers until SES production is live.**

SES is the shared communications substrate for:

- Malibu HITL placement (staff email channel)
- Makato EPS weekly brief (principal inbox)
- Future review-advocacy nudges

X and Telegram remain **dry-run/stub** until `ses:sent:*` is verified in green with HITL test bundle.

## In scope this week (PR stack)

| PR | Scope | Exit criterion |
|----|-------|----------------|
| **PR-SES-a** | Domain `marklandmakato.one` — DKIM/SPF/DMARC verified in SES (green + corporate if split) | SES console: domain identity **Verified** |
| **PR-SES-b** | `scripts/sync-placement-secrets.ps1` → Lambda env: `SES_FROM`, `SES_RECIPIENTS`, `SES_REPLY_TO` | `GET /place/status` → `email.configured: true` |
| **PR-SES-c** | Ops `hitl.html` — `placement_mode=live` toggle with confirmation (email channel only) | Principal can flip live; X/Telegram disabled in UI |
| **PR-SES-d** | HITL test bundle → live SES send to principal CC list | `placement_results.email` starts with `ses:sent:` |
| **PR-SES-e** | EPS ingest hook — log send to `maliburoad-events` + optional Harness mission ref | Scorecard secondary track event `placement_ses_live` |
| **PR-SES-f** | Docs + `LATEST-SESSION.json` deferrals updated | This file + session pointer committed |

## Explicitly deferred (until SES production live)

| Item | Vertical | Reason |
|------|----------|--------|
| PR-1b-d X live post | Malibu | Public channel; needs proven comms + reputation baseline |
| PR-1b-e Telegram live | Malibu | Same |
| Agentic swarm Phase 1 deploy | Malibu | Success criterion includes SES send in mission loop |
| EPS weekly email pipeline (SES send) | Harness | Shares `marklandmakato.one`; warm domain on Malibu HITL first |
| X + Telegram `placement_mode=live` | Malibu | Gated behind SES exit |
| Campaign mode (non-test bundles) | Malibu | HITL + EPS TACTILE after first live send |
| Blue stack teardown | Corporate | Irreversible — separate HITL gate |
| RINX Phase 3 migration | RINX | Blocked on Malibu corporate sign-off |
| PR-11h v2 Pika | Malibu | Fan metrics gate per UX reevaluation |
| Full 886 LLM enrichment batch | Malibu | Ops Enrichment tab first |

## HITL

- First live send: **test bundle only** → `montgomery@marklandmakato.one` + CC list
- EPS TACTILE card fires on first `ses:sent:*` (Harness `must_decide` ingest)
- No autonomous email — `committed` bundle status required

## Verify

```powershell
cd services/api && python -m pytest tests/test_adapters.py tests/test_hitl.py -q
# After deploy:
curl https://api.montgomerymarkland.com/place/status
# Approve test bundle in ops hitl → confirm ses:sent: in placement_results
```

## Unblocks when done

1. Phase 1b remainder (X, Telegram)
2. Agentic swarm Phase 1 end-to-end mission
3. Harness EPS weekly email production send
4. Principal campaign mode for cult-indie segment tests