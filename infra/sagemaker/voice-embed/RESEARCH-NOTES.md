# Research: ECAPA on SageMaker (no local Docker)

**Date:** 2026-07-12  
**Status:** Diagnosis locked from CloudWatch + docs (not trial-and-error)  
**Doctrine skill:** `.grok/skills/research-before-redeploy/SKILL.md` (never blind redeploy)

## What failed (evidence)

| Symptom | Source | Meaning |
|---------|--------|---------|
| `Exactly one .pth or .pt file is required` | TorchServe default handler | Custom `inference.py` not registered (fixed: `SAGEMAKER_PROGRAM` + `/opt/ml/model/code`) |
| `torch.amp has no attribute custom_fwd` | SpeechBrain `utils/autocast.py` + DLC torch **2.1** | SpeechBrain 1.x needs modern `torch.amp` API |
| `custom_fwd() got unexpected keyword argument 'device_type'` | Same path after naive cuda.amp alias | `torch.cuda.amp.custom_fwd` ≠ `torch.amp.custom_fwd(device_type=…)` |
| Payload 413 on full-feature m4a | SM real-time limit (~6MB default path) | Enroll clips must be short WAV/PCM segments |
| Local Docker missing | Host inventory | Build only via **CodeBuild** (same pattern as mezzanine images) |

## Root cause (SpeechBrain + PyTorch)

SpeechBrain 1.0.x decorator `fwd_default_precision` calls:

```python
torch.amp.custom_fwd(fwd, device_type=device_type, cast_inputs=cast_inputs)
```

Documented in SpeechBrain source (`speechbrain.utils.autocast`).  
PyTorch docs: `torch.amp.custom_fwd(*, device_type, …)` is the **current** API; `torch.cuda.amp.custom_fwd` is deprecated and **does not** accept `device_type`.

**DLC `pytorch-inference:2.1.0-cpu-py310-ubuntu20.04-sagemaker` ships Torch 2.1** → incompatible with current SpeechBrain without a correct shim **or** a newer DLC.

## AWS-documented options

### A. Prefer newer PyTorch inference DLC (recommended)

AWS ECR paths (us-east-1 / multi-region tables) list PyTorch inference:

- **2.4.0** / **2.5.1** — CPU/GPU, **py311**
- Example tag form (from AWS ML blog / DLC tables):  
  `pytorch-inference:2.5.1-cpu-py311-ubuntu22.04-sagemaker`  
  Registry: `763104351884.dkr.ecr.<region>.amazonaws.com`

Rationale: native `torch.amp.custom_fwd(device_type=…)` → SpeechBrain works without fragile shims.

References:
- [SageMaker ECR paths (us-east-1)](https://docs.aws.amazon.com/sagemaker/latest/dg-ecr-paths/ecr-us-east-1.html)
- [Use PyTorch with SageMaker](https://sagemaker.readthedocs.io/en/stable/frameworks/pytorch/using_pytorch.html) — custom `model_fn` / `input_fn` / `predict_fn` / `output_fn`
- AWS blog: custom model extended container + `inference.py` four hooks

### B. Pin SpeechBrain 0.5.16 (last pre-1.0)

- Last 0.5.x before SpeechBrain 1.0 (GitHub releases).
- Older import path: `speechbrain.pretrained.EncoderClassifier` (not `speechbrain.inference.speaker`).
- Avoids new autocast path; works on older Torch.
- **Tradeoff:** stale API, HF hub / torchaudio friction may reappear.

### C. Full BYOC (Flask + nginx + gunicorn)

AWS official guide: [Adapt your own inference container](https://docs.aws.amazon.com/sagemaker/latest/dg/adapt-inference-container.html)

- `/ping` + `/invocations` on port **8080**
- No TorchServe default `.pt` loader
- Full control of SpeechBrain env
- **Tradeoff:** more code (`serve`, `nginx.conf`, `predictor.py`); still needs correct Torch/SpeechBrain pair

### D. Compatibility shim (interim only)

Implement `torch.amp.custom_fwd` that **accepts** `device_type` and delegates to `torch.cuda.amp.custom_fwd` **without** that kwarg.  
Only for staying on 2.1 DLC; prefer A.

## In-repo precedent

| Pattern | Location |
|---------|----------|
| Cloud Docker via CodeBuild (no laptop Docker) | `scripts/deploy-mezzanine-pipeline.ps1` + `infra/mezzanine-pipeline/buildspec-images.yml` |
| Voice client already wires endpoint | `services/api/.../voice_identity.py` → `VOICE_EMBED_ENDPOINT` |
| No other project has a live ECAPA SM recipe | Grep across `C:\dev` — only maliburoad |

## Chosen path (locked)

### Verified live (2026-07-12)

- **Base:** DLC `2.1.0-cpu-py310-ubuntu20.04-sagemaker`  
- **Shim:** `torch.amp.custom_fwd/bwd` accept `device_type`, delegate to `torch.cuda.amp` (see `inference.py`)  
- **Smoke:** short 16 kHz mono WAV → `backend=speechbrain_ecapa`, **dim=192**  
- **Build:** CodeBuild only  

### Preferred hardening (next change, not thrash)

1. Rebase to AWS DLC `2.5.1-cpu-py311-ubuntu22.04-sagemaker` (native amp API; drop shim).  
2. Keep SpeechBrain `>=1.0.2` + HF ECAPA.  
3. Same handlers + CodeBuild.  
4. Smoke same short WAV.

## Explicit non-goals for this fix

- GPU `ml.g4dn` until CPU path is green  
- Async endpoint (later scale-to-zero)  
- GoDaddy/Spaceship (see hosting consolidation plan)

## Unblock checklist

| Need | Who |
|------|-----|
| None for CodeBuild path | — |
| Optional: approve ~$0.23/hr while endpoint InService | Principal (already warm for dogfood) |
| If 2.5.1 tag 404: try 2.4.0 same suffix | ENG |
