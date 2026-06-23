# Portfolio Wave 5 Reevaluation — Operator Depth Sprint

| Field | Value |
|-------|-------|
| **Date** | 2026-06-22 |
| **Status** | Approved (Approach 1) |
| **Ranking** | #1 Makato Operator (~65% ENG) · Malibu hygiene (~35%) |
| **OPS assumption** | Light — 0–2 hero reviews/session; no act cuts, GSC, or CR batches |
| **Baseline** | Malibu `4f9818c` · Harness `c0aad2a` · Green `371397508650` |

---

## 1. Context

Wave 4 ENG delivered OP7 corpus live ingest, OP8 KB scaffold, swarm redeploy, CR-3 code scaffold, PutEvents automation, and a cleanup pass (unified `fan_job_scan`, corpus CF auth, bootstrap `dry_run`).

**North star unchanged:** trailer awareness → Tubi/Amazon watches + review advocacy. Malibu conversion scorecard remains the ultimate outcome, but the **long pole is OPS-1** (hero curation → `seo_published`). With light OPS bandwidth, ENG should not wait on heroes — it should deepen the ranked Operator track.

**Approach selected:** Operator depth sprint (Approach 1). Malibu work limited to hygiene that does not require hub deploy or HITL.

---

## 2. Gate table (unchanged)

| Gate | OPS deliverable | Wave 5 ENG response |
|------|-----------------|---------------------|
| **G-hero-16** | ≥16 heroes `seo_published` | No hub deploy; `hub-seo` CI job only |
| **G-hero-3** | ≥3 heroes reviewed | No PR-10a |
| **G-act** | 3 act end TCs | No PR-10 chain |
| **G-cr-anchor** | Tier A anchors approved | No CR synth batches |
| **G4** | Design-partner LOI | No PR-OP9 Stripe |
| **G-op6** | 3 workflows spot-checked | Optional OPS; ENG hardens E2E anyway |

ENG **never** waits on light OPS for Wave 5 items below.

---

## 3. OPS queue (light bandwidth)

| ID | Cadence | Target | Unblocks |
|----|---------|--------|----------|
| **OPS-1** | 0–2 heroes/session when convenient | title, blurb, moods, `seo_published` | G-hero-16 → hub landers → GSC |
| **OPS-OP** | Optional once | spot-check `scorecard_narration` live | G-op6 confidence |
| **OPS-0** | Deferred | act cuts | G-act |
| **OPS-2** | Deferred | GSC submit | After hub deploy |
| **OPS-CR-1/2** | Deferred | anchors, mining picks | CR synth |

---

## 4. Wave 5 ENG — Operator-heavy overnight

### Lane A (~65%) — Harness / Operator depth

| PR / item | Repo | Deliverable | Acceptance |
|-----------|------|-------------|------------|
| **PR-OP8-test-kb** | harness | Bedrock KB test-tenant: terraform scaffold when `operator_bedrock_kb_enabled=true` OR documented manual test KB; `sync_kb_scaffold` → real `StartIngestionJob` when `kb_id` set | pytest + smoke; `production_ingest=false` for non-approved manifests |
| **PR-OP8-manifest-ingest** | harness | `manifest_ingest=true` E2E with test manifest under `tenants/markland/corpus/maliburoad/`; runbook step | smoke script passes with CF Access or bypass |
| **PR-dogfood-scorecard-E2E** | harness | `MALIBU_OPERATOR_TOKEN` on `operator_chat` + `operator_corpus`; live `scorecard_narration` workflow green against `api.montgomerymarkland.com` | `test_operator_dogfood_e2e` + live smoke for workflow 2 |
| **PR-OP11-x402-polish** | harness | x402 402 body schema tests; proprioception gate parity; **no** live micropay, **no** `operator_proprioception_api_enabled=true` in prod | pytest billing/x402; dogfood stays exempt |
| **Harness deploy** | harness | lambda zip rebuild + terraform apply; corpus CF auth env verified | `smoke-operator-corpus-ingest.ps1` PASS |

### Lane B (~35%) — Malibu hygiene

| PR / item | Repo | Deliverable | Acceptance |
|-----------|------|-------------|------------|
| **PR-jobs-finish** | maliburoad | Move `FanJobIn`/`FanJobOut` to `fan_job_types.py`; `jobs.py` **<800** lines | 346+ pytest |
| **PR-hub-seo-ci** | maliburoad | Optional CI job: `build:hub` + `verify:seo` without AWS creds (0 `seo_published` heroes OK) | GitHub workflow green |
| **Session pointers** | maliburoad | `LATEST-SESSION.json` → `4f9818c`/`c0aad2a`; `engWave5` block | — |

**Explicit exclusions:** hub deploy · PR-10 · PR-OP9 · CR synth execution · public outreach · blue teardown

### Lane C (background) — Corporate codification

| Item | Repo | Deliverable |
|------|------|-------------|
| Corpus bucket policy | harness | `pwsh scripts/apply-corpus-bucket-policy.ps1` (terraform-org) |
| Org SCPs | harness | `apply-org-scps.ps1 -PlanOnly` + runbook; apply only if principal approves |

---

## 5. Parallel lanes (kickoff)

```
Lane A: OP8-test-kb → dogfood-scorecard-E2E → OP11-x402-polish → harness deploy/smoke
Lane B: jobs.py-finish → hub-seo-ci → session pointers
Lane C: apply-corpus-bucket-policy (terraform-org)
```

**Realistic yield:** 4–5 merged commits + 1 harness deploy. No Malibu green deploy unless API-only hotfix.

---

## 6. Architecture notes

### OP8 depth boundary

- **Test tenant only:** `bedrock-kb-tenants.json` `mode: test_only` until Montgomery approves production corpus manifest.
- **Sync path:** `POST .../kb/sync` writes `kb-sync-status.json`; when `kb_id` non-null, invoke Bedrock `StartIngestionJob` (idempotent).
- **No RAG in chat yet:** KB ingest is infrastructure; chat tool wiring is Wave 6.

### Dogfood scorecard E2E

- `scorecard_narration` calls `malibu_scorecard` tool → `MALIBU_OPERATOR_TOKEN` → `/ops/operator/scorecard`.
- Token must be set on **both** `operator_chat` and any lambda invoking Malibu ops routes.
- Live smoke: prompt 2 from `OPERATOR-DOGFOOD.md`; assert scorecard JSON in tool trace or reply grounding.

### OP11 x402 polish (no live payments)

- Harden 402 response schema, `Payment-Signature` header parsing tests.
- Keep `billing_exempt: true` for `markland` tenant in dogfood.
- Proprioception/x402 flags stay `false` in `operator-delivery.json`.

### Malibu hygiene scope

- `jobs.py` decomposition is the last pre-PR-10 file-size gate.
- Hub SEO CI validates lander *code path* without OPS `seo_published` data.

---

## 7. Success criteria

| Metric | Target |
|--------|--------|
| Harness pytest | ≥121 pass |
| Malibu API pytest | ≥346 pass |
| Corpus smoke | PASS post-deploy |
| Dogfood workflow 2 | Live E2E green (or documented CF Access JWT path) |
| `jobs.py` lines | <800 |
| Hub deploy | **Not** in Wave 5 |

---

## 8. Wave 6 preview (after OPS moves G-hero-16)

- Hub deploy (`deploy-hub-green.ps1` gate)
- OPS-2 GSC handoff execution
- PR-CR-3 synth batches (after OPS-CR anchor approve)
- OP8 production corpus (manifest HITL)
- PR-OP9 only after G4

---

## 9. Pointers to update post-Wave 5

| Doc | Action |
|-----|--------|
| `docs/PORTFOLIO-PR-CASCADE.md` | Add Wave 5 section; mark Wave 4 shipped |
| `docs/sessions/LATEST-SESSION.json` | `engWave5`, commits, `nextStep` |
| `docs/runbooks/OPERATOR-DOGFOOD.md` | Live scorecard E2E steps |

---

*Approved: Approach 1 — Operator depth sprint, light OPS, 2026-06-22.*