# Corporate AWS Phase 2 — Malibu parallel stack handoff

**Updated:** 2026-06-18  
**Canonical plan:** `C:\dev\markland-makato-harness\docs\handoff\CORPORATE-AWS-MIGRATION-PLAN.md` §Phase 2  
**Runbook:** `C:\dev\markland-makato-harness\docs\handoff\MALIBU-PHASE2-PARALLEL-STACK.md`

---

## What changed

Malibu workloads will move from God account `100002491542` to member account `371397508650` using a **parallel green stack**. Blue stays live until Principal HITL cutover.

---

## Malibu session rules during Phase 2

- Deploy to **green** with `scripts/deploy-aws-green.ps1` (assumes into `371397508650`)
- **Do not** delete blue resources in God account
- **Do not** move CloudFront aliases without Principal HITL
- Fan studio / hub URLs remain on blue until corporate cutover step 2e

---

## Status pointer

`infra/green/LATEST-PHASE2.json`

---

## Resume

```powershell
cd C:\dev\maliburoad
git checkout pr-11-fan-catalog-design
pwsh scripts/deploy-aws-green.ps1   # green stack only
```