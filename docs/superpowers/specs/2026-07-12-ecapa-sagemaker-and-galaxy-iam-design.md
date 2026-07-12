# Design: Galaxy corporate-ops IAM + ECAPA SageMaker

**Date:** 2026-07-12  
**Status:** DONE 2026-07-12 — Galaxy dual-write live; ECAPA endpoint InService via CodeBuild  
**Product:** Makato AVN  

## 1. Galaxy dual-write (IAM)

### Goal
`POST /ops/catalog/avn/galaxy/emit` writes edges to **both**:
- Green (already works): `s3://maliburoad-creatives-source-…/fan/agent-curation/…`
- Corporate suite memory: `s3://markland-corporate-ops-100002491542/ops/avn/…`

### Design
Cross-account S3 needs **both**:
1. **Bucket policy (god)** principal = green Lambda role + harness Lambda  
2. **Identity policy (green)** on `maliburoad-lambda-role` allow PutObject to that prefix  

### Artifacts
- `markland-makato-harness/infra/terraform-org/corporate_ops_bucket.tf` (+ `MalibuAvnGalaxyWrite`)  
- `infra/iam/corporate-ops-avn-galaxy-bucket-policy.json`  
- `maliburoad/infra/iam/maliburoad-lambda-avn-galaxy.json`  
- `scripts/apply-corporate-ops-avn-galaxy-iam.ps1`  

### Verify
Emit returns `status=COMPLETED` and `corporate_ops_s3` set (not only green).

---

## 2. Full ECAPA SageMaker

### Goal
`VoiceIdentityClient` uses SpeechBrain ECAPA via endpoint `maliburoad-voice-embed`.

### Design
| Layer | Choice |
|-------|--------|
| Runtime | SageMaker real-time endpoint (CPU `ml.m5.xlarge` default; GPU optional) |
| Image | Custom Dockerfile + SpeechBrain ECAPA baked in |
| Wire | `VOICE_EMBED_ENDPOINT=maliburoad-voice-embed` on `maliburoad-api` |
| Fallback | `real_audio_pcm_embed` if endpoint down |

### Cost / HITL
Leaving endpoint **InService** costs ~$0.20+/hr. Prefer delete when idle or Principal approves warm capacity.  
**No local Docker** — image builds via **CodeBuild** in green (`maliburoad-voice-embed-images`). Laptop only needs AWS CLI + markland-deploy.

### Artifacts
- `infra/sagemaker/voice-embed/Dockerfile`, `inference.py`, `buildspec.yml`  
- `scripts/deploy-voice-embed-endpoint.ps1` (CodeBuild stage zip → ECR → SM endpoint → Lambda `VOICE_EMBED_ENDPOINT`)

```powershell
# Image only (cheap; no endpoint billing)
pwsh scripts/deploy-voice-embed-endpoint.ps1 -SkipEndpoint

# Full warm endpoint + wire Lambda (starts $ ~0.23/hr)
pwsh scripts/deploy-voice-embed-endpoint.ps1 -SkipBuild   # after image exists
# Stop billing:
pwsh scripts/deploy-voice-embed-endpoint.ps1 -DeleteEndpoint -SkipBuild
```

### Verify
`run_voice_identity_job` enrollments have `mode=sagemaker_ecapa` and self-match.

---

## 3. Hosting consolidation (doc only)
See harness `docs/superpowers/specs/2026-07-12-hosting-consolidation-plan.md` — AWS+Cloudflare, retire GoDaddy/Spaceship as DNS control planes.

