# Scene Scout Loop Preview Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Scene Scout shows pre-baked looping WebM previews inline (option C) and expands to a larger loop + lazy scrub in the reject panel so operators can verify agentic enrichment before rejecting.

**Architecture:** Batch-generate `fan/loops/{scene_id}.webm` from mezzanine bounds (320px VP9, 8fps, ≤15s), store `loop_preview_key` on catalog scenes, presign via new fan API endpoints, wire `film-intel.js` to batch-fetch loops after retrieve with viewport-gated autoplay, and lazy-load existing `preview-clip` only when scrub `<details>` opens.

**Tech Stack:** Python 3.12, FFmpeg (libvpx-vp9), FastAPI, vanilla ops JS, S3 presign (creative source bucket), existing `preview-clip` pipeline.

**Spec:** `docs/superpowers/specs/2026-06-25-scene-scout-loop-preview-design.md` (approved)

---

## File map

| File | Responsibility |
|------|----------------|
| `scripts/generate_scene_loop_previews.py` | Encode loops locally, patch catalog `loop_preview_key` |
| `services/api/app/fan/catalog_api.py` | `asset_loop_preview_url`, `batch_loop_preview_urls` |
| `services/api/app/main.py` | Route registration |
| `services/api/tests/test_loop_preview.py` | API tests |
| `ops/film-intel.html` | Reject panel loop + scrub markup |
| `ops/js/film-intel.js` | Loop batch load, IO autoplay, scrub transport |
| `ops/css/ops.css` | `.scene-loop-wrap--sm/--lg`, scrub transport |
| `markland-makato-harness/src/harness/fractalizer/corpus.py` | Optional `loop_preview_key` on `SceneRecord` |
| `markland-makato-harness/src/harness/fractalizer/read_api.py` | Optional field on retrieve hits |

---

## Task 1: Loop encode script

**Files:**
- Create: `scripts/generate_scene_loop_previews.py`
- Test: manual smoke (no pytest for script v1)

- [ ] **Step 1: Create script skeleton**

Create `scripts/generate_scene_loop_previews.py`:

```python
#!/usr/bin/env python3
"""Backfill fan/loops/*.webm scene loop previews for Scene Scout (PR-SS-LOOP-1)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATHS = (
    REPO_ROOT / "services" / "api" / "data" / "fan-catalog.json",
    REPO_ROOT / "hub" / "data" / "fan-catalog.json",
)
LOOP_PREFIX = "fan/loops/"
MAX_LOOP_SEC = 15.0


def load_catalog(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_catalog(path: Path, catalog: dict) -> None:
    path.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")


def ffmpeg_bin(repo_root: Path) -> str | None:
    bundled = repo_root / "scripts" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if bundled.exists():
        return str(bundled)
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return "ffmpeg"
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def scene_loop_from_mezzanine(
    *,
    mezzanine_mp4: Path,
    start_tc: str,
    duration_sec: float,
    out_path: Path,
    ffmpeg: str,
) -> bool:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    duration = min(max(duration_sec, 0.5), MAX_LOOP_SEC)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        start_tc,
        "-i",
        str(mezzanine_mp4),
        "-t",
        f"{duration:.3f}",
        "-vf",
        "scale=320:-2:flags=fast_bilinear,fps=8,format=yuv420p",
        "-an",
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "42",
        "-b:v",
        "0",
        "-y",
        str(out_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False
    return out_path.exists() and out_path.stat().st_size >= 2048
```

- [ ] **Step 2: Add catalog iteration + patch logic**

Append to the same file:

```python
def patch_catalog_loops(catalog: dict) -> int:
    patched = 0
    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        scene_id = scene.get("id")
        if not scene_id:
            continue
        key = f"{LOOP_PREFIX}{scene_id}.webm"
        if scene.get("loop_preview_key") != key:
            scene["loop_preview_key"] = key
            patched += 1
    return patched


def generate_loops(
    *,
    catalog_path: Path,
    source_dir: Path,
    loop_dir: Path,
    force: bool,
    patch_only: bool,
) -> tuple[int, int, list[str]]:
    catalog = load_catalog(catalog_path)
    created = 0
    skipped = 0
    missing: list[str] = []

    if patch_only:
        patched = patch_catalog_loops(catalog)
        save_catalog(catalog_path, catalog)
        print(f"Catalog patched: {patched} loop_preview_key entries")
        return 0, 0, []

    mezzanine_mp4 = source_dir / "film" / "source" / "MalibuRoad_MotionPicture.mp4"
    ffmpeg = ffmpeg_bin(REPO_ROOT)
    if not ffmpeg or not mezzanine_mp4.exists():
        raise SystemExit("ffmpeg and mezzanine MP4 required (fan-ingest/film/source/)")

    for scene in (catalog.get("assets") or {}).get("scenes") or []:
        scene_id = scene.get("id")
        start_tc = scene.get("start_tc")
        duration_sec = float(scene.get("duration_sec") or 0)
        if not scene_id or not start_tc or duration_sec <= 0:
            missing.append(f"{scene_id or '?'}: missing start_tc/duration_sec")
            continue
        out_path = loop_dir / f"{scene_id}.webm"
        if out_path.exists() and not force and out_path.stat().st_size >= 2048:
            skipped += 1
            continue
        if scene_loop_from_mezzanine(
            mezzanine_mp4=mezzanine_mp4,
            start_tc=start_tc,
            duration_sec=duration_sec,
            out_path=out_path,
            ffmpeg=ffmpeg,
        ):
            created += 1
        else:
            missing.append(f"{scene_id}: ffmpeg loop encode failed")

    patched = patch_catalog_loops(catalog)
    save_catalog(catalog_path, catalog)
    print(f"Catalog patched: {patched} loop_preview_key entries")
    return created, skipped, missing


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate scene loop preview WebMs")
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATHS[0])
    parser.add_argument("--source-dir", type=Path, default=REPO_ROOT / "fan-ingest")
    parser.add_argument("--loop-dir", type=Path, default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--patch-catalog-only", action="store_true")
    args = parser.parse_args()
    loop_dir = args.loop_dir or (args.source_dir / "loops")
    loop_dir.mkdir(parents=True, exist_ok=True)
    created, skipped, missing = generate_loops(
        catalog_path=args.catalog,
        source_dir=args.source_dir,
        loop_dir=loop_dir,
        force=args.force,
        patch_only=args.patch_catalog_only,
    )
    print(f"Loops created: {created}")
    print(f"Loops skipped: {skipped}")
    for line in missing[:20]:
        print(f"  - {line}")
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 3: Smoke-test one scene locally**

Run (requires mezzanine MP4 in `fan-ingest`):

```bash
cd C:\dev\maliburoad
python scripts/generate_scene_loop_previews.py --catalog services/api/data/fan-catalog.json
```

Then verify a short scene file:

```powershell
Get-Item fan-ingest/loops/scene-274.webm | Select-Object Name, Length
```

Expected: file exists, `Length` between 40_000 and 200_000 bytes.

- [ ] **Step 4: Sync catalog to hub copy**

```powershell
Copy-Item services/api/data/fan-catalog.json hub/data/fan-catalog.json
```

- [ ] **Step 5: Commit**

```bash
git add scripts/generate_scene_loop_previews.py services/api/data/fan-catalog.json hub/data/fan-catalog.json
git commit -m "feat: generate scene loop preview WebMs for Scene Scout"
```

---

## Task 2: Upload loops to green S3

**Files:**
- Modify: none (ops command)

- [ ] **Step 1: Sync loops to creatives-source bucket**

```powershell
cd C:\dev\maliburoad
$Bucket = "maliburoad-creatives-source-371397508650"
aws s3 sync fan-ingest/loops "s3://$Bucket/fan/loops" `
  --content-type video/webm `
  --exclude "*" --include "*.webm" `
  --profile markland-deploy `
  --region us-east-1
```

Expected: ~836 objects uploaded (or delta on re-run).

- [ ] **Step 2: Spot-check scene-274 object**

```powershell
aws s3 ls "s3://maliburoad-creatives-source-371397508650/fan/loops/scene-274.webm" --profile markland-deploy --region us-east-1
```

Expected: object listed with size ≥ 2048.

---

## Task 3: Loop preview API

**Files:**
- Modify: `services/api/app/fan/catalog_api.py`
- Modify: `services/api/app/main.py`
- Create: `services/api/tests/test_loop_preview.py`

- [ ] **Step 1: Write failing tests**

Create `services/api/tests/test_loop_preview.py`:

```python
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@patch("app.fan.catalog_api.presigned_thumb_url", return_value="https://example.com/loop.webm")
def test_fan_asset_loop_preview(mock_url):
    response = client.get("/fan/assets/scene-001/loop-preview")
    assert response.status_code == 200
    data = response.json()
    assert data["asset_id"] == "scene-001"
    assert data["url"] == "https://example.com/loop.webm"
    assert data["expires_in"] == 3600
    assert "start_tc" in data
    assert "end_tc" in data


def test_fan_asset_loop_preview_missing_key():
    with patch("app.fan.catalog_api.get_asset", return_value={"id": "scene-x", "thumb_key": "fan/thumbs/x.webp"}):
        response = client.get("/fan/assets/scene-x/loop-preview")
    assert response.status_code == 404
    assert "loop_preview_key" in response.json()["detail"]


@patch("app.fan.catalog_api.presigned_thumb_url", return_value="https://example.com/loop.webm")
def test_fan_asset_loop_previews_batch(mock_url):
    response = client.get("/fan/assets/loop-previews?ids=scene-001,scene-002,missing-id")
    assert response.status_code == 200
    data = response.json()
    assert len(data["loops"]) == 2
    assert len(data["errors"]) == 1
    assert data["errors"][0]["asset_id"] == "missing-id"


def test_fan_asset_loop_previews_batch_limit():
    ids = ",".join(f"scene-{i:03d}" for i in range(1, 26))
    response = client.get(f"/fan/assets/loop-previews?ids={ids}")
    assert response.status_code == 400
    assert "24" in response.json()["detail"]
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd C:\dev\maliburoad\services\api
python -m pytest tests/test_loop_preview.py -v
```

Expected: FAIL — `asset_loop_preview_url` not defined / 404 routes.

- [ ] **Step 3: Add catalog_api helpers**

In `services/api/app/fan/catalog_api.py`, after `asset_thumb_url`:

```python
def asset_loop_preview_url(asset_id: str) -> dict[str, Any]:
    asset_id = validate_asset_id(asset_id)
    asset = get_asset(asset_id, include_spoilers=True)
    if not asset:
        raise ValueError(f"Unknown asset_id: {asset_id}")
    loop_key = asset.get("loop_preview_key")
    if not loop_key:
        raise ValueError(f"Asset {asset_id} has no loop_preview_key")
    return {
        "asset_id": asset_id,
        "url": presigned_thumb_url(loop_key),
        "expires_in": 3600,
        "start_tc": asset.get("start_tc"),
        "end_tc": asset.get("end_tc"),
        "duration_sec": asset.get("duration_sec"),
    }


def batch_loop_preview_urls(asset_ids: list[str]) -> dict[str, Any]:
    loops: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for raw_id in asset_ids:
        try:
            loops.append(asset_loop_preview_url(raw_id))
        except ValueError as exc:
            errors.append({"asset_id": raw_id, "error": str(exc)})
    return {"loops": loops, "errors": errors}
```

- [ ] **Step 4: Register routes in main.py**

Add **before** `@app.get("/fan/assets/{asset_id}/thumb")` (batch route must precede `{asset_id}` paths):

```python
@app.get("/fan/assets/loop-previews")
def fan_asset_loop_previews_batch(ids: str = Query(..., min_length=1)):
    from app.fan.catalog_api import batch_loop_preview_urls

    asset_ids = [part.strip() for part in ids.split(",") if part.strip()]
    if not asset_ids:
        raise HTTPException(status_code=400, detail="ids query parameter is required")
    if len(asset_ids) > 24:
        raise HTTPException(status_code=400, detail="Maximum 24 asset ids per request")
    return batch_loop_preview_urls(asset_ids)


@app.get("/fan/assets/{asset_id}/loop-preview")
def fan_asset_loop_preview(asset_id: str):
    from app.fan.catalog_api import asset_loop_preview_url

    try:
        return asset_loop_preview_url(asset_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
```

- [ ] **Step 5: Run tests**

```bash
cd C:\dev\maliburoad\services\api
python -m pytest tests/test_loop_preview.py -v
```

Expected: PASS (4 tests).

- [ ] **Step 6: Commit**

```bash
git add services/api/app/fan/catalog_api.py services/api/app/main.py services/api/tests/test_loop_preview.py
git commit -m "feat: presign scene loop preview WebM endpoints"
```

---

## Task 4: Scene Scout UI — loops + scrub

**Files:**
- Modify: `ops/film-intel.html`
- Modify: `ops/js/film-intel.js`
- Modify: `ops/css/ops.css`

- [ ] **Step 1: Add reject panel markup**

In `ops/film-intel.html`, inside `#reject-form`, insert **before** the Scene metric row:

```html
          <div id="reject-loop-wrap" class="scene-loop-wrap scene-loop-wrap--lg" hidden>
            <video id="reject-loop-video" class="scene-loop" muted loop playsinline preload="none"></video>
            <button type="button" class="btn btn-ghost btn-sm scene-loop-play" id="reject-loop-play" hidden>Play preview</button>
          </div>
          <details id="reject-scrub-details" class="scene-scrub-details">
            <summary>Scrub scene</summary>
            <p class="placeholder scene-scrub-status" id="reject-scrub-status">Opens a seekable clip for frame-level verify.</p>
            <div class="scene-scrub-video-wrap" hidden id="reject-scrub-video-wrap">
              <video id="reject-scrub-video" class="scene-scrub-video" controls playsinline preload="metadata"></video>
            </div>
            <div class="scene-scrub-transport" hidden id="reject-scrub-transport">
              <button type="button" class="btn btn-ghost btn-sm" id="reject-scrub-back">−1s</button>
              <input type="range" id="reject-scrub-range" class="scene-scrub-range" min="0" max="1000" value="0" aria-label="Scene position">
              <button type="button" class="btn btn-ghost btn-sm" id="reject-scrub-fwd">+1s</button>
            </div>
            <div class="metric-row" hidden id="reject-scrub-playhead-row">
              <span>Playhead</span><code id="reject-scrub-playhead">00:00:00</code>
            </div>
            <label class="checkbox-inline" hidden id="reject-scrub-loop-wrap">
              <input type="checkbox" id="reject-scrub-loop" checked> Loop scene
            </label>
          </details>
```

- [ ] **Step 2: Add CSS**

Append to `ops/css/ops.css`:

```css
.scene-loop-wrap {
  position: relative;
  background: #000;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid rgba(196, 77, 255, 0.25);
}

.scene-loop-wrap--sm {
  width: 120px;
  min-width: 120px;
  height: 68px;
}

.scene-loop-wrap--lg {
  width: 100%;
  max-height: 40vh;
  margin-bottom: 0.75rem;
}

.scene-loop,
.scene-scrub-video {
  width: 100%;
  height: 100%;
  display: block;
  object-fit: cover;
  background: #000;
}

.scene-loop-wrap--lg .scene-loop {
  max-height: 40vh;
  object-fit: contain;
}

.scene-loop-play {
  position: absolute;
  inset: 0;
  margin: auto;
  height: fit-content;
  width: fit-content;
  background: rgba(10, 6, 18, 0.75);
}

.scene-scrub-details {
  margin: 0.75rem 0;
}

.scene-scrub-details summary {
  cursor: pointer;
  color: var(--neon);
  font-size: 0.85rem;
}

.scene-scrub-transport {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.scene-scrub-range {
  flex: 1;
  accent-color: var(--accent);
}

.scene-scrub-video-wrap {
  margin-top: 0.5rem;
  background: #000;
  border-radius: 8px;
  overflow: hidden;
}
```

- [ ] **Step 3: Add loop + scrub helpers to film-intel.js**

At top of IIFE after `let statusPayload = null;` add:

```javascript
  const loopUrlBySceneId = new Map();
  const previewClipCache = new Map();
  let loopObserver = null;
  let scrubClipDuration = 0;
  let scrubClipStartSec = 0;
```

Add helper block (before `renderSceneResults`):

```javascript
  function parseTc(tc) {
    const m = /^(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,3}))?$/.exec((tc || "").trim());
    if (!m) return 0;
    const base = Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]);
    const frac = m[4] ? Number(m[4].padEnd(3, "0").slice(0, 3)) / 1000 : 0;
    return base + frac;
  }

  function formatTc(seconds) {
    const total = Math.max(0, Number(seconds) || 0);
    const h = Math.floor(total / 3600);
    const rem = total % 3600;
    const m = Math.floor(rem / 60);
    const s = rem % 60;
    const whole = Math.floor(s);
    const ms = Math.round((s - whole) * 1000);
    if (ms > 0) return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}.${String(ms).padStart(3, "0").slice(0, 3)}`;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(whole).padStart(2, "0")}`;
  }

  function createLoopVideo(url, { small = true } = {}) {
    const wrap = document.createElement("div");
    wrap.className = `scene-loop-wrap ${small ? "scene-loop-wrap--sm" : "scene-loop-wrap--lg"}`;
    const video = document.createElement("video");
    video.className = "scene-loop";
    video.muted = true;
    video.loop = true;
    video.playsInline = true;
    video.preload = "none";
    video.src = url;
    wrap.appendChild(video);
    if (loopObserver) loopObserver.observe(wrap);
    return { wrap, video };
  }

  async function loadLoopUrls(sceneIds) {
    loopUrlBySceneId.clear();
    if (!sceneIds.length) return;
    const ids = sceneIds.slice(0, 24).join(",");
    try {
      const data = await api(`/fan/assets/loop-previews?ids=${encodeURIComponent(ids)}`);
      for (const row of data.loops || []) {
        if (row.asset_id && row.url) loopUrlBySceneId.set(row.asset_id, row.url);
      }
    } catch {
      /* fall back to thumbs per row */
    }
  }

  async function loadSceneThumbFallback(container, sceneId) {
    await loadSceneThumb(container, sceneId);
  }

  function mountResultPreview(container, sceneId) {
    const url = loopUrlBySceneId.get(sceneId);
    if (!url) {
      container.className = "scene-thumb-wrap";
      void loadSceneThumbFallback(container, sceneId);
      return;
    }
    const { wrap, video } = createLoopVideo(url, { small: true });
    video.addEventListener("error", () => {
      container.replaceChildren();
      container.className = "scene-thumb-wrap";
      void loadSceneThumbFallback(container, sceneId);
    });
    container.replaceChildren(wrap);
  }

  function ensureLoopObserver() {
    if (loopObserver) return;
    loopObserver = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          const video = entry.target.querySelector("video.scene-loop");
          if (!video) continue;
          if (entry.isIntersecting && entry.intersectionRatio >= 0.35) {
            void video.play().catch(() => {});
          } else {
            video.pause();
          }
        }
      },
      { threshold: [0, 0.35, 1] }
    );
  }

  function bindRejectLoop(hit) {
    const wrap = $("reject-loop-wrap");
    const video = $("reject-loop-video");
    const playBtn = $("reject-loop-play");
    if (!wrap || !video) return;
    const url = loopUrlBySceneId.get(hit.scene_id);
    wrap.hidden = !url;
    if (!url) return;
    video.src = url;
    video.currentTime = 0;
    void video.play().catch(() => {
      if (playBtn) playBtn.hidden = false;
    });
    if (playBtn) {
      playBtn.hidden = true;
      playBtn.onclick = () => void video.play().catch(() => showError("Could not start playback."));
    }
  }

  function resetScrubPanel() {
    for (const id of [
      "reject-scrub-video-wrap",
      "reject-scrub-transport",
      "reject-scrub-playhead-row",
      "reject-scrub-loop-wrap",
    ]) {
      const el = $(id);
      if (el) el.hidden = true;
    }
    const status = $("reject-scrub-status");
    if (status) {
      status.textContent = "Opens a seekable clip for frame-level verify.";
      status.hidden = false;
    }
    const video = $("reject-scrub-video");
    if (video) {
      video.pause();
      video.removeAttribute("src");
      video.load();
    }
    scrubClipDuration = 0;
    scrubClipStartSec = 0;
  }

  async function loadScrubClip(hit) {
    const cacheKey = `${hit.scene_id}|${hit.start_tc}|${hit.end_tc}`;
    const status = $("reject-scrub-status");
    const videoWrap = $("reject-scrub-video-wrap");
    const transport = $("reject-scrub-transport");
    const playheadRow = $("reject-scrub-playhead-row");
    const loopWrap = $("reject-scrub-loop-wrap");
    const video = $("reject-scrub-video");
    if (!hit.start_tc || !hit.end_tc || !video) return;

    if (status) {
      status.textContent = "Generating preview…";
      status.hidden = false;
    }

    let clip = previewClipCache.get(cacheKey);
    if (!clip) {
      try {
        const params = new URLSearchParams({ start_tc: hit.start_tc, end_tc: hit.end_tc });
        clip = await api(`/fan/assets/${encodeURIComponent(hit.scene_id)}/preview-clip?${params}`);
        previewClipCache.set(cacheKey, clip);
      } catch (error) {
        if (status) status.textContent = error.message || "Scrub unavailable.";
        return;
      }
    }

    scrubClipStartSec = parseTc(hit.start_tc);
    scrubClipDuration = Number(clip.duration_sec) || Math.max(0, parseTc(hit.end_tc) - scrubClipStartSec);
    video.src = clip.url;
    video.currentTime = 0;
    if (status) status.hidden = true;
    if (videoWrap) videoWrap.hidden = false;
    if (transport) transport.hidden = false;
    if (playheadRow) playheadRow.hidden = false;
    if (loopWrap) loopWrap.hidden = false;
    syncScrubPlayhead(0);
  }

  function syncScrubPlayhead(offsetSec) {
    const playhead = $("reject-scrub-playhead");
    const range = $("reject-scrub-range");
    if (playhead) playhead.textContent = formatTc(scrubClipStartSec + offsetSec);
    if (range && scrubClipDuration > 0 && !range.matches(":active")) {
      range.value = String((offsetSec / scrubClipDuration) * 1000);
    }
  }

  function bindScrubTransport(hit) {
    const details = $("reject-scrub-details");
    const video = $("reject-scrub-video");
    const range = $("reject-scrub-range");
    const loopCb = $("reject-scrub-loop");
    if (!details || details.dataset.bound === "1") return;
    details.dataset.bound = "1";

    details.addEventListener("toggle", () => {
      if (!details.open || !selectedHit) return;
      void loadScrubClip(selectedHit);
    });

    video?.addEventListener("timeupdate", () => {
      if (!video || scrubClipDuration <= 0) return;
      syncScrubPlayhead(video.currentTime || 0);
      if (loopCb?.checked && (video.currentTime || 0) >= scrubClipDuration - 0.05) {
        video.currentTime = 0;
      }
    });

    range?.addEventListener("input", () => {
      if (!video || scrubClipDuration <= 0) return;
      const pct = Number(range.value) / 1000;
      video.currentTime = pct * scrubClipDuration;
      syncScrubPlayhead(video.currentTime);
    });

    $("reject-scrub-back")?.addEventListener("click", () => {
      if (!video) return;
      video.currentTime = Math.max(0, (video.currentTime || 0) - 1);
    });
    $("reject-scrub-fwd")?.addEventListener("click", () => {
      if (!video || scrubClipDuration <= 0) return;
      video.currentTime = Math.min(scrubClipDuration, (video.currentTime || 0) + 1);
    });
  }
```

- [ ] **Step 4: Wire search + select flows**

Replace `loadSceneThumb(thumb, hit.scene_id)` in `renderSceneResults` with:

```javascript
      mountResultPreview(thumb, hit.scene_id);
```

Update `searchScenes`:

```javascript
      const hits = data.hits || [];
      ensureLoopObserver();
      await loadLoopUrls(hits.map((h) => h.scene_id).filter(Boolean));
      renderSceneResults(hits);
```

Update `selectHit`:

```javascript
    bindRejectLoop(hit);
    resetScrubPanel();
    const details = $("reject-scrub-details");
    if (details) details.open = false;
```

Update `clearRejectSelection`:

```javascript
    const wrap = $("reject-loop-wrap");
    const video = $("reject-loop-video");
    if (video) {
      video.pause();
      video.removeAttribute("src");
    }
    if (wrap) wrap.hidden = true;
    resetScrubPanel();
```

In `bindEvents()` add:

```javascript
    bindScrubTransport();
```

- [ ] **Step 5: Manual verify locally**

```bash
cd C:\dev\maliburoad\services\api
uvicorn app.main:app --reload --port 8080
```

Open ops against local API (or deploy) and confirm:
1. Search `raymond` → inline loop autoplays when scrolled into view
2. Click Reject → large loop in panel
3. Open "Scrub scene" → MP4 loads and range seeks

- [ ] **Step 6: Commit**

```bash
git add ops/film-intel.html ops/js/film-intel.js ops/css/ops.css
git commit -m "feat: Scene Scout loop previews and lazy scrub verify"
```

---

## Task 5: Deploy

**Files:** none

- [ ] **Step 1: Deploy API green**

```powershell
cd C:\dev\maliburoad
pwsh scripts/deploy-api-green.ps1
```

- [ ] **Step 2: Deploy ops static**

```powershell
pwsh scripts/deploy-ops-green.ps1
```

- [ ] **Step 3: Production dogfood**

1. Hard-refresh `https://ops.montgomerymarkland.com/film-intel.html`
2. Search `raymond`
3. Confirm `scene-274` loop shows Raymond motion
4. Select → enlarged loop + scrub works

---

## Task 6 (optional): Harness `loop_preview_key` on retrieve hits

**Files:**
- Modify: `markland-makato-harness/src/harness/fractalizer/corpus.py`
- Modify: `markland-makato-harness/src/harness/fractalizer/read_api.py`
- Modify: `markland-makato-harness/tests/test_fractalizer_http.py`
- Modify: `markland-makato-harness/tests/fixtures/film_malibu_catalog.json` (one scene)

- [ ] **Step 1: Extend SceneRecord**

In `corpus.py`, add field `loop_preview_key: str | None` to dataclass and `scene_from_catalog_entry`.

- [ ] **Step 2: Add to retrieve hits**

In `read_api.py` hits dict: `"loop_preview_key": scene.loop_preview_key`

- [ ] **Step 3: Test**

```python
def test_retrieve_includes_loop_preview_key(reader):
    ...
    assert hit.get("loop_preview_key") == "fan/loops/scene-274.webm"
```

- [ ] **Step 4: Deploy harness** — `pwsh scripts/deploy.ps1` in harness repo.

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| `loop_preview_key` catalog field | Task 1 |
| WebM encode profile | Task 1 |
| S3 backfill | Task 2 |
| Single + batch presign API | Task 3 |
| Inline loop + IO autoplay | Task 4 |
| Reject panel large loop | Task 4 |
| Lazy scrub preview-clip | Task 4 |
| Thumb fallback | Task 4 |
| Harness optional field | Task 6 |
| Green deploy | Task 5 |

---

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-06-25-scene-scout-loop-preview.md`.

**Two execution options:**

1. **Subagent-Driven (recommended)** — fresh subagent per task, review between tasks, fast iteration  
2. **Inline Execution** — implement task-by-task in this session with checkpoints

Which approach do you want?