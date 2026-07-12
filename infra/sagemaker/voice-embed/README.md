# maliburoad-voice-embed (SageMaker voice embeddings)

**No local Docker.** Image builds run in **AWS CodeBuild** (privileged Linux container). Laptop only needs AWS CLI + markland-deploy.

**Base DLC:** `pytorch-inference:2.5.1-cpu-py311-ubuntu22.04-sagemaker` (native AMP; no shim).

**Research:** see `RESEARCH-NOTES.md` (SpeechBrain vs Torch AMP, AWS DLC tags, BYOC alternative). Do not thrash redeploys without reading it.

Async (or sync) SageMaker endpoint serving **SpeechBrain ECAPA-TDNN** speaker
embeddings for Malibu Road / Makato voice enroll + cosine match.

| Item | Value |
|------|--------|
| Endpoint name | `maliburoad-voice-embed` |
| Region | `us-east-1` |
| Account (green) | `371397508650` |
| Model family | SpeechBrain `speechbrain/spkrec-ecapa-voxceleb` (or equivalent) |
| Client | `services/api/app/agent_curation/voice_identity.py` → `VoiceIdentityClient` |
| Flags | `run_voice_enroll`, `voice_embed_endpoint` |

## Why SageMaker (not Connect Voice ID)

Amazon Connect Voice ID is closed to new customers / EOL path. Transcribe gives
anonymous `spk_i` only. Named vocal match needs **enroll + cosine** on durable
embeddings under cast-bible `character_id`.

## Request / response

**Request:** `Content-Type: application/octet-stream` — raw audio bytes (wav/flac preferred; 16 kHz mono ideal).

**Response (JSON):**

```json
{ "embedding": [0.01, -0.02, "... 192 dims ..."], "dim": 192 }
```

`VoiceIdentityClient._embed` accepts either `{ "embedding": [...] }` or a bare list.

## Async endpoint recipe (scale-to-zero friendly)

1. **Build container** (example base: `pytorch-inference` or custom):
   - Install `speechbrain`, `torch`, `torchaudio`, `numpy`
   - Download / bake ECAPA weights into the image or pull from S3 at start
2. **Handler** — see `handler.py` stub: load model once; on invoke, load audio → embedding float list.
3. **Create model** pointing at ECR image + optional model artifact S3 URI.
4. **Async inference config:**
   - Input bucket/prefix: e.g. `s3://maliburoad-creatives-source-…/fan/voices/async-in/`
   - Output: `…/fan/voices/async-out/`
   - Failure path + SNS optional
5. **Endpoint config:**
   - Instance type: `ml.g4dn.xlarge` (GPU) or `ml.m5.xlarge` (CPU, slower)
   - **Scale-to-zero:** use SageMaker Inference Component / Serverless Inference where available, or Application Auto Scaling min capacity **0** with scale-in cooldown so idle cost ≈ $0. Cold start is OK for batch enroll jobs.
6. **Endpoint name:** `maliburoad-voice-embed` (set `voice_embed_endpoint` flag / env to this).
7. **IAM:** Lambda / runner role needs `sagemaker:InvokeEndpoint` (and `InvokeEndpointAsync` if async), plus S3 read/write on voice prefixes. Endpoint execution role needs ECR pull + S3 model read.

## Local / CI without endpoint

```python
from app.agent_curation.voice_identity import VoiceIdentityClient, InMemoryVoiceStore

client = VoiceIdentityClient(store=InMemoryVoiceStore(), endpoint_name=None)
client.enroll("raymond-forrester", audio_bytes)
hits = client.match(audio_bytes, threshold=0.5)
```

With `endpoint_name=None`, embeddings are a deterministic sha256-derived 16-d fake vector (tests only).

## Enroll bank storage (app layer)

Embeddings returned by the endpoint are stored by `VoiceStore` (in-memory for tests;
production may use S3 `fan/voices/{character_id}/…` + Dynamo index — out of scope for the client).

## Deploy (cloud-only — no local Docker)

```powershell
# Full path: CodeBuild → ECR → SageMaker endpoint → VOICE_EMBED_ENDPOINT on maliburoad-api
pwsh scripts/deploy-voice-embed-endpoint.ps1

# Image only (no endpoint billing)
pwsh scripts/deploy-voice-embed-endpoint.ps1 -SkipEndpoint

# After image exists: create/wire endpoint only
pwsh scripts/deploy-voice-embed-endpoint.ps1 -SkipBuild

# Stop endpoint billing
pwsh scripts/deploy-voice-embed-endpoint.ps1 -DeleteEndpoint -SkipBuild
```

| Piece | Name |
|-------|------|
| CodeBuild project | `maliburoad-voice-embed-images` |
| ECR | `371397508650.dkr.ecr.us-east-1.amazonaws.com/maliburoad-voice-embed:latest` |
| Source zip | `s3://maliburoad-creatives-source-371397508650/_build/voice-embed-docker-src.zip` |
| Pointer | `infra/green/LATEST-VOICE-EMBED-ENDPOINT.json` |

## Deploy notes

- Do **not** leave a large GPU endpoint warm 24/7 for Malibu batch jobs.
- Prefer **async batch enroll** after IdentityLinker face↔spk binds (P3.2).
- Hitl / flags: keep `run_voice_enroll: false` until audio + IAM + endpoint verified.
- Default instance `ml.m5.xlarge` (~$0.23/hr). Delete when idle.

