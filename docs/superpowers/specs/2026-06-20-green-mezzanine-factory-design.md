# Green Mezzanine Factory + Placement Secrets + Email Planes — Design

| Field | Value |
|-------|-------|
| **Date** | 2026-06-20 |
| **Status** | Approved for implementation |
| **Account** | Malibu green `371397508650` |
| **God legacy** | `100002491542` (PR-11i frozen backup) |
| **Parent** | `2026-06-14-fan-catalog-ingest-studio-workflows-design.md`, `CORPORATE-AWS-MIGRATION-PLAN.md` |
| **Plan** | `docs/superpowers/plans/2026-06-20-green-mezzanine-factory-pr.md` |

## 1. Executive summary

Malibu green gains a **Mezzanine Factory** — repeatable, versioned full-film re-encode (MediaConvert HLS + optional scene detect) driven by **profiles**. God PR-11i remains as **frozen backup** until green parity is proven; then god mezzanine retires.

In the same hygiene bundle:

1. **Placement secrets** (X, Telegram) replicate to green Secrets Manager; drop god/root fallback in sync.
2. **Email planes** documented: corporate SES on `marklandmakato.one` (god, cross-account, permanent for internal/HITL) vs future **Malibu D2C SES** on `montgomerymarkland.com` (green, stub now).

Corporate **owns** Malibu green (OU Malibu Road, executor corporate). Cross-account corporate SES remains valid indefinitely for ops/EPS/HITL; Malibu D2C is a separate future rollout.

## 2. Problem

| Gap | Risk |
|-----|------|
| Full re-encode only in god ECS/SFN | GenAI + Studio evolution blocked on legacy account |
| Placement secrets in god SM + root fallback | Ops fragility, violates C4 allowlist intent |
| Single mezzanine path (`fan/film/mezzanine/`) | Cannot A/B encode settings without overwrite |
| Email conflated with migration | Wrong incentive to move `marklandmakato.one` SES to green |

## 3. Mezzanine Factory architecture

```
Canonical master (green S3)
  fan/film/source/MalibuRoad_MotionPicture.mp4
        │
        ▼
Step Functions maliburoad-mezzanine-pipeline  (GREEN)
  ├─ [optional] Drive ingest (skip when master on S3)
  ├─ MediaConvert (profile-driven job template)
  ├─ [optional] Scene detect (ECS Fargate, green VPC)
  └─ Catalog patch / pointer update
        │
        ▼
Versioned HLS prefix (never overwrite in place)
  fan/film/mezzanine/{profile_id}/{run_id}/master.m3u8
        │
        ├─► Fan Studio / catalog (via active pointer)
        └─► maliburoad-fan-extract Lambda (FFmpeg clips)
```

### 3.1 Mezzanine profiles

Machine truth: `data/mezzanine-profiles.json` (repo) mirrored to `s3://maliburoad-creatives-source-371397508650/config/mezzanine-profiles.json`.

| Profile ID | Purpose | Example settings |
|------------|---------|------------------|
| `v1-hls-standard` | Parity with god PR-11i output | Current ladder, 6s segments |
| `v2-genai-source` | Higher bitrate for GenAI adapters | Higher video bitrate, less aggressive GOP |
| `v3-studio-preview` | Fast scrub preview ladder | Lower rungs, shorter segments |

Each profile defines: MediaConvert job settings reference, output prefix template, scene_detect on/off, catalog_merge mode (`patch` | `replace` | `none`).

### 3.2 Active pointer (promotion gate)

`infra/green/LATEST-MEZZANINE.json`:

```json
{
  "active_profile": "v1-hls-standard",
  "active_prefix": "fan/film/mezzanine/v1-hls-standard/20260620T120000Z/",
  "master_playlist_key": "fan/film/mezzanine/v1-hls-standard/20260620T120000Z/master.m3u8",
  "source_key": "fan/film/source/MalibuRoad_MotionPicture.mp4",
  "god_legacy_prefix": "fan/film/mezzanine/",
  "promotion_requires_hitl": true
}
```

Catalog `mezzanine_playlist` and fan extract resolve via this pointer — not hardcoded paths.

### 3.3 Redundancy with god

| Phase | God PR-11i | Green factory |
|-------|------------|---------------|
| **Now** | Frozen; no new profiles | Build + first parity encode |
| **Parity** | Reference output | `v1-hls-standard` smoke matches playlist + sample extracts |
| **After HITL promote** | Tag `legacy-backup` | Primary `active_profile` on green |
| **Retire** | Principal HITL delete ECS/SFN | Green only |

God mezzanine **not deleted** until green parity smoke + Principal sign-off on retirement row in allowlist.

### 3.4 AWS resources (green only)

| Resource | Name |
|----------|------|
| Step Functions | `maliburoad-mezzanine-pipeline` |
| ECS cluster | `maliburoad-mezzanine` |
| ECR | `maliburoad-drive-ingest`, `maliburoad-scene-detect` |
| Lambda | MediaConvert submit/poll (existing pattern) |
| IAM | `maliburoad-mediaconvert`, `maliburoad-mezzanine-ecs` |
| S3 | `maliburoad-creatives-source-371397508650` |

Deploy via new `scripts/deploy-mezzanine-green.ps1` (assumes `OrganizationAccountAccessRole` like `deploy-aws-green.ps1`). Port logic from `deploy-mezzanine-pipeline.ps1`; parameterize account/bucket/VPC for green.

### 3.5 Ops triggers

- **Script:** `scripts/run-mezzanine-encode.ps1 -Profile v2-genai-source [-SkipSceneDetect]`
- **Future:** Ops catalog tab “Mezzanine” (HITL promote only) — stub in API, not Phase 1 of this plan
- **HITL:** New profile runs write to non-active prefix; `active_profile` change requires Principal/ops approve

## 4. Placement secrets — green SM

### 4.1 Target secrets (green `371397508650`)

| Secret name | Keys | Source (one-time copy) |
|-------------|------|------------------------|
| `maliburoad/placement/telegram` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | `TG-Malibu-Road-Ops-Bot` (god) |
| `maliburoad/placement/x` | `X_BEARER_TOKEN` | `X_BEARER_TOKEN` (god) |

IAM: `maliburoad-lambda-role` + `markland-deploy` (green assume) get `secretsmanager:GetSecretValue` on `maliburoad/placement/*`.

### 4.2 Sync script changes

`scripts/sync-placement-secrets.ps1`:

- Read green SM only (no `default` profile fallback)
- `scripts/replicate-placement-secrets-to-green.ps1` — one-time migration helper (root read god → write green)

### 4.3 Verification

```powershell
pwsh scripts/replicate-placement-secrets-to-green.ps1 -DryRun
pwsh scripts/replicate-placement-secrets-to-green.ps1
pwsh scripts/sync-placement-secrets.ps1 -PlacementMode live
curl -s https://api.montgomerymarkland.com/place/adapters/status
python -m pytest tests/test_adapters.py -q
```

Expected: `x.configured`, `telegram.configured` true; HITL dry-run bundle still passes.

Update `infra/green/GOD-ACCOUNT-ALLOWLIST.json`: move TG/X from `god_secrets_read_by_green` to `migrated_to_green` with date.

## 5. Email planes

Two planes — **do not** migrate corporate domain to green.

### 5.1 Corporate plane (live, permanent)

| Field | Value |
|-------|-------|
| Account | God `100002491542` |
| Domain | `marklandmakato.one` |
| Use | EPS weekly, ops HITL placement tests, internal |
| Adapter | `ses_cross_account` — green Lambda assumes `maliburoad-ses-sender` |
| From examples | `ops@marklandmakato.one`, `eps@marklandmakato.one` |

Corporate owns Malibu green OU; corporate SES **remains relevant** for all internal and HITL email until Malibu D2C plane is explicitly promoted per channel.

### 5.2 Malibu D2C plane (stub → future)

| Field | Value |
|-------|-------|
| Account | Green `371397508650` |
| Domain | `montgomerymarkland.com` (future) |
| Use | Fan newsletters, swarm placement to owned lists, team notifications |
| Status | `not_configured` |
| Blocked on | Domain verification in green, DKIM/DMARC, Principal HITL broadcast policy |

Machine truth: `infra/green/EMAIL-PLANES.json`

Placement adapter extension (future): `email_plane: corporate | d2c` on bundle; default `corporate` for HITL.

### 5.3 Roadmap position

| When | Action |
|------|--------|
| **This plan** | Document planes; keep `SES_CROSS_ACCOUNT_ROLE_ARN`; no green SES identities |
| **Post gate / conversion** | Verify `montgomerymarkland.com` in green SES; dedicated configuration set |
| **Campaign mode** | Swarm bundles select D2C plane for audience-facing mail |

## 6. Migration alignment (C spine)

| C# | This design |
|----|-------------|
| C1 | Mezzanine factory = production capability in member account |
| C3 | `LATEST-MEZZANINE.json` + manifest row god → green ARNs |
| C4 | Removes god secret fallback; documents corporate SES as allowed cross-account |
| M7 | God mezzanine moves from `pending_migration` → `legacy_backup` after parity |

Harness mirror: update `docs/handoff/MALIBU-GOD-ACCOUNT-ALLOWLIST.md` and corporate `next_steps`.

## 7. Success criteria

- [ ] Green `deploy-mezzanine-green.ps1` deploys SFN + MediaConvert + ECS in `371397508650`
- [ ] `run-mezzanine-encode.ps1 -Profile v1-hls-standard -SkipDriveIngest` completes; HLS on green S3
- [ ] `master.m3u8` plays; fan extract sample scene succeeds against new prefix
- [ ] `LATEST-MEZZANINE.json` updated; catalog pointer patch documented
- [ ] Placement secrets in green SM; sync works without root profile
- [ ] Adapter status + pytest pass; optional HITL X/TG smoke
- [ ] `EMAIL-PLANES.json` + connectivity spec updated
- [ ] God allowlist reflects mezzanine factory primary, god frozen backup
- [ ] Corporate S3 mirror publishes new pointers

## 8. Not in scope

- God mezzanine deletion (separate Principal HITL after parity)
- Blue stack teardown
- `montgomerymarkland.com` SES verification / send
- Ops UI mezzanine tab (API stub only)
- Instagram/YouTube placement

## 9. Assumptions (no blocking questions)

| Decision | Default |
|----------|---------|
| Master MP4 location | Copy to green if missing; canonical key unchanged |
| Green VPC for ECS | Create minimal VPC in green account if no VPC exists (deploy script) |
| Scene detect on parity run | **On** for `v1-hls-standard` first run; skippable flag for experiments |
| Profile promotion | Manual HITL via pointer edit + ops smoke |
| RINX / corporate | Untouched |

## 10. References

- `infra/mezzanine-pipeline/LATEST-DEPLOY.json` (god legacy)
- `scripts/deploy-mezzanine-pipeline.ps1`
- `scripts/start-cloud-mezzanine.ps1`
- `infra/green/GOD-ACCOUNT-ALLOWLIST.json`
- `infra/connectivity/LATEST-CONNECTIVITY.json`
- `markland-makato-harness/docs/handoff/CORPORATE-AWS-MIGRATION-PLAN.md`