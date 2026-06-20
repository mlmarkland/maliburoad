# PR Plan — OPS Publishable HITL

| Field | Value |
|-------|-------|
| **Date** | 2026-06-20 |
| **Status** | Ready to implement |
| **Parent** | `docs/superpowers/specs/2026-06-20-ops-publishable-hitl-design.md` |
| **Account** | Green `371397508650` |

## Goal

Staff-pick fan creations (full A/V viewport) and team assets → **Approve & Push** with **media-aware** X, Telegram, SES (enriched + basic email). Fan BYOK for power users in a follow-on fan slice.

---

## Phase A — Fan amplification + OPS viewport (P0)

| PR | Scope | Exit |
|----|-------|------|
| **PR-OPS-1** | Bundle schema: `assets[]`, `provenance`, `source_ref`, `attribution`, `channel_payloads` (dual-read `captions`) | Pytest hitl + serialize |
| **PR-OPS-2** | `GET /ops/fan-jobs` + `GET /ops/fan-jobs/{id}/preview` — 30d paginated, integrity filter | API returns thumb + video metadata |
| **PR-OPS-3** | `POST /place/bundles/from-fan-job` — staff pick | `pending_review` bundle with assets |
| **PR-OPS-4** | HITL UI: fan gallery tab + **media viewport** (video audio, timeline scrub) | Operator can review A/V before feature |
| **PR-OPS-5** | HITL compose: adapter-parallel fields (X 280, TG, email subject/body/enriched) + attribution toggle | Matches §4.2 |
| **PR-OPS-6a** | X adapter: media upload + tweet | `x:posted` with image/video |
| **PR-OPS-6b** | Telegram: sendPhoto/sendVideo | `telegram:sent` with media |
| **PR-OPS-6c** | SES: multipart plain + HTML enriched (share link + inline/linked media) | `ses:sent`; clients pick rendering |
| **PR-OPS-7** | Retry failed channels on placed bundles (`:error:`) | Ops Retry Push |
| **PR-OPS-8** | `fan_share_click` requires `fan_job_id` in share-sheet.js | Events for attribution v2 |

**Phase A exit:** Operator staff-picks fan clip → scrubs in viewport → edits per-channel payloads → Approve & Push → live rich post on X/TG; email arrives enriched + plain.

---

## Phase B — Team ingest + fan BYOK (P1)

| PR | Scope | Exit |
|----|-------|------|
| **PR-OPS-9** | `POST /place/bundles/from-asset` — manual team attach | MROPSTEAM bundle without worker |
| **PR-OPS-10** | HITL “Team create” — pick catalog still / S3 output | Team path in UI |
| **PR-OPS-11** | Fan Advanced BYOK: `POST /fan/integrations` + Studio Advanced UI (power users only) | Gen uses fan key when set; Quick unchanged |
| **PR-OPS-12** | `POST /place/bundles/from-creative-job` when creative workers emit outputs | Remix → HITL |

---

## Phase C — Agentic Thin HITL + swarm (P2)

| PR | Scope | Exit |
|----|-------|------|
| **PR-OPS-13** | Agent draft bundles (`provenance: agent_draft`) + Thin HITL diff UI | Approve agent proposal |
| **PR-OPS-14** | Swarm bundles → unified schema + assets | Craft hooks attach media |
| **PR-OPS-15** | Attribution v2: resolve handle from share events | `via a fan @handle` |
| **PR-OPS-16** | Rejection → agent feedback event | Retrain loop stub |

---

## Verify

```powershell
cd services/api && python -m pytest tests/test_hitl.py tests/test_adapters.py tests/test_fan.py -q

# Manual
# 1. Complete fan video job in Studio (with audio)
# 2. OPS fan gallery — scrub preview
# 3. Feature for push → edit X/TG/email payloads
# 4. Approve & Push
# 5. Confirm X/TG media post + multipart email
```

## Dependencies

- OAuth 1.0 X placement (shipped 2026-06-20)
- Green placement secrets sync
- Fan derived bucket CORS for ops preview origin

## HITL

- Official brand publish requires Approve & Push (unchanged)
- Fan BYOK does not bypass integrity or staff-pick for ops amplification