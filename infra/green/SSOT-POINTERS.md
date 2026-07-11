# Malibu green SSOT pointers (authority)

| File | Authority |
|------|-----------|
| LATEST-IDENTITY-BINDINGS.json | AVN spk→character + collapse |
| LATEST-VOICE-BY-SCENE.json | voice_match map |
| LATEST-TRANSCRIPT.json | Transcribe job pointer |
| LATEST-SCENE-TAG-ENRICH.json | last tag policy report |
| LATEST-API-LAMBDA-DEPLOY.json | API voice path deploy |
| LATEST-AUDIO-EXTRACT.json | MediaConvert audio |
| AGENT-CURATION-FLAGS.json | local flag mirror (live also on S3) |
| LATEST-PHASE2.json | green cutover truth |

**Non-authority:** `LATEST-SCENE-TAG-ENRICH*.log`, `hub/.build-cache/`, dry-invoke dumps.

**Product inventory:** `markland-makato-harness/docs/handoff/PORTFOLIO-INVENTORY.md`
