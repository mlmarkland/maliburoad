# Green Mezzanine Factory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deploy repeatable mezzanine re-encode in Malibu green, replicate placement secrets to green SM, and document corporate vs Malibu D2C email planes.

**Architecture:** Port PR-11i pipeline to green via `deploy-mezzanine-green.ps1`; versioned S3 prefixes driven by `data/mezzanine-profiles.json`; active pointer in `infra/green/LATEST-MEZZANINE.json`. Placement secrets under `maliburoad/placement/*` in green SM. Email planes in `infra/green/EMAIL-PLANES.json` — corporate cross-account SES stays live.

**Tech Stack:** PowerShell deploy, Step Functions, MediaConvert, ECS Fargate, green Lambda fan-extract, Secrets Manager, pytest.

**Spec:** `docs/superpowers/specs/2026-06-20-green-mezzanine-factory-design.md`

---

## File map

| File | Responsibility |
|------|----------------|
| `data/mezzanine-profiles.json` | Encode profile definitions |
| `infra/green/LATEST-MEZZANINE.json` | Active mezzanine pointer |
| `infra/green/EMAIL-PLANES.json` | Corporate vs D2C email stub |
| `scripts/deploy-mezzanine-green.ps1` | Green PR-11i deploy |
| `scripts/run-mezzanine-encode.ps1` | Trigger encode by profile |
| `scripts/replicate-placement-secrets-to-green.ps1` | One-time secret migration |
| `scripts/sync-placement-secrets.ps1` | Green SM only (modify) |
| `scripts/ensure-green-master-source.ps1` | Copy master MP4 blue→green if missing |
| `infra/green/GOD-ACCOUNT-ALLOWLIST.json` | Update migration rows |
| `infra/connectivity/LATEST-CONNECTIVITY.json` | Email planes cross-ref |
| `docs/sessions/LATEST-SESSION.json` | Workstream pointer |

---

## Parallel DAG

```
Task 1 (email planes doc) ──┐
Task 2 (placement secrets) ─┼──► Task 5 (allowlist + spokes)
Task 3 (master copy) ───────┤
Task 4 (mezzanine deploy) ──┴──► Task 6 (parity encode smoke)
```

Tasks 1–3 can run in parallel. Task 4 depends on Task 3. Task 6 depends on Task 4.

---

### Task 1: Email planes + connectivity

**Files:**
- Create: `infra/green/EMAIL-PLANES.json`
- Modify: `infra/connectivity/LATEST-CONNECTIVITY.json`

- [ ] **Step 1: Create `EMAIL-PLANES.json`** per spec §5

- [ ] **Step 2: Add `email_planes` pointer to connectivity JSON**

- [ ] **Step 3: Commit**

```powershell
git add infra/green/EMAIL-PLANES.json infra/connectivity/LATEST-CONNECTIVITY.json
git commit -m "docs(infra): email planes — corporate SES vs Malibu D2C stub"
```

---

### Task 2: Replicate placement secrets to green SM

**Files:**
- Create: `scripts/replicate-placement-secrets-to-green.ps1`
- Modify: `scripts/sync-placement-secrets.ps1`
- Modify: `scripts/deploy-aws.ps1` (IAM: `maliburoad/placement/*` on lambda role)

- [ ] **Step 1: Write `replicate-placement-secrets-to-green.ps1`**

- Assumes root/default read from god for `TG-Malibu-Road-Ops-Bot` and `X_BEARER_TOKEN`
- Writes JSON secrets to green via assume-role `371397508650`
- Supports `-DryRun`

- [ ] **Step 2: Run replication**

```powershell
cd C:\dev\maliburoad
pwsh scripts/replicate-placement-secrets-to-green.ps1 -DryRun
pwsh scripts/replicate-placement-secrets-to-green.ps1
```

- [ ] **Step 3: Update `sync-placement-secrets.ps1`** — green SM paths only, remove default profile fallback

- [ ] **Step 4: Extend lambda IAM** for `arn:aws:secretsmanager:us-east-1:371397508650:secret:maliburoad/placement/*`

- [ ] **Step 5: Sync and verify**

```powershell
pwsh scripts/sync-placement-secrets.ps1 -PlacementMode live
curl -s https://api.montgomerymarkland.com/place/adapters/status
cd services/api && python -m pytest tests/test_adapters.py -q
```

- [ ] **Step 6: Optional HITL smoke** — X-only and Telegram-only test bundles (live mode)

- [ ] **Step 7: Commit**

```powershell
git commit -m "feat(placement): replicate X/Telegram secrets to green SM"
```

---

### Task 3: Ensure canonical master on green S3

**Files:**
- Create: `scripts/ensure-green-master-source.ps1`

- [ ] **Step 1: Script checks** `s3://maliburoad-creatives-source-371397508650/fan/film/source/MalibuRoad_MotionPicture.mp4`

- [ ] **Step 2: If missing, copy from** `maliburoad-creatives-source-100002491542` (same key)

```powershell
pwsh scripts/ensure-green-master-source.ps1
```

- [ ] **Step 3: Commit**

---

### Task 4: Mezzanine profiles + green deploy

**Files:**
- Create: `data/mezzanine-profiles.json`
- Create: `infra/green/LATEST-MEZZANINE.json` (stub pointer)
- Create: `scripts/deploy-mezzanine-green.ps1`
- Port from: `scripts/deploy-mezzanine-pipeline.ps1`, `infra/mezzanine-pipeline/step-functions.asl.json`

- [ ] **Step 1: Create profiles JSON** — `v1-hls-standard`, `v2-genai-source`, `v3-studio-preview` stubs

- [ ] **Step 2: Implement `deploy-mezzanine-green.ps1`**

- Assume green role
- Create/use green VPC subnets (minimal 2 AZ if needed)
- Deploy ECS cluster, task defs, ECR push, MediaConvert role, Lambdas, SFN
- Write `infra/green/LATEST-MEZZANINE-DEPLOY.json`

- [ ] **Step 3: Deploy**

```powershell
pwsh scripts/deploy-mezzanine-green.ps1
```

- [ ] **Step 4: Upload profiles to green S3 config prefix**

- [ ] **Step 5: Commit**

```powershell
git commit -m "feat(mezzanine): green mezzanine factory deploy"
```

---

### Task 5: Run script + allowlist + harness mirror

**Files:**
- Create: `scripts/run-mezzanine-encode.ps1`
- Modify: `infra/green/GOD-ACCOUNT-ALLOWLIST.json`
- Modify: `markland-makato-harness/docs/handoff/MALIBU-GOD-ACCOUNT-ALLOWLIST.md`
- Modify: `docs/sessions/LATEST-SESSION.json`

- [ ] **Step 1: `run-mezzanine-encode.ps1`** — accepts `-Profile`, `-SkipDriveIngest`, `-SkipSceneDetect`, sets `mezzanine_s3_prefix` from profile + timestamp

- [ ] **Step 2: Update allowlist** — mezzanine: green primary, god `legacy_backup`; secrets migrated

- [ ] **Step 3: Update harness mirror doc**

- [ ] **Step 4: Update session** — `workstreamId`, `nextStep`, `completedThisSession`

- [ ] **Step 5: Commit both repos**

---

### Task 6: Parity encode smoke (HITL promote optional)

**Files:**
- Modify: `infra/green/LATEST-MEZZANINE.json`
- Test: manual + `scripts/test-studio-browse.mjs` optional

- [ ] **Step 1: Run parity encode**

```powershell
pwsh scripts/run-mezzanine-encode.ps1 -Profile v1-hls-standard -SkipDriveIngest
```

- [ ] **Step 2: Verify S3** — `master.m3u8` exists under versioned prefix

- [ ] **Step 3: Fan extract smoke** — invoke `maliburoad-fan-extract` against new prefix (test event with scene timecode)

- [ ] **Step 4: Update `LATEST-MEZZANINE.json`** — set `active_prefix` only after smoke pass (HITL note in commit)

- [ ] **Step 5: Publish spokes**

```powershell
cd C:\dev\markland-makato-harness
pwsh scripts/publish-malibu-spokes.ps1
```

- [ ] **Step 6: Commit**

```powershell
git commit -m "feat(mezzanine): green v1-hls-standard parity encode smoke"
```

---

### Task 7: Unit tests (placement sync paths)

**Files:**
- Create: `services/api/tests/test_placement_secrets_paths.py` (mocked)

- [ ] **Step 1: Test documents expected green SM secret names**

- [ ] **Step 2: Run pytest**

```powershell
cd services/api && python -m pytest tests/test_placement_secrets_paths.py tests/test_adapters.py -q
```

---

## Verification checklist (orchestrator)

```powershell
cd C:\dev\maliburoad
pwsh scripts/ensure-green-master-source.ps1
pwsh scripts/deploy-mezzanine-green.ps1
pwsh scripts/replicate-placement-secrets-to-green.ps1
pwsh scripts/sync-placement-secrets.ps1 -PlacementMode live
curl -s https://api.montgomerymarkland.com/place/adapters/status
cd services/api && python -m pytest tests/test_adapters.py -q
# After parity:
pwsh scripts/run-mezzanine-encode.ps1 -Profile v1-hls-standard -SkipDriveIngest
```

---

## Deferred (explicit)

- God mezzanine ECS/SFN deletion
- `montgomerymarkland.com` SES identity creation
- Ops catalog Mezzanine UI tab
- Auto-promote mezzanine profile without HITL