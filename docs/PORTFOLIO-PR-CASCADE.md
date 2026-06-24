# Portfolio PR Cascade — ENG ∥ OPS split

| Field | Value |
|-------|-------|
| **Updated** | 2026-06-24 |
| **Ranking** | **#1 Makato Operator** (~60% eng) · **Malibu + char refs** reduced (~40%) |
| **Excluded** | RINX (hard isolation) |
| **Doctrine** | ENG ships automation; OPS/HITL is Montgomery on catalog, approvals, and cut decisions |
| **Corporate sprint** | **Phase A** — finish Makato Operator (`markland-makato-harness/docs/superpowers/specs/2026-06-24-makato-product-first-customer-sequencing-design.md`). Malibu film OPS is **Phase C** |

---

## Dual-track doctrine

| Track | Owner | Examples |
|-------|-------|----------|
| **ENG** | Agent / CI / deploy scripts | Lambda, API routes, Terraform, mining scripts, Operator scaffold |
| **OPS** | Montgomery HITL | Hero review, act timecodes, anchor approve, SEO publish toggles, GSC |

**Rule:** Prefer **pairing** — when OPS works item *N*, ENG works item *N′* that does **not** block on OPS output. Only **hard gates** (below) stop ENG.

---

## Hard gates (ENG waits)

| Gate | OPS deliverable | Unblocks ENG |
|------|-----------------|--------------|
| **G-act** | 3 act end TCs in Ops film tab | PR-10a full-film spike, PR-10b–11 |
| **G-hero-3** | ≥3 heroes `needs_review: false` | PR-10a spike (quality test) |
| **G-hero-16** | ≥16 heroes reviewed + `seo_published` | PR-3 deploy gate meaningful; PR-4 live threshold |
| **G-cr-anchor** | Tier A anchors approved for prove cast (3–5 chars) | CR-2 synth batch HITL meaning |
| **G-op6** | Operator dogfood workflows verified (Montgomery spot-check) | PR-CR-2 scheduling priority |
| **G4** | Design-partner LOI or G3 complete | PR-OP9b prod billing flip only (OP9/OP10 code-complete) |

ENG **never** waits on: hero HITL for PR-0, PR-7, PR-8, PR-12, CR-2 script land, or Operator P0.

---

## Optimized parallel waves

### Wave 1 — Start now (zero OPS prereq)

| ENG (run now) | executor | OPS (you, parallel) |
|---------------|----------|---------------------|
| **PR-OP0** + **PR-OP13** (Operator scaffold + Markland billing exempt) | harness | — |
| **PR-OP1** (S3 machine-truth tools) | harness | — |
| **PR-M2op** (`/ops/operator/*` auth routes) | malibu | — |
| **PR-0** (director-cuts API/UI — *ready for your TCs*) | malibu | **OPS-0** Enter 3 act end timecodes when ready |
| **PR-7** (remix history UI — API shipped) | malibu | **OPS-1** Hero curation: review heroes 2–32 in Ops catalog |
| **PR-decode-guided-funnel** (Decode → Guided CTA) | malibu | **OPS-1** (same session: hero titles, blurbs, moods) |

### Wave 2 — After Wave 1 ENG merges (still parallel)

| ENG | executor | OPS |
|-----|----------|-----|
| **PR-OP2** (film_malibu adapter) | harness | Continue **OPS-1** hero reviews (target 16+ for SEO) |
| **PR-OP3** (chat + CF Access) | harness | **OPS-CR-1** Upload/assign Tier A anchors (manual; CR-0/1 live) |
| **PR-8** (extend remix) | malibu | **OPS-1** Mark heroes `seo_published` as ready |
| **PR-4** (enrichment threshold tests) | malibu | — |

### Wave 3 — OPS-soft gates

| ENG | executor | OPS |
|-----|----------|-----|
| **PR-OP4→OP6** (mission auth + dogfood E2E) | harness | Spot-check 3 Operator workflows |
| **PR-3** (SEO landers + sitemap) — *ships with stub heroes OK* | malibu | **OPS-2** GSC property verify when landers deploy |
| **PR-12** (swarm hero thumbs) | malibu | **OPS-1** More hero reviews improves thumb picks |
| **PR-CR-2** (mining scripts) — after **OP6** stable | malibu | **OPS-CR-2** Pick mining candidates → approve anchors |

### Wave 4 — Hard-gated

| ENG | executor | OPS |
|-----|----------|-----|
| **PR-10a** spike | malibu | Requires **G-act** + **G-hero-3** |
| **PR-10b→10c→11** full-film chain | malibu | **G-act**; more heroes help |
| **PR-CR-3** full cast synthetics | malibu | **OPS-CR** batch Tier B approve |
| **PR-OP7→8** corpus + KB | harness | Corpus ingest manifest approval |

### Wave 5 — Revenue / product

| ENG | executor | OPS |
|-----|----------|-----|
| **PR-OP9→10** Stripe (EBF) | harness | Pricing / design-partner LOI |
| **PR-OP11→12** x402 + premium TACTILE (AB) | harness | Delegate-token policy |
| **PR-13** GSC handoff docs | malibu | **OPS-2** Submit sitemap in Search Console |

---

## ENG queue (strict order within lane)

Priority **1** = Operator primary. **2** = Malibu reduced. **3** = after gates.

```
P1: PR-OP0 → PR-OP13 (merge with OP0)
P1: PR-OP1  ∥  PR-M2op
P1: PR-OP2 → PR-OP3 → PR-OP4 → PR-OP5 → PR-OP6

P2: PR-0  ∥  PR-7  ∥  PR-decode-guided-funnel   [Wave 1 parallel]
P2: PR-8  ∥  PR-4                                 [Wave 2]
P2: PR-3  ∥  PR-12                                [Wave 3]
P2: PR-6b (optional GSI)

P2: PR-CR-2 → PR-CR-3 ; PR-CR-4 after CR-1      [CR-2 after OP6]

P2: PR-10a → PR-10b → PR-10c → PR-11            [needs G-act]

P1: PR-OP7 → PR-OP8                               [P2 corpus]
P1: PR-OP11 → PR-OP12                             [P3b crypto]
P1: PR-OP8.5→OP10 ✓                               [code-complete]
P1: PR-OP9b prod flip                             [G4-external-billing gate]
P1: PR-H7op

P2: PR-13                                         [after PR-3 deploy]
```

---

## OPS queue (your lane)

| ID | Task | Target | Unblocks |
|----|------|--------|----------|
| **OPS-0** | Director act cuts — 3 act end TCs | `acts_mode: director_cuts` | G-act → full film |
| **OPS-1** | Hero curation — title, blurb, moods, decode, SEO slug | **24+/32** reviewed; **16+** `seo_published` | G-hero-16, SEO quality |
| **OPS-2** | GSC — verify property, submit sitemap | After PR-3 hub deploy | PR-13 complete |
| **OPS-CR-1** | Character refs — Tier A manual anchors (prove 3–5 cast) | 6 angles × principals | CR-2 synth HITL |
| **OPS-CR-2** | Mining picks — approve top-3 candidates per slot | After CR-2 scripts | Tier B live |
| **OPS-OP** | Operator dogfood — 3 workflows, 1 session/day | **1 intensive week** (5 consecutive days) | G3 customer-ready |

**OPS does not block:** Operator P0, PR-7/8, PR-12, PR-CR-2 script delivery.

---

## Roadmap 1 — Makato Operator (primary)

**Spec:** `docs/superpowers/specs/2026-06-21-makato-operator-product-vertical-design.md`

| PR | executor | Track | Paired OPS |
|----|----------|-------|------------|
| PR-OP0, OP13 | harness | ENG | — |
| PR-OP1 | harness | ENG | — |
| PR-M2op | malibu | ENG | — |
| PR-OP2–OP6 | harness | ENG | OPS-OP (spot-check) |
| PR-OP7–8 | harness | ENG | corpus ingest approve |
| PR-OP8.5→OP10 | harness | ENG | ✓ Code-complete (prod flags OFF) |
| PR-OP9b prod flip | harness | ENG | G4-external-billing |
| PR-H7op | harness | ENG | — |

---

## Roadmap 2 — Malibu conversion (reduced)

**Spec:** `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md`

| PR | executor | Track | Status | Paired OPS |
|----|----------|-------|--------|------------|
| PR-2, 5, 6a-prep, 6a, 9 | malibu | ENG | ✓ Shipped | — |
| PR-0 | malibu | ENG | Next | **OPS-0** |
| PR-1 fields | malibu | ENG | ✓ partial | **OPS-1** (bulk of work) |
| PR-3, 4 | malibu | ENG | Pending | OPS-1 (16+ heroes) |
| PR-7, 8 | malibu | ENG | Next | OPS-1 optional |
| PR-10a–11 | malibu | ENG | Gated | OPS-0, OPS-1 |
| PR-12, 13 | malibu | ENG | Pending | OPS-1, OPS-2 |

**Canonical chain:** PR-0 → PR-1∥PR-2✓ → PR-3∥PR-4 → hub deploy → PR-7→PR-8 → PR-10* → PR-12 → PR-13

---

## Roadmap 3 — Character reference factory (reduced)

**Plan:** `docs/superpowers/plans/2026-06-21-character-reference-factory-pr.md`

| PR | executor | Track | Status | Paired OPS |
|----|----------|-------|--------|------------|
| PR-CR-0, CR-1 | malibu | ENG | ✓ Shipped | **OPS-CR-1** now |
| PR-CR-2 | malibu | ENG | After OP6 | **OPS-CR-2** after scripts |
| PR-CR-3, CR-4 | malibu | ENG | Later | OPS-CR batch approve |

---

## Roadmap 4 — Guided Remix (fan)

**Spec:** `docs/superpowers/specs/2026-06-21-guided-remix-persona-roadmap-design.md`

| PR | executor | Track | Status |
|----|----------|-------|--------|
| Phase A (trim, stepper, rate, PR-5) | malibu | ENG | ✓ Done |
| Guided presets + UI | malibu | ENG | ✓ Live |
| PR-decode-guided-funnel | malibu | ENG | **Wave 1** |
| PR-7, PR-8 | malibu | ENG | **Wave 1–2** (conversion PRs) |
| Full film (PR-10/11) | malibu | ENG | Gated (OPS-0) |

---

## Roadmap 5 — Corporate / Harness (background)

**Spec:** `markland-makato-harness/docs/superpowers/specs/2026-06-19-mid-roadmap-reevaluation-2-platform-v1.md`

| Item | executor | Track | Status |
|------|----------|-------|--------|
| Malibu composite D | corporate | — | ✓ Done |
| Placement 1b smokes | malibu | ENG | ✓ Done |
| Swarm phase 1 smoke | malibu | ENG | ✓ Done |
| Org SCPs | corporate | ENG | ✓ Done |
| OP8.5→OP10 formation + Stripe | harness | ENG | ✓ Code-complete (2026-06-24) |
| PointerChanged → EPS | harness | ENG | ✓ Done |
| Blue teardown | corporate | OPS | Deferred HITL |

Operator **PR-OP5** adds `makato_operator` EPS node + spoke mirror.

---

## Shipped ✓ (do not re-run)

**Malibu:** PR-2, PR-5, PR-6a-prep, PR-6a, PR-9, PR-CR-0, PR-CR-1, conversion wave 1, guided remix live, phase A polish.

**Infra:** Green 2f, mezzanine parity, connectivity, dual SES, swarm phase 1 smoke.

**Retired:** Hermes corporate runtime → Makato Operator.

---

## Deferred (all roadmaps)

Blue teardown · PR-11h v2 · sourceless Advanced · casual Quick defaults · CI grok-live scheduled · PR-6b (optional) · RINX.

---

## Is this list optimized for ENG ∥ OPS?

**Yes, after this revision.** Improvements baked in:

1. **Wave 1** has five ENG streams with **no OPS prereqs** while you start hero curation and act cuts.
2. **PR-1 hero work** split: ENG shipped SEO *fields*; OPS-1 is the long pole (31 reviews) — not blocking ENG PR-7/8/12/Operator.
3. **PR-3** moved to Wave 3 — can ship landers with stub heroes; you improve SEO quality via OPS-1 in parallel.
4. **PR-CR-2** explicitly after **OP6**, not competing with Operator P0.
5. **Hard gates** isolated to full-film and revenue tiers only.
6. **PR-OP13** early so Markland never hits payment loop during build.

**Suggested weekly rhythm:**

| You (OPS) | ENG |
|-----------|-----|
| 2–4 hero reviews/session | Wave 1 PRs until OP6 |
| Tier A anchor uploads | M2op + OP2–OP4 |
| Act cuts when ready | PR-10 chain only after G-act |

---

## Pointers

| Doc | Path |
|-----|------|
| Session | `docs/sessions/LATEST-SESSION.json` |
| Makato Operator | `docs/superpowers/specs/2026-06-21-makato-operator-product-vertical-design.md` |
| Conversion | `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` |
| Char refs | `docs/superpowers/plans/2026-06-21-character-reference-factory-pr.md` |
| Guided Remix | `docs/superpowers/specs/2026-06-21-guided-remix-persona-roadmap-design.md` |
| Harness | `C:\dev\markland-makato-harness\docs\superpowers\specs\2026-06-19-mid-roadmap-reevaluation-2-platform-v1.md` |
| Corporate formation | `markland-makato-harness/docs/sessions/2026-06-24-op8.5-corporate-formation-handoff.md` |

---

*ENG kickoff command: `/execute-plan` on Wave 1 — PR-OP0, PR-OP1, PR-M2op, PR-0, PR-7, PR-decode-guided-funnel.*