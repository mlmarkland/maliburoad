# Malibu Phase C Conversion + Hygiene + Full-Catalog Agent Enrich — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tag and enrich every Malibu catalog scene with known cast + baseline metadata without per-scene HITL; refresh bootstrap docs; then close Phase C conversion (heroes → hub → GSC).

**Architecture:** New agent-curation step `scene_tag_enrich` mutates catalog in-process (bible mention + neighbor + optional face match), merges around `ops_manual`, strips stubs, sets provenance. Wired into `run_curation()` behind flags. Track D is docs-only. Track A is ops/HITL + hub deploy + GSC using existing scripts.

**Tech Stack:** Python FastAPI agent-curation, `character_suggest` helpers, cast-bible SSOT, Rekognition (optional face), S3 catalog publish, ops green, hub deploy PowerShell, pytest.

**Spec:** `docs/superpowers/specs/2026-07-11-malibu-phase-c-conversion-hygiene-design.md` (Principal approved 2026-07-11)

**Resolved defaults:**

| Param | Value |
|-------|--------|
| Soft max chars / scene | 6 |
| Face conf for scene tag | 96.0 (same as identity) |
| Neighbor | same `browse.act_segment`, reuse `character_suggest` radius |
| `ops_manual` | merge characters; fill-only other metadata |
| Film-unknown on Lambda | still CLI-only (no work in this plan) |

---

## File map

| File | Responsibility |
|------|----------------|
| `services/api/app/agent_curation/scene_tag_enrich.py` | **Create** — full-catalog character tag + metadata fill |
| `services/api/app/agent_curation/flags.py` | New flag defaults for scene_tag_enrich |
| `infra/green/AGENT-CURATION-FLAGS.json` | Green flag file parity |
| `services/api/app/agent_curation/run.py` | Call `apply_scene_tag_enrich` after character cards |
| `services/api/app/ops/character_suggest.py` | Reuse (import helpers; export if needed) |
| `services/api/tests/test_scene_tag_enrich.py` | **Create** — pure unit tests |
| `docs/CONTEXT-PORT.md` | Bootstrap truth refresh |
| `docs/sessions/LATEST-SESSION.json` | Session pointer refresh |
| `docs/superpowers/specs/2026-07-11-character-identity-perception-frame.md` | One-line CLI-only film-unknown (if not already) |
| `scripts/run-scene-tag-enrich.py` | **Create** — local CLI dry-run/live for Track E |
| `scripts/phase-c-hero-inventory.py` | **Create** — A1 hero inventory JSON report |
| `docs/gsc-handoff.md` | Existing — A5 checklist (no redesign) |
| `scripts/deploy-hub-green.ps1` | Existing — A4 |

---

## PR / commit DAG

```
Task D (hygiene docs) ───────────────────────────── parallel early
Task E1–E3 (scene_tag_enrich + wire + tests) ─────── main eng
        │
        ▼
Task E4 dry-run green → E5 live publish catalog
        │
        ▼
Task A1 inventory → A2 HITL (Principal) → A3 freeze
        │
        ▼
Task A4 hub deploy → A5 GSC
```

---

## Task D1: Bootstrap hygiene docs

**Files:**
- Modify: `docs/CONTEXT-PORT.md`
- Modify: `docs/sessions/LATEST-SESSION.json`
- Modify: `docs/superpowers/specs/2026-07-11-malibu-phase-c-conversion-hygiene-design.md` (status → Approved)

- [ ] **Step 1: Update CONTEXT-PORT header block**

Set:
- Branch `master` and current tip (run `git rev-parse --short HEAD`)
- Point **Character identity perception frame** + **Phase C conversion hygiene design** + **this plan**
- Green: API + ops deployed; identity Pipeline E live; film-unknown CLI-only
- Next: Track E scene_tag_enrich → Phase C heroes/GSC

- [ ] **Step 2: Update LATEST-SESSION.json**

Set at least:
```json
{
  "branch": "master",
  "featureBranch": null,
  "updatedAt": "<ISO now>",
  "title": "Phase C conversion + full-catalog agent enrich (A+D+E)",
  "identityPerceptionFrame": "docs/superpowers/specs/2026-07-11-character-identity-perception-frame.md",
  "phaseCConversionHygieneSpec": "docs/superpowers/specs/2026-07-11-malibu-phase-c-conversion-hygiene-design.md",
  "phaseCConversionHygienePlan": "docs/superpowers/plans/2026-07-11-malibu-phase-c-conversion-hygiene-plan.md",
  "nextHitl": "After Track E live: hero seo_published freeze → deploy-hub-green → GSC"
}
```

- [ ] **Step 3: Mark design status Approved**

In the design doc header: `Status: Approved (Principal 2026-07-11)`

- [ ] **Step 4: Commit**

```bash
git add docs/CONTEXT-PORT.md docs/sessions/LATEST-SESSION.json docs/superpowers/specs/2026-07-11-malibu-phase-c-conversion-hygiene-design.md
git commit -m "docs: refresh bootstrap for Phase C+E cycle (Track D hygiene)"
```

---

## Task E1: Flags + failing tests for scene_tag_enrich pure rules

**Files:**
- Modify: `services/api/app/agent_curation/flags.py`
- Modify: `infra/green/AGENT-CURATION-FLAGS.json`
- Create: `services/api/tests/test_scene_tag_enrich.py`

- [ ] **Step 1: Add flag defaults**

In `flags.py` `_DEFAULTS`, add:

```python
    "run_scene_tag_enrich": True,
    "scene_tag_max_chars": 6,
    "scene_tag_face_threshold": 96.0,
    "scene_tag_use_face_match": True,
    "scene_tag_use_bible_mention": True,
    "scene_tag_use_neighbor": True,
    "scene_tag_overwrite_stubs": True,
    "scene_tag_respect_ops_manual": True,
    "scene_tag_fill_metadata": True,
```

Mirror the same keys into `infra/green/AGENT-CURATION-FLAGS.json`.

- [ ] **Step 2: Write failing unit tests**

Create `services/api/tests/test_scene_tag_enrich.py`:

```python
"""Unit tests for scene_tag_enrich pure helpers (no AWS)."""
from __future__ import annotations

from app.agent_curation.scene_tag_enrich import (
    STUB_NAMES,
    merge_character_names,
    strip_stubs,
    apply_scene_tag_enrich,
)


def test_strip_stubs():
    assert strip_stubs(["Alex", "Raymond Forrester", "Morgan"]) == ["Raymond Forrester"]
    assert "Alex" in STUB_NAMES


def test_merge_ops_manual_keeps_principal_and_adds_agent():
    # ops_manual: never drop Principal chips; union agent
    out, sources = merge_character_names(
        existing=["Sally Dorsey"],
        suggested=[{"name": "Raymond Forrester", "source": "bible_mention"}],
        ops_manual=True,
        max_chars=6,
    )
    assert "Sally Dorsey" in out
    assert "Raymond Forrester" in out


def test_merge_non_manual_replaces_stubs():
    out, sources = merge_character_names(
        existing=["Alex", "Morgan"],
        suggested=[{"name": "Hugo Von Brandt", "source": "bible_mention"}],
        ops_manual=False,
        max_chars=6,
    )
    assert "Alex" not in out
    assert "Morgan" not in out
    assert out == ["Hugo Von Brandt"]


def test_apply_scene_tag_enrich_tags_bible_mention_and_provenance():
    catalog = {
        "assets": {
            "scenes": [
                {
                    "id": "sc-1",
                    "title": "Raymond Forrester meets the sheriff",
                    "metadata": {
                        "characters": ["Alex"],
                        "decode_blurb": "",
                        "mood_tags": [],
                        "locations": [],
                    },
                    "browse": {"act_segment": "A1.1"},
                }
            ]
        }
    }
    report = apply_scene_tag_enrich(catalog, dry_run=False, use_face_match=False)
    scene = catalog["assets"]["scenes"][0]
    assert "Raymond Forrester" in (scene["metadata"]["characters"] or [])
    assert "Alex" not in (scene["metadata"]["characters"] or [])
    assert scene["metadata"]["enrichment_source"] == "agent_curation"
    assert "bible_mention" in (scene["metadata"].get("character_sources") or [])
    assert report["field_writes"] >= 1
    assert report["scenes_tagged"] >= 1
```

- [ ] **Step 3: Run tests — expect FAIL (module missing)**

```bash
cd services/api
python -m pytest tests/test_scene_tag_enrich.py -v
```

Expected: `ModuleNotFoundError` or import error for `scene_tag_enrich`.

- [ ] **Step 4: Commit flags + tests**

```bash
git add services/api/app/agent_curation/flags.py infra/green/AGENT-CURATION-FLAGS.json services/api/tests/test_scene_tag_enrich.py
git commit -m "test(agent-curation): scene_tag_enrich flags + failing tests"
```

---

## Task E2: Implement `scene_tag_enrich.py`

**Files:**
- Create: `services/api/app/agent_curation/scene_tag_enrich.py`

- [ ] **Step 1: Implement module**

```python
"""Track E — full-catalog known-cast tag + baseline metadata (no HITL approve).

Policy: agent_curation may write metadata.characters for all scenes.
Preserves ops_manual chips; strips stubs; bible-only names.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

STUB_NAMES = frozenset({"Alex", "Morgan", "The Director", "Extra"})
AGENT_SOURCE = "agent_curation"


def strip_stubs(names: list[str]) -> list[str]:
    return [n for n in names if (n or "").strip() and n.strip() not in STUB_NAMES]


def merge_character_names(
    *,
    existing: list[str],
    suggested: list[dict[str, Any]],
    ops_manual: bool,
    max_chars: int = 6,
) -> tuple[list[str], list[str]]:
    """Return (display_names, source tags)."""
    sources: list[str] = []
    if ops_manual:
        base = strip_stubs(list(existing))
    else:
        base = strip_stubs(list(existing))
        # drop stubs already handled; start fresh from non-stubs only
        base = [n for n in base if n not in STUB_NAMES]

    by_lower: dict[str, str] = {n.lower(): n for n in base}
    for row in suggested:
        name = (row.get("name") or "").strip()
        if not name or name in STUB_NAMES:
            continue
        src = str(row.get("source") or "unknown")
        if name.lower() not in by_lower:
            by_lower[name.lower()] = name
            if src not in sources:
                sources.append(src)
        elif src not in sources:
            sources.append(src)

    # Prefer multi-source / principal later — stable alpha for determinism
    names = sorted(by_lower.values(), key=lambda s: s.lower())[: max(1, int(max_chars))]
    if not sources and names:
        sources = ["retained"]
    if not names:
        sources = sources or ["none"]
    return names, sources


def _is_ops_manual(meta: dict[str, Any]) -> bool:
    return (meta.get("enrichment_source") or "") in {"ops_manual", "ops_viewport"}


def _suggest_for_scene(
    catalog: dict[str, Any],
    scene: dict[str, Any],
    *,
    use_bible: bool,
    use_neighbor: bool,
) -> list[dict[str, Any]]:
    from app.ops.character_suggest import (
        _bible_mention_suggestions,
        _load_bible_cast,
        _neighbor_suggestions,
        _scene_characters,
        _STUB_SET,
    )

    cast = _load_bible_cast()
    meta = scene.get("metadata") or {}
    out: list[dict[str, Any]] = []
    if use_bible:
        out.extend(_bible_mention_suggestions(scene, cast))
    exclude = {r["name"].lower() for r in out}
    exclude.update(n.lower() for n in _scene_characters(meta) if n not in _STUB_SET)
    if use_neighbor:
        out.extend(_neighbor_suggestions(catalog, scene, exclude=exclude))
    return [r for r in out if r.get("name") not in STUB_NAMES]


def _face_match_suggestions(
    scene: dict[str, Any],
    *,
    threshold: float,
) -> list[dict[str, Any]]:
    """Best-effort: SearchFacesByImage on thumb if S3 key present. Empty on failure."""
    # Optional in v1: return [] if no thumb / no AWS / import fail.
    # Implementation may call rekognition_faces + character card linked faces.
    # Keep failures silent — bible/neighbor still run.
    try:
        from app.agent_curation.rekognition_faces import (
            load_image_jpeg_bytes,
            search_faces_by_image_bytes,  # if missing, implement thin wrapper
        )
    except Exception:
        return []
    # ... resolve bucket/key from scene; map ExternalImageId slug → display_name via cast bible
    return []


def _fill_metadata_empty(meta: dict[str, Any], scene: dict[str, Any]) -> int:
    """Fill empty mood_tags / locations from weak heuristics; return write count."""
    writes = 0
    # Minimal v1: leave mood/locations to caption_seo agent if empty;
    # only ensure keys exist as lists
    if meta.get("mood_tags") is None:
        meta["mood_tags"] = []
        writes += 1
    if meta.get("locations") is None:
        meta["locations"] = []
        writes += 1
    return writes


def apply_scene_tag_enrich(
    catalog: dict[str, Any],
    *,
    dry_run: bool = False,
    max_chars: int = 6,
    use_face_match: bool = True,
    use_bible_mention: bool = True,
    use_neighbor: bool = True,
    face_threshold: float = 96.0,
    respect_ops_manual: bool = True,
    fill_metadata: bool = True,
) -> dict[str, Any]:
    scenes = (catalog.get("assets") or {}).get("scenes") or []
    field_writes = 0
    scenes_tagged = 0
    scenes_empty = 0
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Two-pass neighbor: first bible+face all scenes, then neighbor pass
    for pass_name in ("seed", "neighbor"):
        for scene in scenes:
            if not isinstance(scene, dict):
                continue
            meta = scene.setdefault("metadata", {})
            ops_manual = respect_ops_manual and _is_ops_manual(meta)
            suggested: list[dict[str, Any]] = []
            if pass_name == "seed":
                if use_bible_mention:
                    suggested.extend(
                        _suggest_for_scene(
                            catalog, scene, use_bible=True, use_neighbor=False
                        )
                    )
                if use_face_match:
                    suggested.extend(
                        _face_match_suggestions(scene, threshold=face_threshold)
                    )
            else:
                if use_neighbor:
                    suggested.extend(
                        _suggest_for_scene(
                            catalog, scene, use_bible=False, use_neighbor=True
                        )
                    )

            existing = list(meta.get("characters") or [])
            if isinstance(existing, str):
                existing = [p.strip() for p in existing.split(",") if p.strip()]

            new_names, sources = merge_character_names(
                existing=existing,
                suggested=suggested,
                ops_manual=ops_manual,
                max_chars=max_chars,
            )

            if dry_run:
                if new_names != strip_stubs(existing) or sources:
                    field_writes += 1
                continue

            changed = False
            if new_names != existing:
                meta["characters"] = new_names
                changed = True
            meta["character_sources"] = sources
            meta["agent_tagged_at"] = now
            if not ops_manual:
                if meta.get("enrichment_source") not in {"ops_manual", "ops_viewport"}:
                    meta["enrichment_source"] = AGENT_SOURCE
                meta["enrichment_pass"] = max(int(meta.get("enrichment_pass") or 0), 1)
            if fill_metadata:
                field_writes += _fill_metadata_empty(meta, scene)
            if new_names:
                scenes_tagged += 1
            else:
                scenes_empty += 1
            if changed:
                field_writes += 1

    return {
        "agent": "scene_tag_enrich",
        "field_writes": field_writes,
        "scenes_total": len(scenes),
        "scenes_tagged": scenes_tagged,
        "scenes_empty": scenes_empty,
        "dry_run": dry_run,
    }
```

**Note for implementer:** Prefer importing public functions from `character_suggest` if private `_` imports fail in tests; if needed, add thin public wrappers in `character_suggest.py`:

```python
def bible_mention_suggestions(scene, cast): ...
def neighbor_suggestions(catalog, scene, exclude): ...
```

and use those from `scene_tag_enrich`.

- [ ] **Step 2: Run unit tests**

```bash
cd services/api
python -m pytest tests/test_scene_tag_enrich.py -v
```

Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add services/api/app/agent_curation/scene_tag_enrich.py services/api/app/ops/character_suggest.py
git commit -m "feat(agent-curation): scene_tag_enrich known-cast batch tag"
```

---

## Task E3: Wire into `run_curation` + CLI

**Files:**
- Modify: `services/api/app/agent_curation/run.py`
- Create: `scripts/run-scene-tag-enrich.py`
- Modify: `services/api/tests/test_agent_curation.py` (or add to `test_scene_tag_enrich.py` a run_curation dry_run smoke if fixtures exist)

- [ ] **Step 1: Wire after `apply_character_cards`**

In `run.py`, after the `run_characters` block:

```python
    if flags.get("run_scene_tag_enrich", True) and (autopublish or dry_run):
        try:
            from app.agent_curation.scene_tag_enrich import apply_scene_tag_enrich

            r = apply_scene_tag_enrich(
                catalog,
                dry_run=dry_run,
                max_chars=int(flags.get("scene_tag_max_chars") or 6),
                use_face_match=bool(flags.get("scene_tag_use_face_match", True)),
                use_bible_mention=bool(flags.get("scene_tag_use_bible_mention", True)),
                use_neighbor=bool(flags.get("scene_tag_use_neighbor", True)),
                face_threshold=float(flags.get("scene_tag_face_threshold") or 96.0),
                respect_ops_manual=bool(flags.get("scene_tag_respect_ops_manual", True)),
                fill_metadata=bool(flags.get("scene_tag_fill_metadata", True)),
            )
            report["agents"].append(r)
            report["field_writes_total"] += int(r.get("field_writes") or 0)
            report["scene_tag_enrich"] = r
        except Exception as exc:
            logger.exception("scene_tag_enrich failed")
            report["agents"].append(
                {"agent": "scene_tag_enrich", "error": str(exc), "field_writes": 0}
            )
```

- [ ] **Step 2: CLI script**

`scripts/run-scene-tag-enrich.py`:

```python
#!/usr/bin/env python3
"""CLI: full-catalog scene_tag_enrich (dry-run default)."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.agent_curation.publisher import load_local_catalog, write_local_catalog, publish_s3
from app.agent_curation.scene_tag_enrich import apply_scene_tag_enrich


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="write catalog + optional S3")
    ap.add_argument("--publish-s3", action="store_true")
    ap.add_argument("--no-face", action="store_true")
    args = ap.parse_args()
    catalog = load_local_catalog()
    report = apply_scene_tag_enrich(
        catalog,
        dry_run=not args.live,
        use_face_match=not args.no_face,
    )
    print(json.dumps(report, indent=2))
    if args.live:
        write_local_catalog(catalog)
        if args.publish_s3:
            print(json.dumps(publish_s3(catalog), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 3: Local dry-run smoke**

```bash
cd C:\dev\maliburoad
python scripts/run-scene-tag-enrich.py
```

Expected: JSON with `scenes_total` ≈ 886, `field_writes` > 0, `dry_run: true`.

- [ ] **Step 4: Commit**

```bash
git add services/api/app/agent_curation/run.py scripts/run-scene-tag-enrich.py
git commit -m "feat(agent-curation): wire scene_tag_enrich into run_curation + CLI"
```

---

## Task E4: Green dry-run then live catalog publish

**Files:** none new (ops/lambda already run curation)

- [ ] **Step 1: Dry-run via Lambda**

```powershell
$env:AWS_PROFILE = "markland-deploy"
# assume green OrganizationAccountAccessRole
$payload = '{"maliburoad_action":"agent_curation_run","dry_run":true,"force_no_publish":true}'
# write payload file + aws lambda invoke maliburoad-api
```

Expected: `ok=true`, agents include `scene_tag_enrich` (after deploy of new code), `publish.skipped_reason=dry_run`.

- [ ] **Step 2: Deploy API if code not yet on green**

```powershell
pwsh scripts/deploy-api-lambda-only.ps1
# uses S3 zip path for >50MB package
```

- [ ] **Step 3: Live local or Lambda with publish**

Prefer local first for inspectability:

```bash
python scripts/run-scene-tag-enrich.py --live --publish-s3
```

Then verify sample:

```powershell
# or ops API catalog read
python -c "import json; c=json.load(open('services/api/data/fan-catalog.json')); s=c['assets']['scenes']; print(sum(1 for x in s if any(n not in {'Alex','Morgan','The Director'} for n in (x.get('metadata') or {}).get('characters') or [])))"
```

Expected: large majority of scenes tagged; zero stub-only lists.

- [ ] **Step 4: Coverage gate**

Compute coverage %:

```
tagged_non_stub / scenes_total >= 0.95
```

If below 95%, enable face_match path + re-run seed pass; do **not** invent names.

- [ ] **Step 5: Commit catalog if repo tracks it**

Only if `fan-catalog.json` is normally committed after agent runs (follow repo convention). If S3 is SSOT, commit report JSON under `infra/green/LATEST-SCENE-TAG-ENRICH.json` instead.

```bash
git add infra/green/LATEST-SCENE-TAG-ENRICH.json
git commit -m "chore(green): scene_tag_enrich coverage report"
```

---

## Task A1: Hero inventory

**Files:**
- Create: `scripts/phase-c-hero-inventory.py`
- Create/update: `infra/green/LATEST-HERO-INVENTORY.json`

- [ ] **Step 1: Script**

```python
#!/usr/bin/env python3
"""A1: summarize hero scenes for Phase C freeze."""
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))
from app.agent_curation.publisher import load_local_catalog

catalog = load_local_catalog()
scenes = (catalog.get("assets") or {}).get("scenes") or []
heroes = []
for s in scenes:
    ops = s.get("ops") or {}
    if not ops.get("hero_scene"):
        continue
    meta = s.get("metadata") or {}
    heroes.append({
        "id": s.get("id"),
        "title": s.get("title"),
        "hero_rank": ops.get("hero_rank"),
        "seo_published": bool(ops.get("seo_published") or meta.get("seo_published")),
        "characters": meta.get("characters") or [],
        "enrichment_source": meta.get("enrichment_source"),
        "decode_blurb": bool((meta.get("decode_blurb") or "").strip()),
    })
heroes.sort(key=lambda h: (h.get("hero_rank") is None, h.get("hero_rank") or 999))
report = {
    "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "hero_count": len(heroes),
    "seo_published_count": sum(1 for h in heroes if h["seo_published"]),
    "with_characters": sum(1 for h in heroes if h["characters"]),
    "heroes": heroes,
}
out = ROOT / "infra" / "green" / "LATEST-HERO-INVENTORY.json"
out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: report[k] for k in report if k != "heroes"}, indent=2))
```

- [ ] **Step 2: Run and set target N**

```bash
python scripts/phase-c-hero-inventory.py
```

Record `target_seo_published` in inventory (Principal: default **min(40, hero_count)** or existing max_heroes flag).

- [ ] **Step 3: Commit**

```bash
git add scripts/phase-c-hero-inventory.py infra/green/LATEST-HERO-INVENTORY.json
git commit -m "chore(phase-c): hero inventory for conversion freeze"
```

---

## Task A2–A3: Principal HITL hero freeze (manual)

**Not automated code** — agent prepares ops checklist.

- [ ] **Step 1: Open ops** `https://ops.montgomerymarkland.com/catalog.html` hero lane  
- [ ] **Step 2: Review heroes** using Track E character chips (pre-filled)  
- [ ] **Step 3: Set `seo_published` on freeze set** (target N from A1)  
- [ ] **Step 4: Write freeze list** to `infra/green/LATEST-HERO-FREEZE.json`:

```json
{
  "frozen_at": "<ISO>",
  "scene_ids": ["...", "..."],
  "note": "Phase C hub deploy set"
}
```

- [ ] **Step 5: Commit freeze list**

```bash
git add infra/green/LATEST-HERO-FREEZE.json
git commit -m "chore(phase-c): freeze hero set for hub deploy"
```

---

## Task A4: Hub deploy

- [ ] **Step 1: Deploy hub green**

```powershell
$env:AWS_PROFILE = "markland-deploy"
pwsh scripts/deploy-hub-green.ps1
```

Expected: thumbs fetch, build, verify:seo pass, S3 sync, CF invalidation.

- [ ] **Step 2: Smoke landers**

Open 3–5 hero lander URLs from freeze list; confirm cast chips non-stub.

- [ ] **Step 3: Record** `infra/green/LATEST-HUB-DEPLOY.json` pointer (if script already writes `LATEST-STATUS` / phase files, update those only).

---

## Task A5: GSC

- [ ] **Step 1: Follow** `docs/gsc-handoff.md`  
- [ ] **Step 2: Submit / checklist** freeze lander URLs  
- [ ] **Step 3: Update** `infra/green/LATEST-GSC-CHECKLIST.json` status fields  
- [ ] **Step 4: Commit checklist state**

```bash
git add infra/green/LATEST-GSC-CHECKLIST.json docs/sessions/LATEST-SESSION.json
git commit -m "chore(phase-c): GSC checklist advanced after hub deploy"
```

---

## Task Final: Spec status + session close

- [ ] **Step 1: Mark design** `Status: Implemented` or `In progress` with date when E5+A5 done  
- [ ] **Step 2: LATEST-SESSION** summary of coverage % and hero N  
- [ ] **Step 3: Push master**

```bash
git push origin master
```

---

## Self-review (plan vs spec)

| Spec requirement | Task |
|------------------|------|
| Track D hygiene | D1 |
| Track E tag all scenes known cast, no HITL | E1–E5 |
| Track E metadata enrich | E2 `_fill_metadata_empty` + existing caption_seo in full_curation |
| Preserve ops_manual | E2 merge rules + tests |
| Strip stubs | E2 + tests |
| Autopublish / kill switch | E3 run_curation + E4 |
| Face match optional | E2 `_face_match_suggestions` + flags |
| Bible + neighbor | E2 via character_suggest |
| Track A heroes → hub → GSC | A1–A5 |
| Film-unknown CLI-only non-goal | Not in tasks (correct) |
| ≥95% coverage | E4 gate |

**Placeholder scan:** none intentional. Face match body may return `[]` in v1 if AWS wiring is heavy — still allowed; bible+neighbor must carry coverage.

---

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-07-11-malibu-phase-c-conversion-hygiene-plan.md`.

**Two execution options:**

1. **Subagent-Driven (recommended)** — fresh subagent per task, review between tasks  
2. **Inline Execution** — this session, executing-plans style with checkpoints  

Which approach?
