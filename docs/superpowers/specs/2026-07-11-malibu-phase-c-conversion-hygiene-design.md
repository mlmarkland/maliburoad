# Malibu next cycle — Phase C conversion + hygiene + full-catalog agent enrich

**Date:** 2026-07-11  
**Status:** Draft for Principal review (brainstorm approved: A+D + full-scene agent tag/enrich)  
**Audience:** Malibu ENG sessions, Makato product sequencing, ops operators  
**Repo:** `maliburoad` · green `371397508650`  
**Related:**  
- Conversion phase — `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md`  
- Character chips / suggest (HITL UX) — `docs/superpowers/specs/2026-06-23-pr-ops-ux-1-2-character-chips-design.md`  
- Identity perception frame — `docs/superpowers/specs/2026-07-11-character-identity-perception-frame.md`  
- Agent curation plane — `docs/superpowers/specs/2026-07-11-malibu-agent-curation-plane-v2-grok-rekog-design.md`  
- GSC — `docs/gsc-handoff.md`

---

## 1. Intent

Run **two parallel tracks** in one cycle:

| Track | Name | Outcome |
|-------|------|---------|
| **A** | Phase C conversion closeout | Heroes → `seo_published` → hub landers → GSC |
| **D** | Bootstrap hygiene | CONTEXT-PORT / LATEST-SESSION / pointers match master + green |
| **E** *(Principal add)* | Full-catalog agent tag + enrich | **Every scene** gets known-cast characters + appropriate metadata **without HITL approve** |

**North star for E:** Catalog is useful for fan facets, Studio, and scorecard *before* Montgomery finishes hero-by-hero review. HITL remains for **conversion publish quality** (which heroes go public / GSC), not for every character chip on 886 scenes.

---

## 2. Policy: HITL vs agent write

This cycle **intentionally diverges** from PR-OPS-UX-1/2’s “never auto-save suggestions” rule for the **agent curation plane only**.

| Write class | Who | Requires Principal approve? |
|-------------|-----|-----------------------------|
| Scene `metadata.characters` (cast bible names only) | Agent batch | **No** |
| Scene metadata enrichment (mood, locations, decode, marketing fields as defined below) | Agent batch | **No** |
| Character cards / actor linkage in `assets.characters[]` | Agent (existing AC-3) | **No** (already autopublish-capable) |
| Identity face densify (Pipeline E) | Agent / CLI | **No** for grow; Principal only for hard renames / new seeds |
| Film-unknown harvest | CLI only | Principal rename of clusters |
| Hero selection, rank, `seo_published`, hub lander copy polish | Ops + Principal | **Yes** (conversion gate) |
| GSC submit / Search Console | Principal or delegated | **Yes** if Google account gate |
| Overwrite of `enrichment_source: ops_manual` | — | **No overwrite** of Principal fields (merge, don’t clobber) |

**Provenance:** Agent writes set:

```text
metadata.enrichment_source = "agent_curation"   # or keep ops_manual if already set
metadata.enrichment_pass    = max(prior, N)
metadata.agent_tagged_at    = ISO-8601
metadata.character_sources  = ["face_match"|"bible_mention"|"neighbor"|"cooccur", ...]
```

If `enrichment_source == ops_manual` (or `ops_viewport` with Principal edits):

- **Characters:** union agent suggestions with existing; never delete Principal chips; never reintroduce stubs.
- **Other metadata:** fill only empty fields; do not replace non-empty Principal text.

---

## 3. Track E — Full-catalog character tag + metadata enrich

### 3.1 Goals

1. **Every scene** in the fan catalog (≈886) has `metadata.characters` populated only from **cast bible / known identity slugs** (no Alex/Morgan/Director stubs).  
2. **Every scene** has a baseline metadata pack appropriate to available signals (see §3.3).  
3. Batch runs via **agent curation** (`run_curation` / ops dry-run → live) with **autopublish to S3** when kill-switch is off.  
4. Fan facets and Studio stop depending on stub fallbacks for tagged scenes.  
5. Does **not** require Montgomery to Accept chips per scene.

### 3.2 Character assignment algorithm (ordered)

For each scene asset:

1. **Strip stubs** — remove `Alex`, `Morgan`, `The Director`, `Extra` from `metadata.characters` if present.  
2. **Face match (when evidence exists)** — map scene thumb / mezz frame faces against Rekognition collection `maliburoad-char-identity` (or linked face ids on character cards); attach bible display names at ≥ identity high conf (default **96%** for face, or existing collection threshold for card links).  
3. **Bible mention** — reuse `character_suggest._bible_mention_suggestions` over title, decode_blurb, marketing, captions.  
4. **Neighbor / cooccur** — within `browse.act_segment` (and optional ±N temporal neighbors), propagate high-confidence bible names with source `neighbor` / `cooccur`.  
5. **Cap + rank** — soft max characters per scene (e.g. 6); prefer principal cast + multi-source agreement.  
6. **Write** — set `metadata.characters` to sorted unique display names; record sources; set provenance as in §2.

**Out of scope for auto-tag:** inventing cast; web celebrity ID; film-unknown clusters without Principal rename.

### 3.3 Metadata pack (“appropriate enrichment”)

Minimum viable pack per scene (fill-if-empty unless noted):

| Field | Source / agent |
|-------|----------------|
| `metadata.characters` | §3.2 |
| `metadata.mood_tags` | Existing caption/SEO or chop-rank heuristics; Grok optional if `use_grok` |
| `metadata.locations` | Bible/title/decode heuristics + existing enrichment agents |
| `metadata.decode_blurb` or marketing blurb | Caption-SEO agent if empty and confidence ≥ flag threshold |
| Browse facets | `enrich_catalog_browse` refresh after batch |
| Timecodes / act segment | Already from browse pipeline; re-run if missing |

Do **not** require perfect film-critic copy on all 886 scenes. Prefer **structured, non-stub, facet-useful** fields over long prose.

### 3.4 Execution surface

| Surface | Behavior |
|---------|----------|
| `POST /ops/catalog/agent-curation/run` `full_curation` | Includes new **scene_tag_enrich** agent step |
| Flags | `run_scene_tag_enrich: true`, `scene_tag_enrich_overwrite_stubs: true`, `scene_tag_respect_ops_manual: true` |
| Dry-run | Computes diffs; no S3 publish |
| Live | Writes local catalog + `publish_s3` when autopublish |
| Kill switch | `AGENT_CURATION_AUTOPUBLISH=0` or flags `autopublish: false` |

New module (implementation plan detail): e.g. `agent_curation/scene_tag_enrich.py` orchestrating suggest + face evidence + write.

### 3.5 Success metrics (Track E)

- ≥ **95%** of scenes have ≥1 non-stub `metadata.characters` entry **or** explicit empty-after-scan with `character_sources: ["none"]` logged.  
- **0** scenes retain only stub-only character lists.  
- `enrichment_source` is `agent_curation` or `ops_manual` (never blank stub-only).  
- Fan facet smoke: no Alex/Morgan on sample of 20 random scenes.  
- Dry-run report: field_writes count + coverage % before live publish.

---

## 4. Track A — Phase C conversion closeout

Unchanged intent from brainstorm; now **feeds on** Track E tags.

```
Hero pool (ops) → Principal HITL review (rank, copy, seo fields)
    → seo_published
    → hub landers + thumbs
    → deploy-hub-green
    → GSC checklist / submit
```

| Stage | Work |
|-------|------|
| **A1 Inventory** | Heroes: stub / reviewed / `seo_published` counts; blockers |
| **A2 Curation** | HITL on hero set only; characters pre-filled by Track E |
| **A3 Publish freeze** | Freeze hero id list before hub deploy |
| **A4 Hub deploy** | `scripts/deploy-hub-green.ps1` + verify:seo |
| **A5 GSC** | `docs/gsc-handoff.md` |

**Success (A):** Target N heroes `seo_published` set after A1; hub live for that set; GSC checklist advanced; conversion scorecard smoke not regressed.

---

## 5. Track D — Hygiene

| Deliverable |
|-------------|
| Update `docs/CONTEXT-PORT.md` — master tip, identity frame, Phase C+E next, green API/ops live |
| Update `docs/sessions/LATEST-SESSION.json` — branch master, title, identity + conversion next |
| Document film-unknown as **CLI-only** (ops button expected to 409 on Lambda) |
| Char-ref S3 SSOT: `s3://…/fan/char-ref-preview/` for Lambda seeds |
| No unrelated catalog archaeology |

**Success (D):** New session bootstrap without stale “identity deploy deferred” or wrong branch.

---

## 6. Sequencing

```
D hygiene (hours)                    ────────────────────────┐
E1 scene_tag_enrich implement+test   ────┐                   │ parallel
E2 dry-run green                     ────┤                   │
E3 live autopublish catalog          ────┘                   │
A1 inventory (uses E tags if ready)  ────────────────────────┤
A2–A3 Principal hero HITL            ──── after E3 preferred ┤
A4 hub deploy                        ──── after freeze       │
A5 GSC                               ──── after hub          ┘
```

**Preferred order:** D ∥ E1 → E2 → E3 → A1–A5.  
A1 can start before E3 with degraded character chips; do not freeze heroes until E3 if characters are the review long pole.

---

## 7. Explicit non-goals

- Productizing film-unknown parallel harvest on Lambda (stays CLI).  
- Makato Operator corpus/EPS deepen (separate cycle).  
- Blue teardown.  
- Auto-`seo_published` on all scenes (conversion gate stays HITL).  
- Mass rename of typo face-crop files (aliases only).

---

## 8. CLI-only reminder (ops honesty)

**Film-unknown / identity_secondary** remains:

- Implemented as `scripts/run-film-unknown-parallel.py` (process pool, staging dirs, multi-collection).  
- Green Lambda has no monorepo → API returns 409 / error.  
- Not required for Track E (known-cast tagging uses seeds + collection, not unknown discovery).

---

## 9. Testing & verification

| Layer | Check |
|-------|--------|
| Unit | scene_tag_enrich pure rules: stub strip, bible-only, ops_manual merge |
| Unit | flags defaults for new keys |
| Dry-run green | `agent_curation_run` dry_run + force_no_publish; coverage stats |
| Live | publish_s3; sample 20 scenes via API/ops |
| Hub | verify:seo after A4 |
| Regression | ops_manual scene still has Principal characters after batch |

---

## 10. Open parameters (set in plan / A1)

| Param | Default proposal | Set when |
|-------|------------------|----------|
| Min face conf for scene tag | 96 | Plan |
| Soft max chars / scene | 6 | Plan |
| Hero target N for A3 | After A1 inventory | A1 |
| Neighbor window | same act_segment | Plan |

---

## 11. Approval

- Brainstorm: A+D approved; Principal added full-scene agent tag/enrich without HITL.  
- This doc captures A + D + **E**.  
- **Next:** Principal review of this file → `/writing-plans` implementation plan → execute.

---

*End of design.*
