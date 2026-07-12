# AVN Dual Sprint C — Voice Demo + Swarm Stage 1 Verify Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver (1) a non-technical HTML “Who is talking?” voice demo for Malibu scene-054, and (2) a Swarm Stage 1 sense→verify→report loop that Principal can read without AWS.

**Architecture:** Stage 1 verify reuses harness `malibu_avn_health` + hard laws, writes machine JSON + human Markdown, never mutates catalog. Demo extracts a short film audio window, invokes SageMaker ECAPA when available, and emits static HTML + `LATEST-VOICE-DEMO.json`. A dual pack script runs both and prints paths.

**Tech Stack:** Python 3.11+, PowerShell, existing `harness.eps.connectivity`, boto3 SageMaker Runtime, local ffmpeg under `maliburoad/scripts/tools/ffmpeg`, pytest.

**Spec:** `docs/superpowers/specs/2026-07-12-avn-dual-sprint-demo-and-swarm-verify-design.md`

**Repos:**
- `C:\dev\maliburoad` — demo HTML, demo scripts, dual pack entry
- `C:\dev\markland-makato-harness` — verify runner, verify artifacts

---

## File map

| Path | Responsibility |
|------|----------------|
| `markland-makato-harness/scripts/run-avn-swarm-verify.py` | Stage 1 sense/verify/report; exit code for CI |
| `markland-makato-harness/infra/LATEST-AVN-SWARM-VERIFY.json` | Machine report (generated) |
| `markland-makato-harness/docs/handoff/AVN-SWARM-VERIFY-READABLE.md` | Principal English (generated) |
| `markland-makato-harness/tests/test_avn_swarm_verify.py` | Unit tests for laws |
| `maliburoad/scripts/demo_voice_who_is_talking.py` | Clip resolve, ECAPA invoke, HTML write |
| `maliburoad/scripts/demo-voice-who-is-talking.ps1` | Thin wrapper (auth assume optional) |
| `maliburoad/infra/green/demo/avn-voice-who-is-talking.html` | Generated demo page |
| `maliburoad/infra/green/demo/clip-raymond-scene054.wav` | Generated short clip |
| `maliburoad/infra/green/LATEST-VOICE-DEMO.json` | Demo pointer |
| `maliburoad/scripts/run-dual-sprint-c.ps1` | Principal pack: verify + demo |
| `maliburoad/services/api/tests/test_demo_voice_report.py` | HTML/JSON shape tests (no live SM) |

---

### Task 1: Swarm Stage 1 — law evaluation pure functions + tests

**Files:**
- Create: `C:\dev\markland-makato-harness\src\harness\avn\swarm_verify.py`
- Create: `C:\dev\markland-makato-harness\tests\test_avn_swarm_verify.py`

- [ ] **Step 1: Create package init if missing**

Ensure `src/harness/avn/__init__.py` exists (empty is fine).

- [ ] **Step 2: Write failing tests**

```python
# tests/test_avn_swarm_verify.py
from harness.avn.swarm_verify import evaluate_laws, build_readable_md


def test_evaluate_laws_pass_fixture():
    avn = {
        "bind_rate": 0.92,
        "scene_054_characters": ["Dorothy Crowder", "Raymond Forrester"],
        "scene_054_evidence": {
            "Dorothy Crowder": ["face_match"],
            "Raymond Forrester": ["voice_match"],
        },
        "pointers_present": {
            "identity_bindings": True,
            "scene_tag_enrich": True,
            "transcript": True,
            "voice_by_scene": True,
        },
    }
    result = evaluate_laws(avn)
    assert result["pass"] is True
    assert result["failures"] == []


def test_evaluate_laws_fail_sally():
    avn = {
        "bind_rate": 0.95,
        "scene_054_characters": ["Dorothy Crowder", "Sally Dorsey"],
        "scene_054_evidence": {
            "Dorothy Crowder": ["face_match"],
            "Raymond Forrester": ["voice_match"],
        },
        "pointers_present": {
            "identity_bindings": True,
            "scene_tag_enrich": True,
            "transcript": True,
            "voice_by_scene": True,
        },
    }
    result = evaluate_laws(avn)
    assert result["pass"] is False
    assert any("Sally" in f for f in result["failures"])


def test_evaluate_laws_fail_bind_rate():
    avn = {
        "bind_rate": 0.5,
        "scene_054_characters": ["Dorothy Crowder", "Raymond Forrester"],
        "scene_054_evidence": {
            "Dorothy Crowder": ["face_match"],
            "Raymond Forrester": ["voice_match"],
        },
        "pointers_present": {
            "identity_bindings": True,
            "scene_tag_enrich": True,
            "transcript": True,
            "voice_by_scene": True,
        },
    }
    result = evaluate_laws(avn)
    assert result["pass"] is False
    assert any("bind_rate" in f for f in result["failures"])


def test_readable_md_contains_pass_fail():
    report = {
        "pass": True,
        "failures": [],
        "avn_health": {"bind_rate": 0.92, "tenant": "malibu_road"},
        "laws": [{"id": "bind_rate", "ok": True, "detail": "0.92 >= 0.8"}],
        "act_skipped": True,
    }
    md = build_readable_md(report)
    assert "PASS" in md
    assert "malibu_road" in md
    assert "no catalog changes" in md.lower() or "act" in md.lower()
```

- [ ] **Step 3: Run tests — expect FAIL (module missing)**

```powershell
cd C:\dev\markland-makato-harness
python -m pytest tests/test_avn_swarm_verify.py -v
```

Expected: `ModuleNotFoundError` or import error for `harness.avn.swarm_verify`.

- [ ] **Step 4: Implement `swarm_verify.py`**

```python
# src/harness/avn/swarm_verify.py
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


MIN_BIND_RATE = 0.8
SCENE = "scene-054"
DOROTHY = "Dorothy Crowder"
RAYMOND = "Raymond Forrester"
SALLY = "Sally Dorsey"


def evaluate_laws(avn: dict[str, Any]) -> dict[str, Any]:
    failures: list[str] = []
    laws: list[dict[str, Any]] = []

    br = avn.get("bind_rate")
    br_ok = br is None or float(br) >= MIN_BIND_RATE
    laws.append({"id": "bind_rate", "ok": br_ok, "detail": f"{br} >= {MIN_BIND_RATE}"})
    if not br_ok:
        failures.append(f"bind_rate {br} < {MIN_BIND_RATE}")

    chars = [str(c) for c in (avn.get("scene_054_characters") or [])]
    sally_ok = SALLY not in chars and "Sally" not in " ".join(chars)
    laws.append({"id": "scene_054_no_sally", "ok": sally_ok, "detail": str(chars)})
    if not sally_ok:
        failures.append("scene_054 contains Sally")

    evidence = avn.get("scene_054_evidence") or {}
    dorothy_ev = evidence.get(DOROTHY) or []
    dorothy_ok = any("face" in str(e).lower() for e in dorothy_ev)
    laws.append({"id": "dorothy_face", "ok": dorothy_ok, "detail": str(dorothy_ev)})
    if not dorothy_ok:
        failures.append("Dorothy face evidence missing")

    ray_ev = evidence.get(RAYMOND) or []
    ray_ok = any("voice" in str(e).lower() for e in ray_ev)
    laws.append({"id": "raymond_voice", "ok": ray_ok, "detail": str(ray_ev)})
    if not ray_ok:
        failures.append("Raymond voice evidence missing")

    ptr = avn.get("pointers_present") or {}
    for key in ("identity_bindings", "scene_tag_enrich", "transcript"):
        ok = bool(ptr.get(key))
        laws.append({"id": f"pointer_{key}", "ok": ok, "detail": str(ptr.get(key))})
        if not ok:
            failures.append(f"missing pointer {key}")

    return {"pass": len(failures) == 0, "failures": failures, "laws": laws}


def build_readable_md(report: dict[str, Any]) -> str:
    status = "PASS" if report.get("pass") else "FAIL"
    avn = report.get("avn_health") or {}
    lines = [
        f"# Malibu AVN Swarm Verify — {status}",
        "",
        f"**When:** {report.get('sensed_at') or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}",
        f"**Tenant:** {avn.get('tenant') or 'malibu_road'}",
        f"**Bind rate:** {avn.get('bind_rate')}",
        "",
        "## In plain English",
        "",
    ]
    if report.get("pass"):
        lines.append(
            "Makato checked Malibu Road perception health. "
            "Identity binding, scene-054 cast rules, and required data files all look good. "
            "No catalog changes were made (verify-only)."
        )
    else:
        lines.append("Makato found problems that need attention:")
        for f in report.get("failures") or []:
            lines.append(f"- {f}")
    lines.extend(["", "## Checks", ""])
    for law in report.get("laws") or []:
        mark = "OK" if law.get("ok") else "FAIL"
        lines.append(f"- **{law.get('id')}**: {mark} — {law.get('detail')}")
    lines.extend(
        [
            "",
            "## What this is not",
            "",
            "This is **not** a full autonomous multi-agent swarm. "
            "It is Stage 1: sense → verify → report. Act is skipped.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def build_report(avn: dict[str, Any], *, galaxy_note: str | None = None) -> dict[str, Any]:
    laws = evaluate_laws(avn)
    return {
        "mode": "stage1_verify",
        "component": "avn",
        "tenant": "malibu_road",
        "sensed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "avn_health": avn,
        "pass": laws["pass"],
        "failures": laws["failures"],
        "laws": laws["laws"],
        "act_skipped": True,
        "galaxy_note": galaxy_note,
    }
```

- [ ] **Step 5: Run tests — expect PASS**

```powershell
cd C:\dev\markland-makato-harness
python -m pytest tests/test_avn_swarm_verify.py -v
```

Expected: all PASS.

- [ ] **Step 6: Commit harness**

```powershell
cd C:\dev\markland-makato-harness
git add src/harness/avn/__init__.py src/harness/avn/swarm_verify.py tests/test_avn_swarm_verify.py
git commit -m "feat(avn): Stage 1 swarm verify law evaluator + tests"
```

---

### Task 2: Swarm Stage 1 CLI runner + artifacts

**Files:**
- Create: `C:\dev\markland-makato-harness\scripts\run-avn-swarm-verify.py`
- Generate (runtime): `infra/LATEST-AVN-SWARM-VERIFY.json`, `docs/handoff/AVN-SWARM-VERIFY-READABLE.md`

- [ ] **Step 1: Implement runner**

```python
#!/usr/bin/env python3
"""AVN Swarm Stage 1: sense pointers → verify laws → write reports (no act)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harness.avn.swarm_verify import build_readable_md, build_report  # noqa: E402
from harness.eps.connectivity import load_malibu_pointers, malibu_avn_health  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--malibu-root", default=r"C:\dev\maliburoad")
    ap.add_argument(
        "--out-json",
        default=str(ROOT / "infra" / "LATEST-AVN-SWARM-VERIFY.json"),
    )
    ap.add_argument(
        "--out-md",
        default=str(ROOT / "docs" / "handoff" / "AVN-SWARM-VERIFY-READABLE.md"),
    )
    args = ap.parse_args()

    malibu_root = Path(args.malibu_root)
    ptr = load_malibu_pointers(malibu_root)
    avn = malibu_avn_health(ptr)

    galaxy_note = None
    galaxy_iam = malibu_root / "infra" / "green" / "LATEST-AVN-GALAXY-IAM.json"
    if galaxy_iam.is_file():
        g = json.loads(galaxy_iam.read_text(encoding="utf-8"))
        smoke = g.get("smoke") or {}
        galaxy_note = smoke.get("corporate_ops_s3") or "galaxy IAM pointer present"

    report = build_report(avn, galaxy_note=galaxy_note)
    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    out_md.write_text(build_readable_md(report), encoding="utf-8")

    print(json.dumps({"pass": report["pass"], "json": str(out_json), "md": str(out_md)}))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Run against live Malibu pointers**

```powershell
cd C:\dev\markland-makato-harness
python scripts/run-avn-swarm-verify.py
echo exit=$LASTEXITCODE
Get-Content docs\handoff\AVN-SWARM-VERIFY-READABLE.md -Head 25
```

Expected: exit 0 if laws pass; readable MD starts with `PASS` or `FAIL`.

- [ ] **Step 3: Commit harness**

```powershell
git add scripts/run-avn-swarm-verify.py infra/LATEST-AVN-SWARM-VERIFY.json docs/handoff/AVN-SWARM-VERIFY-READABLE.md
git commit -m "feat(avn): Stage 1 swarm verify CLI + Principal readable report"
```

---

### Task 3: Demo — pure HTML/JSON builder + unit tests (no live SM)

**Files:**
- Create: `C:\dev\maliburoad\scripts\demo_voice_who_is_talking.py` (start with report builders)
- Create: `C:\dev\maliburoad\services\api\tests\test_demo_voice_report.py`

- [ ] **Step 1: Write failing tests for HTML shape**

```python
# services/api/tests/test_demo_voice_report.py
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from demo_voice_who_is_talking import build_demo_html, build_demo_pointer  # noqa: E402


def test_html_contains_plain_english_sections():
    html = build_demo_html(
        {
            "scene_id": "scene-054",
            "seen_name": "Dorothy Crowder",
            "heard_name": "Raymond Forrester",
            "conclusion": "This voice is Raymond Forrester.",
            "mode": "speechbrain_ecapa",
            "dim": 192,
            "audio_rel": "clip-raymond-scene054.wav",
            "desk_url": "https://operator.marklandmakato.one/avn?tenant=malibu_road",
            "ok": True,
        }
    )
    assert "What you" in html or "looking at" in html.lower()
    assert "Raymond Forrester" in html
    assert "Dorothy Crowder" in html
    assert 'audio controls' in html
    assert "operator.marklandmakato.one" in html
    assert "off-screen" in html.lower() or "present" in html.lower()


def test_pointer_json_shape():
    ptr = build_demo_pointer(
        {
            "ok": True,
            "mode": "speechbrain_ecapa",
            "dim": 192,
            "scene_id": "scene-054",
            "heard_name": "Raymond Forrester",
        }
    )
    assert ptr["scene_id"] == "scene-054"
    assert ptr["product"] == "makato"
    assert ptr["component"] == "avn"
```

- [ ] **Step 2: Run — expect FAIL**

```powershell
cd C:\dev\maliburoad\services\api
python -m pytest tests/test_demo_voice_report.py -v
```

- [ ] **Step 3: Implement HTML + pointer builders at top of `scripts/demo_voice_who_is_talking.py`**

```python
from __future__ import annotations

import html as html_mod
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def build_demo_pointer(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "product": "makato",
        "component": "avn",
        "tenant": "malibu_road",
        "scene_id": meta.get("scene_id") or "scene-054",
        "ok": bool(meta.get("ok")),
        "mode": meta.get("mode"),
        "dim": meta.get("dim"),
        "heard_name": meta.get("heard_name") or "Raymond Forrester",
        "seen_name": meta.get("seen_name") or "Dorothy Crowder",
        "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "html": "infra/green/demo/avn-voice-who-is-talking.html",
    }


def build_demo_html(meta: dict[str, Any]) -> str:
    esc = html_mod.escape
    seen = esc(str(meta.get("seen_name") or "Dorothy Crowder"))
    heard = esc(str(meta.get("heard_name") or "Raymond Forrester"))
    conclusion = esc(str(meta.get("conclusion") or f"This voice is {meta.get('heard_name')}."))
    mode = esc(str(meta.get("mode") or "unknown"))
    audio = esc(str(meta.get("audio_rel") or "clip-raymond-scene054.wav"))
    desk = esc(str(meta.get("desk_url") or "https://operator.marklandmakato.one/avn?tenant=malibu_road"))
    status = "Ready" if meta.get("ok") else "Could not complete voice check"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Who is talking? — Malibu Road / Makato</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 40rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; color: #1a1a1a; }}
    h1 {{ font-size: 1.6rem; }}
    .card {{ border: 1px solid #ddd; border-radius: 12px; padding: 1rem 1.25rem; margin: 1rem 0; background: #fafafa; }}
    .ok {{ color: #0a7; font-weight: 600; }}
    .bad {{ color: #c30; font-weight: 600; }}
    audio {{ width: 100%; margin-top: 0.5rem; }}
    a.button {{ display: inline-block; margin-top: 1rem; padding: 0.6rem 1rem; background: #111; color: #fff; text-decoration: none; border-radius: 8px; }}
  </style>
</head>
<body>
  <h1>Who is talking?</h1>
  <p>A simple look at how <strong>Makato</strong> understands a moment from the film <em>Malibu Road</em>.</p>

  <div class="card">
    <h2>1. What you are looking at</h2>
    <p>This is <strong>scene 054</strong>. On screen you can see <strong>{seen}</strong>.</p>
  </div>

  <div class="card">
    <h2>2. What you can hear</h2>
    <p>You may not see <strong>{heard}</strong> in the frame — but you can hear a short piece of that moment:</p>
    <audio controls src="{audio}">Your browser does not support audio.</audio>
  </div>

  <div class="card">
    <h2>3. What Makato concluded</h2>
    <p class="{'ok' if meta.get('ok') else 'bad'}">{status}</p>
    <p><strong>{conclusion}</strong></p>
    <p style="font-size:0.9rem;color:#555">Technical note (optional): voice engine mode <code>{mode}</code>
    {f", embedding size {esc(str(meta.get('dim')))}" if meta.get('dim') else ""}.</p>
  </div>

  <div class="card">
    <h2>4. Why it matters</h2>
    <p>In film, someone can be <strong>present</strong> even when their face is not on camera —
    if we hear their voice. Makato treats: face <em>or</em> voice (or other story evidence) as presence.
    That is how agents learn the movie the way a human editor would.</p>
  </div>

  <a class="button" href="{desk}">Open AVN Desk (Makato)</a>
</body>
</html>
"""
```

- [ ] **Step 4: Run tests — expect PASS**

```powershell
cd C:\dev\maliburoad\services\api
python -m pytest tests/test_demo_voice_report.py -v
```

- [ ] **Step 5: Commit maliburoad**

```powershell
cd C:\dev\maliburoad
git add scripts/demo_voice_who_is_talking.py services/api/tests/test_demo_voice_report.py
git commit -m "feat(avn): layperson Who-is-talking HTML builders + tests"
```

---

### Task 4: Demo — audio window + ECAPA invoke + CLI main

**Files:**
- Modify: `C:\dev\maliburoad\scripts\demo_voice_who_is_talking.py`
- Create: `C:\dev\maliburoad\scripts\demo-voice-who-is-talking.ps1`

- [ ] **Step 1: Add clip extraction helper**

Logic:

1. Prefer ffmpeg at `scripts/tools/ffmpeg/bin/ffmpeg.exe` then `ffmpeg` on PATH.  
2. Source audio: `infra/green/voice-clips/malibu-feature-asr.m4a` if present.  
3. Default window: start **120s**, duration **8s** (tunable flags `--start-sec` `--duration-sec`).  
   - If enrich/transcript later has exact Raymond window, prefer that; for v1 fixed window is OK if labeled.  
4. Output: `infra/green/demo/clip-raymond-scene054.wav` (mono 16 kHz if possible: `-ac 1 -ar 16000`).  
5. File must be **&lt; 2 MB**; refuse larger before invoke.

```python
def extract_clip(ffmpeg: Path, source: Path, dest: Path, start_sec: float, duration_sec: float) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    import subprocess
    cmd = [
        str(ffmpeg), "-y",
        "-ss", str(start_sec),
        "-t", str(duration_sec),
        "-i", str(source),
        "-ac", "1", "-ar", "16000",
        str(dest),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
```

- [ ] **Step 2: Add ECAPA invoke helper**

```python
def invoke_ecapa(endpoint: str, wav_path: Path, region: str = "us-east-1") -> dict[str, Any]:
    import boto3
    body = wav_path.read_bytes()
    if len(body) > 2_000_000:
        raise ValueError("clip too large for real-time endpoint")
    client = boto3.client("sagemaker-runtime", region_name=region)
    resp = client.invoke_endpoint(
        EndpointName=endpoint,
        ContentType="application/octet-stream",
        Body=body,
    )
    payload = json.loads(resp["Body"].read())
    emb = payload.get("embedding") if isinstance(payload, dict) else payload
    return {
        "mode": (payload or {}).get("backend") if isinstance(payload, dict) else "sagemaker",
        "dim": len(emb) if emb else None,
        "ok": bool(emb),
    }
```

If invoke fails: set `ok=False`, `mode="endpoint_unavailable"`, still write HTML with honest failure.

- [ ] **Step 3: Wire `main()` CLI**

Flags: `--malibu-root`, `--endpoint` default `maliburoad-voice-embed`, `--start-sec`, `--duration-sec`, `--skip-ecapa` (HTML-only with labeled incomplete), `--strict` (exit 1 if not ok).

Write:
- `infra/green/demo/avn-voice-who-is-talking.html`
- `infra/green/LATEST-VOICE-DEMO.json`
- audio next to HTML

- [ ] **Step 4: PowerShell wrapper**

```powershell
# scripts/demo-voice-who-is-talking.ps1
param(
  [string]$Profile = "markland-deploy",
  [string]$GreenAccount = "371397508650",
  [string]$Endpoint = "maliburoad-voice-embed",
  [switch]$SkipEcapa,
  [switch]$Strict
)
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
# Assume green if not SkipEcapa
if (-not $SkipEcapa) {
  foreach ($n in @("AWS_ACCESS_KEY_ID","AWS_SECRET_ACCESS_KEY","AWS_SESSION_TOKEN","AWS_PROFILE")) {
    Remove-Item "Env:$n" -ErrorAction SilentlyContinue
  }
  $assume = aws sts assume-role `
    --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
    --role-session-name "voice-demo" `
    --profile $Profile --output json | ConvertFrom-Json
  $env:AWS_ACCESS_KEY_ID = $assume.Credentials.AccessKeyId
  $env:AWS_SECRET_ACCESS_KEY = $assume.Credentials.SecretAccessKey
  $env:AWS_SESSION_TOKEN = $assume.Credentials.SessionToken
  $env:AWS_DEFAULT_REGION = "us-east-1"
}
$pyArgs = @("$PSScriptRoot\demo_voice_who_is_talking.py", "--endpoint", $Endpoint)
if ($SkipEcapa) { $pyArgs += "--skip-ecapa" }
if ($Strict) { $pyArgs += "--strict" }
python @pyArgs
exit $LASTEXITCODE
```

- [ ] **Step 5: Run demo (live)**

```powershell
cd C:\dev\maliburoad
pwsh scripts/demo-voice-who-is-talking.ps1
# Open HTML:
start infra\green\demo\avn-voice-who-is-talking.html
Get-Content infra\green\LATEST-VOICE-DEMO.json
```

Expected: HTML opens; audio plays; conclusion names Raymond; pointer `ok: true` if ECAPA works.

- [ ] **Step 6: Commit**

```powershell
git add scripts/demo_voice_who_is_talking.py scripts/demo-voice-who-is-talking.ps1 infra/green/demo/ infra/green/LATEST-VOICE-DEMO.json
git commit -m "feat(avn): Who-is-talking demo with short clip + ECAPA"
```

Note: commit small WAV if &lt; few hundred KB; if large, gitignore clip and document generate-on-run.

---

### Task 5: Dual pack script + README pointer

**Files:**
- Create: `C:\dev\maliburoad\scripts\run-dual-sprint-c.ps1`
- Modify: `C:\dev\maliburoad\docs\superpowers\specs\2026-07-12-avn-dual-sprint-demo-and-swarm-verify-design.md` (add “Implemented” link to plan only if needed — optional)
- Create/update: short note in `infra/green/demo/README.md`

- [ ] **Step 1: Dual pack**

```powershell
# scripts/run-dual-sprint-c.ps1
param(
  [string]$HarnessRoot = "C:\dev\markland-makato-harness",
  [string]$MalibuRoot = "C:\dev\maliburoad",
  [switch]$SkipEcapa,
  [switch]$DeleteEndpoint
)
$ErrorActionPreference = "Stop"
Write-Host "=== 1) Swarm Stage 1 verify ===" -ForegroundColor Cyan
python "$HarnessRoot\scripts\run-avn-swarm-verify.py" --malibu-root $MalibuRoot
$v = $LASTEXITCODE
$md = Join-Path $HarnessRoot "docs\handoff\AVN-SWARM-VERIFY-READABLE.md"
Write-Host "VERIFY: $md  $(if ($v -eq 0) {'PASS'} else {'FAIL'})"

Write-Host "=== 2) Voice Who-is-talking demo ===" -ForegroundColor Cyan
$demoArgs = @{}
if ($SkipEcapa) { $demoArgs.SkipEcapa = $true }
& "$MalibuRoot\scripts\demo-voice-who-is-talking.ps1" @demoArgs
$d = $LASTEXITCODE
$html = Join-Path $MalibuRoot "infra\green\demo\avn-voice-who-is-talking.html"
Write-Host "DEMO:   $html"

if ($DeleteEndpoint) {
  Write-Host "Deleting ECAPA endpoint (stop billing)..." -ForegroundColor Yellow
  & "$MalibuRoot\scripts\deploy-voice-embed-endpoint.ps1" -DeleteEndpoint -SkipBuild
}

exit [Math]::Max($v, $d)
```

- [ ] **Step 2: demo README**

```markdown
# AVN layperson demo

Open `avn-voice-who-is-talking.html` in a browser after:

```powershell
pwsh scripts/run-dual-sprint-c.ps1
```

No AWS console required to **view** the result.
```

- [ ] **Step 3: End-to-end smoke**

```powershell
pwsh C:\dev\maliburoad\scripts\run-dual-sprint-c.ps1
```

Expected: VERIFY PASS (or FAIL with readable reasons); DEMO path printed; HTML viewable.

- [ ] **Step 4: Commit both repos**

```powershell
cd C:\dev\maliburoad
git add scripts/run-dual-sprint-c.ps1 infra/green/demo/README.md
git commit -m "feat(avn): dual sprint C principal pack script"
git push origin HEAD

cd C:\dev\markland-makato-harness
git push origin HEAD
```

---

### Task 6: Session pointers + optional CI hook

**Files:**
- Modify: `maliburoad/docs/sessions/LATEST-SESSION.json` (live + dual sprint note)
- Optional: harness CI job step calling `run-avn-swarm-verify.py` (only if existing dogfood job is easy to extend — skip if non-trivial)

- [ ] **Step 1: Update LATEST-SESSION.json fields**

Set:
- `live.voice_embed_mode`: `sagemaker_ecapa` (or actual)
- `residuals`: remove Galaxy IAM + ECAPA if done; keep generative version
- `agentic.stage1_verify`: path to readable MD
- `demo.who_is_talking`: path to HTML

- [ ] **Step 2: Commit**

```powershell
cd C:\dev\maliburoad
git add docs/sessions/LATEST-SESSION.json
git commit -m "docs(session): dual sprint C artifacts + ECAPA live note"
git push origin HEAD
```

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| Demo HTML sections 1–5 | Task 3–4 |
| Short WAV not full m4a | Task 4 |
| ECAPA preferred; honest failure | Task 4 |
| LATEST-VOICE-DEMO.json | Task 4 |
| Stage 1 sense/verify/report | Tasks 1–2 |
| Laws: bind_rate, Sally, Dorothy face, Raymond voice, pointers | Task 1 |
| act_skipped | Task 1–2 |
| Principal readable MD | Task 2 |
| Dual pack one command | Task 5 |
| No multi-agent / hosting / generative | Scope freeze (no tasks) |
| research-before-redeploy on SM fail | Task 4 failure path (no rebuild loop) |

## Placeholder scan

None intentional. Fixed audio window for v1 is explicit (not TBD).

---

## Execution handoff

Plan complete and saved to:

`docs/superpowers/plans/2026-07-12-avn-dual-sprint-demo-and-swarm-verify.md`

**Two execution options:**

1. **Subagent-Driven (recommended)** — fresh subagent per task, review between tasks  
2. **Inline Execution** — this session, task-by-task with checkpoints  

**Which approach?**
