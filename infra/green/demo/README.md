# AVN layperson demo

Open `avn-voice-who-is-talking.html` in a browser after:

```powershell
pwsh scripts/run-dual-sprint-c.ps1
```

No AWS console required to **view** the result.

## Paths

| Artifact | Path |
|----------|------|
| HTML report | `infra/green/demo/avn-voice-who-is-talking.html` |
| Clip audio | `infra/green/demo/clip-raymond-scene054.wav` |
| Pointer JSON | `infra/green/LATEST-VOICE-DEMO.json` |

Optional flags on the pack script: `-SkipEcapa` (no SageMaker invoke), `-DeleteEndpoint` (tear down ECAPA after demo).
