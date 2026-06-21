# Guided Remix Persona — Studio roadmap synthesis (Grok red team)

| Field | Value |
|-------|-------|
| **Date** | 2026-06-21 |
| **Status** | Approved — 2026-06-21 (principal) |
| **Owner** | Montgomery Markland |
| **Scope** | Fan Studio (`hub/studio.html`, `hub/js/*`, `services/api/app/gen/*`, `services/api/app/fan/*`) |
| **Authority** | Synthesizes Grok red-team review (2026-06-21) against shipped state + `2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`, `2026-06-20-studio-advanced-grok-v1-design.md`, `2026-06-20-mobile-ux-v1-design.md` |
| **North star** | Fans remix the **entire movie** without NLE skills; incremental path from short clips → full runtime |

---

## 1. Executive summary

Grok Advanced v1, mobile UX v1, and the fan completion loop are **functionally live**. The red-team review correctly identifies **feel** gaps (trim preview, progress stepper, pre-flight cost visibility) and a **persona gap** between Quick Create and Advanced: users who want expressive remix intent (“Dream logic”, “Remix as anime”) without scene-by-scene power UX.

This spec introduces **Guided Remix** as a third Studio persona and sequences four work phases (A–D). **Ignore all external timeline estimates** (days/weeks); sequencing follows dependency and conversion impact only.

**Immediate ops track unchanged:** hero curation → facet enrichment → GSC sitemap (`LATEST-SESSION.json` `nextStep`).

---

## 2. Grok red team — disposition matrix

### 2.1 Already shipped (do not re-roadmap)

| Grok suggestion | Evidence |
|-----------------|----------|
| Advanced tab + Grok Imagine 7 workflows | `2026-06-20-studio-advanced-grok-v1-design.md` live; 26/26 checklist |
| Mobile stepped Advanced + desktop single-page | `studio-mobile.js`, `2026-06-20-mobile-ux-v1-design.md` |
| Short / extender length controls | `gen_target_sec`, `gen_extend_sec`; xAI-shaped (not 15/30/45/60 ladder) |
| Chained status copy (backend) | `live_dispatch.py`: “Reimagining…”, “Adding +Ns…” via `job.message` |
| Pre-flight chain reject | `plan_grok_video_chain()`, 5-call cap |
| Rate limit (server) | `fan_rate_limit_per_hour` (50); error on exceed |
| Download + Watch funnel | Result sheet, share sheet, scorecard CTAs |
| Trim handles + ±1s nudge | Timeline panel + mobile PR-mobile-6 |
| Decode → Studio unlock | `decode.js`, `?decoder=unlocked`, spoiler browse |

### 2.2 Partial — Phase A polish (actionable)

| Gap | Current | Target |
|-----|---------|--------|
| Trim preview | Scene thumb only; mezzanine server-side | Low-res HLS scrubber synced to in/out |
| Generation progress UX | `job.message` in status line | Visible stepper: Reimagine → Extend → Finalize |
| Pre-flight estimate | Backend `planned_calls`; no UI | Chip before Create: “~3 steps · ~$0.XX” |
| Rate-limit feedback | 429 only | “12 / 50 creations left this hour” |
| Prompt prominence | Mid-form / step 4 | Hero control; after trim on mobile scene modes |
| Advanced discoverability | Tab label | Studio teaser + post-Decode Guided entry |
| Length micro-copy | Technical hints | “AI extends your trimmed scene automatically” |

### 2.3 Net-new — Phases B–D (actionable)

See §5–§8. **Guided Remix persona** (Phase C) is the highest-value product addition from the red-team review.

### 2.4 Ignore / defer

- Grok v1 vs v2 timeline compression (substantively identical phases)
- Wall-clock estimates (weeks, months)
- 15 / 30 / 45 / 60s ladder unless xAI API expands (keep match / 6 / 8 / 10 + extender add-seconds)
- Vague “Coherence mode” toggle until Phase B metrics exist
- Desktop keyboard shortcuts / drag-drop (low conversion priority)

---

## 3. Persona model (five surfaces)

| Persona | Studio surface | Decisions required | Maps to |
|---------|----------------|------------------|---------|
| **Viewer** | Watch / Decode | Watch or unlock | Funnel entry |
| **Casual** | Quick Create | Lane + style pack | `pack-*` resolver |
| **Guided** | **Style Remix** (new) | Style card + scope (short / long / whole) | §6 presets → gen dispatch |
| **Advanced** | Advanced tab | Source, scene, trim, output, prompt | Current Custom |
| **Director** | Ops catalog | Hero, acts, enrichment | Track 2 thin ops |

**Guided** sits between Casual and Advanced: more expressive than Quick, less cognitive load than full browse + trim + output matrix.

**Supersedes:** deferred `casual-quick-three-defaults` — fold into Guided style cards rather than a separate three-workflow Quick patch.

---

## 4. Phase overview (dependency order, not calendar)

```text
[Now]  Ops: hero curation → facets → GSC sitemap
         ↓
Phase A  Advanced polish (trim preview, stepper, rate UX, prompt visibility)
         ↓
Phase C  Guided Remix persona (style cards + scope) — can start UI parallel to A
         ↓
Phase B  Remix history + “Extend this remix”
         ↓
Phase D  Full-film remix entry + progressive unlock + long-form coherence
```

Phase C before B: Guided Remix delivers visible product win without Dynamo history schema. Phase B enables iteration loops that benefit Guided and Advanced equally.

---

## 5. Phase A — Advanced polish

**Goal:** Advanced *feels* complete for short-to-medium Grok remixes.

### 5.1 Deliverables

| ID | Deliverable | Files (indicative) |
|----|-------------|-------------------|
| A1 | Mezzanine trim scrubber (low-res, in/out sync) | **Done** `2026-06-21` — `GET /fan/assets/{id}/preview-clip`, `studio.js`, mobile deep |
| A2 | Grok stepper + pre-flight chip | **Done** `2026-06-21` — `POST /fan/jobs/plan`, `#studio-grok-progress` |
| A3 | Rate-limit meter | **Done** `2026-06-21` — `GET /fan/rate-limit`, `#studio-rate-limit` |
| A4 | Prompt + length UX pass | `studio.html`, `studio.js`, `studio-mobile.js` |
| A5 | Sample prompt chips (feeds Guided) | Reuse §6.2 preset strings |

### 5.2 Success

- User sees **exact trim region** before Create (moving image, not static thumb)
- User sees **planned Grok steps + rough cost** before committing
- Extender jobs show **phase stepper**, not one opaque line
- Zero new backend modes; presentation + one preview endpoint only

### 5.3 PR sketch

`PR-studio-trim-preview` · `PR-studio-grok-stepper` · `PR-studio-rate-ux` · `PR-studio-prompt-visibility`

---

## 6. Phase C — Guided Remix persona

**Goal:** Intent-first remixing for the **between Casual and Advanced** user.

### 6.1 Entry points

| Surface | Copy / behavior |
|---------|-----------------|
| Studio mode tab | **Guided** (third tab: Quick · **Guided** · Advanced) |
| Post-Decode unlock | Primary CTA: “Remix with a style” → Guided with Decoder-aware presets |
| Studio hero (mobile) | Card row under Quick: “Dream logic · Anime · VHS noir” |

### 6.2 Stylistic presets (v1 seed)

Plain-language cards. Each resolves to `{ style_id, prompt_fragment, default_output_mode, default_scope }`.

| Card label | User sees | Backend prompt fragment (additive) | Default scope |
|------------|-----------|-----------------------------------|---------------|
| **Dream logic** | “Surreal jumps, symbolic doubles, Lynch-adjacent drift” | dream logic, non-linear symbolism, subconscious noir | Short clip |
| **Remix as anime** | “Cel shading, heightened motion, stylized eyes” | anime-inspired cel shading, dramatic motion lines | Short clip |
| **VHS neo-noir** | “Grain, scan lines, 80s Malibu decay” | VHS aesthetic, analog noise, faded chroma | Short clip |
| **MK-Ultra fever** | “CIA psychedelia, conspiracy texture” | MK-Ultra psychedelic paranoia, period lab mood | Longer scene |
| **Neo-noir glitch** | “Digital corruption, neon rupture” | glitch art neo-noir, datamosh accents | Short clip |
| **Slow-burn dread** | “Long tension, minimal cuts” | slow-burn dread, extended atmospheric hold | Longer scene |

Decoder unlock may reveal **MK-Ultra fever** and spoiler-weighted scene picks; non-spoiler defaults for cold traffic.

Store in `data/guided-remix-presets.json` (hub + API); ops-editable later.

### 6.3 Scope picker (simple)

| Scope | User label | System behavior |
|-------|------------|-----------------|
| **Short** | “Short clip (~6–10s)” | Hero or random non-spoiler scene; trim ≈6s; `animated` short remix |
| **Longer** | “Longer scene (~30–60s)” | User-picked or act-weighted scene; extender path; `long_remix` |
| **Whole film** | “Whole movie remix” (badge: async) | Phase D entry; `queued_external` full-film job; honest wait UX |

Whole film **disabled in Guided v1 UI** until Phase D backend ships; show as locked teaser with waitlist copy.

### 6.4 Hidden complexity (server-side mapping)

```text
User picks: [Dream logic] + [Short clip]
  → resolve scene: hero pool | random non-spoiler | Decode-weighted
  → trim: 6s default slice from scene default_tc
  → output_mode: animated (Grok short remix)
  → prompt: build_prompt(style_pack, card.fragment, user optional line)
  → POST /fan/jobs (same contract as Advanced)
```

No new xAI endpoints in Guided v1. **Presentation adapter** only.

### 6.5 Mobile UX

- 3-step wizard: **Pick style** → **Pick scope** → **Create** (optional one-line tweak)
- Skip trim UI in Guided v1 (server defaults); Phase A scrubber benefits Advanced first
- Complete → existing Result sheet (Download · Watch · Share)

### 6.6 Success metrics

| Metric | Target |
|--------|--------|
| Guided Create → share/download | ≥ Quick baseline within 30 days of ship |
| Guided → Advanced upgrade click | Track; expect minority |
| Time to first preview (Guided) | < 90s (same bar as Quick) |

### 6.7 PR sketch

`PR-guided-remix-presets` (data + API resolver) · `PR-guided-remix-ui` (tab + wizard + Decode CTA)

---

## 7. Phase B — Iteration foundation

**Goal:** Users improve remixes without restarting from scene zero.

| ID | Deliverable |
|----|-------------|
| B1 | **Remix history** — list prior `fan_job_id` + thumb + style label |
| B2 | **Extend this remix** — new job with `source_job_id` / derived S3 key as input |
| B3 | Progressive length unlock — e.g. extender add-seconds tiers gated by job count or Decoder |
| B4 | Stronger chain error recovery — resume poll from `grok_chain.last_request_id` (extend existing) |

**Related deferred item:** `pr-11-advanced-studio` (use-last-gen) merges into B2.

### PR sketch

`PR-studio-remix-history` · `PR-studio-extend-remix` · `PR-studio-progressive-length`

---

## 8. Phase D — Full-film remix

**Goal:** Whole-movie remix from high-level intent (north star).

| ID | Deliverable |
|----|-------------|
| D1 | **Full Film Remix** entry (Guided scope unlocked + Advanced spoiler tile) |
| D2 | Act/chapter-level weighting using ops `director_cuts` + hero scenes |
| D3 | Async pipeline: scene plan → parallel/sequential Grok chains → stitch/watermark |
| D4 | Style lock across segments (`grok_chain.style_token` or prompt prefix persistence) |
| D5 | Movie-scale history (extends B1) |
| D6 | Progressive unlock: short → multi-minute → feature (product gates, not calendar) |

**Incremental quality bar:** coherent **5–10 min** remix before marketing **95 min** capability.

Architecture anchors: `2026-06-14-fan-catalog-ingest-studio-workflows-design.md` § long remix / full film async; `2026-06-20-green-mezzanine-factory-design.md`.

### PR sketch

`PR-full-film-remix-plan` (design spike) · `PR-full-film-remix-mvp` · `PR-full-film-coherence-v2`

---

## 9. Decode → Studio funnel (cross-cutting)

| Today | Target |
|-------|--------|
| Unlock copy mentions Studio | Unlock modal: **“Pick a remix style”** → Guided |
| `studio.html?decoder=unlocked` | Land on **Guided** tab with MK-Ultra / spoiler-aware cards |
| Toast on first Studio visit | “Spoiler scenes unlocked — try Guided Remix” |

Small PR: `PR-decode-guided-funnel` (can ship with Phase C).

---

## 10. Ops / catalog dependencies

Guided scene resolution quality improves as Track 2 ships:

| Ops asset | Guided use |
|-----------|------------|
| Hero scenes (30–50) | Default short-clip picks |
| Act cuts (`director_cuts`) | Longer + whole-film weighting |
| Facet enrichment | “Mood-matched” random scene for style cards |
| Full 886 review UI | **Still deferred** — not required for Guided v1 |

---

## 11. Out of scope (this spec)

| Item | Track |
|------|-------|
| PR-11h v2 (Pika, FPS normalize) | Deferred |
| Sourceless Advanced toggle | `studio-advanced-sourceless` sub-PR |
| Blue stack teardown | HITL gate |
| Placement / swarm / HITL | Separate workstream (PR-1b-f done) |
| NLE export / master file download | IP policy unchanged |

---

## 12. PR plan DAG (fan track after hero curation)

| PR | Phase | Depends | Outcome |
|----|-------|---------|---------|
| *(current)* hero + facets + sitemap | Ops | — | Better scene truth for Guided |
| `PR-studio-trim-preview` | A | mezzanine active | **Done** — live trim scrubber (`d4d239f`) |
| `PR-studio-grok-stepper` | A | — | **Done** — stepper + pre-flight chip (`72e74a6`) |
| `PR-studio-rate-ux` | A | — | **Done** — remaining jobs meter (`7a32e4d`) |
| `PR-studio-prompt-visibility` | A | — | **Next** — prompt + length polish |
| `PR-guided-remix-presets` | C | — | `guided-remix-presets.json` + resolver |
| `PR-guided-remix-ui` | C | presets | Third tab + wizard |
| `PR-decode-guided-funnel` | C | guided UI | Decode → Guided CTA |
| `PR-studio-remix-history` | B | — | Job lineage list |
| `PR-studio-extend-remix` | B | history | Reuse prior output |
| `PR-full-film-remix-mvp` | D | guided + acts + hero | Async whole-film MVP |

**Parallel OK:** Phase A PRs ∥ `PR-guided-remix-presets` after hero scenes exist.

---

## 13. Approaches considered

| Option | Why not |
|--------|---------|
| Fold Guided into Quick only | Quick must stay &lt;90s / minimal; Guided needs style vocabulary |
| Fold Guided into Advanced only | Power UX remains; doesn’t serve mid persona |
| Skip Guided; jump to full-film | Full-film coherence hard; Guided trains intent vocabulary first |
| Grok 15/30/45/60s ladder | Misaligned with xAI edit (≤8.7s) + extend model |
| Re-roadmap Grok v1 from scratch | Duplicates shipped Advanced + mobile work |

---

## 14. References

- Grok Advanced v1: `docs/superpowers/specs/2026-06-20-studio-advanced-grok-v1-design.md`
- Mobile UX v1: `docs/superpowers/specs/2026-06-20-mobile-ux-v1-design.md`
- UX reevaluation: `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`
- Fan catalog / full film async: `docs/superpowers/specs/2026-06-14-fan-catalog-ingest-studio-workflows-design.md`
- Session pointer: `docs/sessions/LATEST-SESSION.json`

---

*Reply **approved** to lock persona + PR sequence, or list edits before `/execute-plan`.*