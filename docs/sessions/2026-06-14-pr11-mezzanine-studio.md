# Session log — PR-11 mezzanine + studio

**Session ID:** `019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b`  
**Date:** 2026-06-14  
**Branch:** `pr-11-fan-catalog-design`  
**Grok transcript:** `C:\Users\19727\.grok\sessions\C%3A%5Cdev%5Cmaliburoad\019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b\updates.jsonl`

---

## Goals

1. Recover crashed Fargate mezzanine encode session (7 GB `MalibuRoad_MotionPicture.mp4`)
2. Run cloud pipeline: Drive ingest → MediaConvert HLS → scene detect → catalog refresh
3. Sync catalog to API/hub and deploy
4. Execute PR-11d — Studio Quick/Custom dual workflow UI

---

## Outcomes

### PR-11i — Cloud mezzanine pipeline (complete)

- **Source:** Google Drive → S3 `fan/film/source/MalibuRoad_MotionPicture.mp4` (~7.64 GB)
- **Mezzanine:** S3 `fan/film/mezzanine/` — 1,013 HLS segments, ~2.4 GB, `master.m3u8`
- **Scenes:** `fan/film/scenes.json` — **886 scenes**, **5914 sec** (~98 min)
- **Catalog:** Lambda refresh → `fan/catalog.json` + API `fan-catalog.json`

**Pipeline fixes applied:**

| Issue | Fix |
|-------|-----|
| CodeBuild GitHub auth | S3 zip source in deploy script |
| gdown permissions | Sharing view URL + Editor access |
| `skip_drive_ingest` Choice crash | `IsPresent` + default `false` |
| MediaConvert params | `CodecProfile` / `CodecLevel` |
| Scene-detect OpenCV | `opencv-python-headless` |
| FrameTimecode API | `get_seconds()` not `.seconds` |
| Catalog refresh skip MC | `master_playlist_key` via `States.Format` |

**Resume flags:** `scripts/start-cloud-mezzanine.ps1 -SkipDriveIngest -SkipMediaConvert -NoWait`

### Catalog sync + deploy (complete)

- Pulled S3 catalog/scenes → `services/api/data/fan-catalog.json`, `hub/data/*`
- Live API: **886 scenes** on `/fan/catalog` and `/fan/scenes`
- Commit: `ec0d2f8` — *Sync full-feature fan catalog: 886 scenes, 98min mezzanine*
- Fan API tests: **14/14 pass**

### PR-11d — Studio UI (complete)

- **Quick Create:** 3 lanes (still / one-sheet / scene) + Random + style packs + output modes + audio retain
- **Custom Create:** Stills | One-sheets | Movie tabs, 9/page gallery, mobile carousel
- **Quick scenes:** capped at **7 non-spoiler** scenes
- Commit: `6d6face` — deployed to https://www.montgomerymarkland.com/studio.html

**Files changed:** `hub/studio.html`, `hub/js/studio.js`, `hub/css/studio.css`

---

## Key commits (chronological tail)

| SHA | Message |
|-----|---------|
| `33e6726` | Add SkipDriveIngest path when feature MP4 already on S3 |
| `a0b5bf5` | Fix drive-ingest Google Drive sharing view URL |
| `a44ecc6` | Fix MediaConvert CodecProfile/CodecLevel + Choice state |
| `354f0ee` | Fix scene-detect OpenCV + SkipMediaConvert resume |
| `4324595` | Fix FrameTimecode API for scenedetect 0.6.4 |
| `146e3da` | Fix catalog refresh when MediaConvert skipped |
| `ec0d2f8` | Sync full-feature fan catalog: 886 scenes, 98min mezzanine |
| `6d6face` | PR-11d: Studio Quick/Custom dual workflow UI |
| `b002a80` | PR-11e: Studio scene browse — 9-cell act×segment navigator |
| `7852cd0` | fix(studio): share links on hub domain, not API |
| `c5b30a7` | feat(gen): external poll GC, style prompts, Grok resolution |

---

## Completed 2026-06-15 (this session)

| Item | Notes |
|------|-------|
| **PR-11e scene browse** | 3×3 matrix / mobile tabs; 886 scenes in placeholder act-thirds; spec + plan shipped |
| **Share link hardening** | `www.montgomerymarkland.com/s/{id}`; CloudFront proxies `/s/*` to API |
| **PR-11h gen GC** | `app/gen/gc.py` — external poll timeouts by ingest/slice/prompt/remix chain |
| **Style prompts** | `gen_style_prompts.json` woven into `build_prompt()` for all adapters |
| **Studio stability** | Poll cancellation, failure backdrop, gallery loading state |

---

## Backlog (logged 2026-06-14+)

| ID | Task |
|----|------|
| **PR-11d-follow-up** | Studio **Download** button — fetch presigned `preview_url` → blob → standard browser save dialog |
| **PR-11-advanced-studio** | Reference/video upload + use-last-generation as reference |
| **PR-11e-browse-c** | Mood/location/character facet chips when ops enrichment ≥ 1 |

---

## Next session should pick up

| PR | Task |
|----|------|
| **PR-11f** | `ops/catalog.html` — pins, spoiler, metadata, director act cuts, BYOK integrations |
| **PR-11g** | `decode.html` ritual — 60s dwell, checklist, cookie unlock |
| **PR-11e-browse-c** | Facet chips + real act boundaries from ops |

---

## Untracked local artifacts (do not commit)

- `services/lambda/mezzanine_*/boto3*` — pip install trees
- `infra/godaddy-swagger.json`
- `infra/mezzanine-pipeline/LATEST-DEPLOY.json`