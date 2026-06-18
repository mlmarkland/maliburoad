# Agentic Swarm Malibu — Phase 1 Design

| Field | Value |
|-------|-------|
| **Date** | 2026-06-18 |
| **Status** | Design — deploy after Phase 1b placement live |
| **Parent** | `2026-06-14-maliburoad-swarm-platform-design.md` |
| **Isolation** | `maliburoad-*` only · green `371397508650` |

## Phase 1 scope (HUNT plane — measure + scout stub)

```
EventBridge (daily) → Step Functions maliburoad-swarm-mission
  → Scout (Bedrock) — segment brief from scorecard + catalog state
  → Craft (Bedrock) — hook variants (HITL bundle draft)
  → Review gate (DynamoDB pending_review) — ops HITL
  → [existing Place adapters when committed]
  → Measure — rollup UTM events → scorecard API
```

## AWS resources (new, green only)

| Resource | Name | Job |
|----------|------|-----|
| Step Functions | `maliburoad-swarm-mission` | Mission DAG |
| SQS | `maliburoad-swarm-work` + DLQ | Parallel work items |
| DynamoDB | `maliburoad-swarm-missions` | Mission state |
| Lambda | `maliburoad-swarm-supervisor` | Bedrock orchestration |
| IAM | `maliburoad-swarm-role` | Bedrock + SQS + DDB |

## Inputs (machine truth — no transcript mining)

- `infra/green/LATEST-PHASE2.json`
- `docs/sessions/LATEST-SESSION.json`
- `/ops/scorecard` conversion weights
- `fan/catalog.json` enrichment_pass + hero_reviewed

## Outputs

- HITL bundles in existing `maliburoad-placement-bundles`
- Mission report JSON in `maliburoad-creatives-source/swarm/reports/`
- EPS momentum edge: `maliburoad_swarm_mission_complete`

## Not in Phase 1

- Auto-publish social
- RINX / shared IAM
- Full 886 LLM enrichment batch (ops Enrichment tab first)

## Success

One end-to-end mission: scout cult-indie segment → craft 3 hooks → HITL approve → SES dry-run or live test send → scorecard event logged.