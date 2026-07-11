# Character reference architecture (pipeline E)

## Product wiring

- Module: `services/api/app/agent_curation/identity_expand.py`
- Orchestrator: `run_curation()` when flag `run_identity_expand` is true
- Flags: `infra/green/AGENT-CURATION-FLAGS.json` (`identity_expand_*`)
- CLI: `python scripts/run-identity-expand.py` (green assume-role for Rekognition/S3)
- SSOT cast: `data/cast-bible.json` (all named characters/actors)
- Expand targets: any cast member with ≥1 local seed; others listed as `cast_without_seeds`

## Two ref kinds

1. **Single** — `{Character}-ReferenceNN.jpg`  
   Face crop of **one** character only. Used for enroll + SearchFacesByImage confidence.
   Never keep multi-person full frames as singles (Principal photo seeds are face-cropped on write).

2. **Distinction** — `{A}-{B}-Distinction-ReferenceNN.jpg`  
   Two principals co-present, union crop around both faces. First-class for disambiguation when
   clothing/wigs/hats collide:
   - Women: `Sally-Dorsey-Dorothy-Crowder-Distinction-*`
   - Men: `Raymond-Forrester-Hugo-Von-Brandt-Distinction-*`

## Rules

- No poster / filmhub / key-art as identity refs (film frames + Principal photo seeds only).
- Accept film/thumb hits at **≥96%** Rekognition similarity (per-face crop match).
- No fixed count of 10 — soft max 24 per character; prefer temporal diversity (Δt ≥ ~25s) + aHash.
- Full-film grid (~280 samples / ~99 min) then scene thumbs.
- Refs stay local under this folder (not auto Tier A/B promote).

## Index

- `IDENTITY-EXPAND-INDEX.json` — last product expand
- `IDENTITY-FULLFILM-PASS.json` — prior full-film pass snapshot
