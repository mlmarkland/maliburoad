# PR Plan — Phase 1b Placement Live (near-term)

| Field | Value |
|-------|-------|
| **Date** | 2026-06-18 |
| **Status** | Ready to implement |
| **Parent** | `docs/superpowers/specs/2026-06-14-genai-hitl-placement-design.md` |
| **Account** | Green `371397508650` |

## Goal

Wire **live** placement for tier-0 HITL channels after principal approves a bundle: **X**, **SES email**, **Telegram**. Instagram/YouTube remain stub.

## PR stack

| PR | Scope | Exit |
|----|-------|------|
| **PR-1b-a** | Secrets sync: `SES_*`, `X_BEARER`, `TELEGRAM_*` via `sync-placement-secrets.ps1` → Lambda env | Adapters report `configured: true` |
| **PR-1b-b** | `placement_mode=live` gate + ops toggle on hitl.html | Dry-run → live switch with confirmation |
| **PR-1b-c** | SES domain `marklandmakato.one` verified send test | `ses:sent:*` in placement_results |
| **PR-1b-d** | X live post smoke (HITL test bundle only) | `x:posted:*` |
| **PR-1b-e** | Telegram channel post smoke | `telegram:sent:*` |
| **PR-1b-f** | Step Functions `PlaceWorkflow` stub → sequential adapter invoke | Bundle audit trail in DynamoDB |

## HITL

- No autonomous publish — `committed` status required
- Test bundles only until principal enables campaign mode
- EPS TACTILE card for first live send

## Verify

```powershell
cd services/api && python -m pytest tests/test_adapters.py tests/test_hitl.py -q
```