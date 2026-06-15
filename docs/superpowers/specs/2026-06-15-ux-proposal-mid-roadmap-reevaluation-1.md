# UX Proposal — Mid-Roadmap Reevaluation 1

| Field | Value |
|-------|-------|
| **Date** | 2026-06-15 |
| **Status** | Approved for sequencing — principal review pending persona tiebreaker (default: D) |
| **Owner** | Montgomery Markland |
| **Supersedes** | Partial reorder of PR-11f → PR-11e-browse-c priority in plan DAG only |
| **Plan** | `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md` |
| **Session** | `docs/sessions/2026-06-15-studio-stability-pr11h-ux-reevaluation.md` |

---

## 1. Executive summary

PR-11 shipped **depth** (886 scenes, 3×3 browse, five gen adapters, timeline trim) faster than **fan completion** (Quick win → share/download → watch). This proposal rebalances the mid-roadmap toward **conversion-first UX** while keeping a **thin catalog-truth track** for Montgomery.

**Default tiebreaker (until principal picks A/B/C):** **D — balanced, fan completion wins ties.**

---

## 2. North star alignment check

| Platform job | Intended UX | Current Studio bias |
|--------------|-------------|---------------------|
| **WATCH** (60% Tubi / 40% Amazon) | Every fan touchpoint routes to watch | Weak post-create loop; no prominent Watch CTA after generation |
| **SHARE** | User posts from own accounts | Share sheet exists; **Download** missing; gen complexity dominates |
| **SCORE** | Measure conversion + HITL | Ops catalog optimizes curation, not funnel events |

**Insight:** The technical roadmap (PR-11f full ops → facets → PR-10d → gen v2) optimizes **catalog completeness** and **director control**. Casual fans need **<90s first preview** on Quick Create, not act-cut editors.

---

## 3. What shipped this session (baseline for reevaluation)

| Area | Commit / state | Fan UX impact |
|------|----------------|---------------|
| Studio stability | `8e1e9c1` | Gallery init crash fixed; browse races; model dropdown; mobile touch |
| PR-11h v1 | `8101fea` | Grok/Kling webhooks; lite catalog; batch thumbs; deferred scene load |
| Scene browse | `b002a80` + hardening | 3×3 matrix + mobile nav live |
| Share links | `7852cd0` | `/s/{id}` on hub domain |

**Remaining fan-visible gaps:** no Download button, no Watch-after-create, Quick inherits full model/output complexity, 886 scenes lack human titles at scale, placeholder act thirds may mis-place vibe.

---

## 4. Design decisions to challenge

### 4.1 Quick vs Custom split

- **Quick** = preset lanes + style pack (correct for casual fans).
- **Custom** = tabs + browse + timeline + gen controls (correct for superfans).

**Problem:** Model bar and output modes sit **above both tabs**, so Quick feels like a power-user studio.

**Proposal (PR-11j-quick-simplify):**

- Quick: hide model picker; platform picks adapter from fallback chain.
- Custom: full model/output/timeline controls.
- Optional: rename Custom tab to **Advanced** in UI copy.

### 4.2 Scene browse — structure without soul

~66% of users browse for **vibe**; ~33% search for a **remembered moment** (scene browse design research).

The 9-cell matrix gives **narrative structure** (era × Prelude/Noir/Climax) but not **evocative browse** until:

- Director act cuts replace `placeholder_thirds`
- **Hero scenes** (30–50) have human titles + decode blurbs + mood/location tags

**Proposal:** Do **not** block fan UX on full 886-scene ops review UI. Ship **hero catalog** first.

### 4.3 Decoder ritual vs funnel

Decoder (60s dwell + checklist) is strong brand UX for superfans; it gates spoiler depth appropriately.

**Proposal:** Keep ritual; ensure **Quick** and shallow **Custom Still/One-sheet** never require Decoder. Custom Movie browse stays spoiler-filtered by default.

### 4.4 Gen adapters — product vs demo

Five models × four output modes is engineering-rich; most fans need:

1. One reliable **static/meme** path (platform render)
2. One **short clip** path (mezzanine FFmpeg — PR-10d)
3. One optional **animated** path (single live adapter — Grok)

**Proposal:** Deprioritize PR-11h v2 (Pika client, FPS normalize) until fan completion loop metrics exist.

### 4.5 Missing completion loop

| Item | Fan impact | Old priority | **New priority** |
|------|------------|--------------|------------------|
| Native Download | High | Backlog | **PR-11d2** — next fan slice |
| Watch CTA after create | High | Not listed | **PR-11j-watch-cta** — next fan slice |
| Hero scene titles (30–50) | High | Buried in PR-11f | **PR-11f-hero** — thin ops |
| Act cuts (3 TCs) | Medium | PR-11f full | **PR-11f-acts** — thin ops |
| Facet chips | Medium | After full PR-11f | After `enrichment_pass >= 1` |
| Full 886 review UI | Low for fans | PR-11f | **Defer** |

---

## 5. Three roadmap philosophies

| Approach | Sequencing | Pros | Cons |
|----------|------------|------|------|
| **A — Fan completion first** | Download → Watch CTA → Quick simplify → hero scenes | Fast path to shares + watches | Catalog stays draft longer |
| **B — Catalog truth first** (pre-reevaluation) | Full PR-11f → facets → PR-10d | Long-term browse accuracy | Months before casual browse feels good |
| **C — Parallel thin slices** (recommended) | Track 1 fan loop + Track 2 ops minimum | Balanced; shippable every 2 weeks | Requires explicit “good enough” bars |

**Recommendation: C** with fan-weighted tiebreaker.

---

## 6. Revised mid-roadmap (dual track)

### Track 1 — Fan completion (primary)

| PR | Scope | UX outcome |
|----|-------|------------|
| **PR-11d2** | Download button in share sheet | Familiar save dialog; correct `.mp4`/`.png` filename |
| **PR-11j-watch-cta** | Post-create “Watch on Tubi” / Amazon router | Ties Studio to scorecard |
| **PR-11j-quick-simplify** | Quick hides model bar; platform default adapter | <90s cold first preview |
| **PR-10d** | FFmpeg extract worker | Reliable mezzanine clips (short_video) |

### Track 2 — Catalog truth (thin ops)

| PR | Scope | UX outcome |
|----|-------|------------|
| **PR-11f-acts** | Film structure tab: 3 act end TCs → `director_cuts` | Matrix cells match film structure |
| **PR-11f-hero** | Title + decode blurb + mood/location for 30–50 pinned scenes | Browse/search feel human |
| **PR-11e-browse-c** | Facet chips when `enrichment_pass >= 1` | Vibe filters in Studio |
| **PR-11f-full** | Bulk review, split/merge, LLM enrichment | Deferred |

### Deprioritized / v2

- PR-11h v2: Pika live, Midjourney video, FPS normalize
- PR-11-advanced-studio: upload reference, use-last-gen (after download)
- Full 886-scene ops editor before hero set is curated

---

## 7. UX success metrics (lock sequencing)

| Metric | Target | Instrumentation |
|--------|--------|-----------------|
| Time to first preview (Quick, cold) | < 90s | `fan_studio_visit` → first preview event delta |
| Create → share or download | > 40% of completes | `fan_share_click`, `fan_download_click` (new) |
| Studio → Watch click | Track baseline | `fan_studio_watch_click` (new) |
| Custom Movie depth | Secondary | matrix cell → scene select |

---

## 8. Ops UI scope (from reevaluation — not full PR-11f)

See elaboration in session notes. Minimum viable ops surfaces:

1. **Film structure** — 3 act end timecodes + live cell count preview
2. **Hero scene editor** — tag chips, title, decode blurb, “mark reviewed & next”
3. **Integrations** — existing BYOK tab + test-connection (polish)

**Defer:** bulk actions on 886, split/merge, fallback chain drag-reorder, full enrichment dashboard.

---

## 9. Studio UI scope (fan track)

1. Share sheet: **Download** primary action
2. Post-create card: **Watch Malibu Road** (Tubi-weighted router)
3. Quick panel: no model dropdown; status line shows platform-chosen adapter when relevant
4. Custom panel: unchanged power features
5. Browse: facet chip row hidden until API reports `enrichment_pass >= 1`

---

## 10. Persona tiebreaker (principal decision)

| Choice | Optimizes | Roadmap weight |
|--------|-----------|----------------|
| **A** Casual fan | Track 1 only for 6 weeks | Aggressive |
| **B** Superfan | Custom browse + gen | Track 2 + PR-11h v2 |
| **C** Montgomery | Full ops catalog | Track 2 heavy |
| **D** Balanced (default) | Track 1 first; thin Track 2 in parallel | **Recommended** |

---

## 11. References

- Scene browse design: `docs/superpowers/specs/2026-06-15-studio-scene-browse-design.md`
- Fan catalog design: `docs/superpowers/specs/2026-06-14-fan-catalog-ingest-studio-workflows-design.md`
- Implementation plan: `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md`
- Session bootstrap: `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`