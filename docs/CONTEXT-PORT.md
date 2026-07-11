# Malibu Road — Context port for new sessions

**Updated:** 2026-07-11 (Makato AVN Perception plane approved · P0–P2 live · P3 next)  
**Repo:** `C:\dev\maliburoad`  
**GitHub:** `https://github.com/mlmarkland/maliburoad`  
**Branch:** `master` · **Merged:** wave 1–5 · CR-2 · identity Pipeline E · hub deploy · face-voice · AVN plane  
**Product:** **Makato** — Malibu is **tenant dogfood**, not the product  
**AVN Perception plane (2026-07-11):** design `docs/superpowers/specs/2026-07-11-makato-agentic-perception-plane-design.md` — Audio·Visual·Narrative; suite links to **Knowledge Galaxy + EPS + Operator**; enterprise verticals (film, construction, retail, LE/military); H1 batch → H3 live later; Grok preferred for crown-jewel design  
**Identity face-voice (channel under AVN):** `docs/superpowers/specs/2026-07-11-identity-face-voice-plane-design.md` · plan `docs/superpowers/plans/2026-07-11-identity-face-voice-plane-plan.md`  
**Character identity perception frame (Pipeline E):** `docs/superpowers/specs/2026-07-11-character-identity-perception-frame.md` · face ID `docs/superpowers/specs/2026-07-11-face-id-tooling-rekognition-design.md` · assets `infra/green/char-ref-preview/`  
**Latest session:** see `docs/sessions/LATEST-SESSION.json`  
**Session summary:** `docs/sessions/2026-06-24-op8.5-corporate-formation-handoff.md`
**Conversion phase design:** `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` (rev 4)  
**Phase C conversion hygiene (2026-07-11):** design `docs/superpowers/specs/2026-07-11-malibu-phase-c-conversion-hygiene-design.md` · plan `docs/superpowers/plans/2026-07-11-malibu-phase-c-conversion-hygiene-plan.md`  
**Character reference factory:** `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md` · plan `docs/superpowers/plans/2026-06-21-character-reference-factory-pr.md`  
**Green:** API + ops + hub (`371397508650`); continuity v6 scene-054 Dorothy+Raymond; Transcribe P2 complete (`LATEST-TRANSCRIPT.json`)  
**Next:** P3 IdentityLinker live (bindings + voice_by_scene) → P4 voice_match → harness Galaxy/EPS cross-link  
**AWS inventory:** `infra/AWS-INVENTORY.json` · **Green truth:** `infra/green/LATEST-PHASE2.json`  
**Full throttle:** `.grok/skills/full-throttle/SKILL.md` · `/full-throttle`  
**EPS (corporate):** `markland-makato-harness` — Executive Proprioception feeds off `LATEST-SESSION.json` + green pointers  
**Connectivity:** read-only mirror — canonical `markland-makato-harness/infra/connectivity/LATEST-CONNECTIVITY.json`  
**SES production:** God account `100002491542` — **50k/day**, **14/s** (exited sandbox 2026-06-24) · `markland-makato-harness/docs/handoff/SES-PRODUCTION-STATUS.json`  
**Corporate governance:** `markland-makato-harness/docs/superpowers/specs/2026-06-23-markland-corporate-verticals-governance-design.md`

## Makato customer sequencing (2026-06-24)

Malibu is the **first Makato Operator customer** (`film_malibu` adapter), not the corporate sprint driver.

| Phase | Malibu role |
|-------|-------------|
| **A** (corporate now) | Adapter contract only — `/ops/operator/*`, token, no EventBridge publish |
| **B** (after product customer-ready) | Adopt Operator READ + corpus manifest |
| **C** (deferred primary) | Film conversion — OPS-1 heroes, hub SEO, GSC, PR-10 |

**Authority:** `markland-makato-harness/docs/superpowers/specs/2026-06-24-makato-product-first-customer-sequencing-design.md`

**Harness status (2026-06-24):** OP8.5→OP10 code-complete. **Corporate Sandbox** program active — bootstrap in harness workspace: `/makato-harness-bootstrap`. Malibu sessions are Phase C film only. See `markland-makato-harness/docs/superpowers/specs/2026-06-24-makato-corporate-sandbox-design.md`.

**Bootstrap command:** `/maliburoad-bootstrap`
**Bootstrap file:** `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`

---

## Bootstrap prompt for new session

```
You are working on the Malibu Road Swarm Platform — agentic marketing for the
independent film Malibu Road (director: Montgomery Markland). This is NOT RINX.

Read these first (in order):
1. C:\dev\maliburoad\AGENTS.md
2. C:\dev\maliburoad\docs\CONTEXT-PORT.md
3. C:\dev\maliburoad\docs\sessions\LATEST-SESSION.json
4. C:\dev\maliburoad\docs\superpowers\specs\2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md
5. C:\dev\maliburoad\docs\superpowers\specs\2026-06-21-malibu-road-conversion-phase-design.md
6. C:\dev\maliburoad\docs\sessions\BOOTSTRAP-2026-06-15-ux-reevaluation-1.md

Hard rules:
- Repo root: C:\dev\maliburoad ONLY. Never edit C:\dev\rinx or deploy to rinx.win.
- Production green account 371397508650; blue legacy 100002491542. us-east-1. Prefix maliburoad-*.
- Deploy green: `pwsh scripts/deploy-aws-green.ps1`. Full throttle on reversible work; HITL on blue teardown.
- Canonical: montgomerymarkland.com · API: api.montgomerymarkland.com
- Conversion scorecard: 60% Tubi / 40% Amazon.
- HITL before public outreach. Run commands yourself. Full-bundle deploy only.

Fan track + Guided Remix + Grok Advanced on master. Wave 1–5 + CR-2 deployed green; identity Pipeline E live (film-unknown CLI-only). Makato Operator live at operator.marklandmakato.one. Phase C hygiene cycle approved 2026-07-11 (A+D+E).
Next Malibu ENG: Track E scene_tag_enrich → Phase C heroes → seo_published → hub landers → GSC. Design: 2026-07-11-malibu-phase-c-conversion-hygiene-design.md · plan: 2026-07-11-malibu-phase-c-conversion-hygiene-plan.md.

Say: "Continue Malibu Road — [task]"
```

---

## Short bootstrap (copy-paste)

```
/maliburoad-bootstrap
Branch: master (87c6f8c) · waves 1–5 + CR-2 · identity Pipeline E live green
Read: LATEST-SESSION.json → Phase C hygiene design/plan → conversion phase design
Green: API + ops deployed · film-unknown CLI-only · Fan track DONE
CI: master ~342 pytest · hub-mobile 14 smoke + 21 deep · desktop deep 7
Next: Track E scene_tag_enrich → Phase C heroes/GSC
Studio: https://www.montgomerymarkland.com/studio.html
```

---

## What this project is

**Malibu Road Swarm Platform** converts trailer awareness into platform watches (Tubi/Amazon) and review advocacy via:

1. **Public hub** (`www.montgomerymarkland.com`) — watch router, SEO, decode ritual, fan studio
2. **Command center** (`ops.montgomerymarkland.com`) — scorecard, catalog, HITL
3. **AWS swarm plane** — Bedrock multi-agent + Step Functions (`maliburoad-*` only)

---

## Corporate sandbox (harness canonical — read-only)

Corporate/harness/operator work **must** session in `C:\dev\markland-makato-harness` with `/makato-harness-bootstrap`. This maliburoad workspace is **not** the corporate actor home.

| Topic | Harness path |
|-------|--------------|
| Sandbox spec | `docs/superpowers/specs/2026-06-24-makato-corporate-sandbox-design.md` |
| Bootstrap | `docs/sessions/BOOTSTRAP-2026-06-24-corporate-sandbox.md` |
| Harness session | `docs/sessions/LATEST-SESSION.json` |

---

## Commercial entity (harness canonical — read-only)

Makato Operator dual-rail billing requires a legal entity + payment processor KYB. Engineering lane **OP8.5→OP10** is **code-complete** in harness; commercial launch blocked on Principal OPS gates.

| Topic | Harness path |
|-------|--------------|
| Formation + payments spec | `docs/superpowers/specs/2026-06-24-corporate-formation-payments-agent-design.md` |
| Implementation plan | `docs/superpowers/plans/2026-06-24-corporate-formation-payments-agent.md` |
| Session handoff | `docs/sessions/2026-06-24-op8.5-corporate-formation-handoff.md` |
| Phase A checklist | `infra/governance/PHASE-A-CHECKLIST.json` |
| Stripe launch runbook | `docs/runbooks/stripe-billing-launch.md` |

**Recommended stack:** Stripe Atlas + Stripe Billing v1. **HITL classes:** `principal_legal`, `principal_kyc` only.

**Malibu:** `tenant_markland_billing_exempt=true` until Phase B external billing adoption.

---

## Where we are (2026-06-24)

| Item | Status |
|------|--------|
| Hub + API + Ops | **Live** on green `371397508650` — DNS 2f complete |
| **Makato Operator** | **Live** — `operator.marklandmakato.one`; harness `b7d0c0c` OP0–OP13 + OP8.5→OP10 (prod flags OFF) |
| **master branch** | **Merged** — PR #4 wave-1 · PR #5 eng wave-2 · PR #6 PR-8 + PR-M2op |
| **GitHub Actions CI** | **Green** — `master` ~319 pytest · hub-mobile 14 smoke + 21 deep · desktop deep 7 |
| Mezzanine + 886 scenes | **Complete** (PR-11i) · v1-hls-standard parity encode active |
| Fan track (Track 1) | **Complete** — Download, Watch CTA, Quick simplify, PR-10d, mobile UX v1, X share embed |
| **Guided Remix** | **Live** — 3-step mobile wizard · presets API · Grok prompt engineer |
| **Grok Advanced v1** | **Live verified** — 26/26 checklist · 7 workflows · chain logging |
| **Grok unification** | **Live** — Guided + Advanced shared prompts; second extend hop trim fix |
| **Mobile studio** | **Operational** — action bar layering, gallery pick flow, deep test harness (21 checks) |
| **Trim preview** | **Live** — `GET /fan/assets/{id}/preview-clip` · fan-extract Lambda FFmpeg · Studio `#timeline-preview` |
| **Phase A polish** | **Complete** — trim preview ✓ · Grok stepper ✓ · rate meter ✓ · desktop deep ✓ · prompt visibility ✓ (PR-5, green) |
| **Conversion wave 1** | **Merged** — [PR #4](https://github.com/mlmarkland/maliburoad/pull/4) PR-2/1/5/6a-prep deployed green |
| **Eng wave 2** | **Merged** — [PR #5](https://github.com/mlmarkland/maliburoad/pull/5) CR-0/1, PR-6a/9, PR-7, decode funnel · [PR #6](https://github.com/mlmarkland/maliburoad/pull/6) PR-8 + PR-M2op |
| **Conversion phase design** | **Approved rev 4** — hero → SEO → history → full-film → scorecard → swarm |
| Ops thin (Track 2) | **Live** — hero **32** auto-stub (1 reviewed), SEO panel ready; **OPS-1** hero curation in progress |
| Phase 1b placement | **PlaceWorkflow live** — smoke X/SES/Telegram complete |
| Connectivity | **Live** — Spaceship SM, SES cross-account, EventBridge |
| Dual SES exit | **Complete** — Malibu HITL + Harness EPS weekly send |
| **Char ref factory** | **CR-0/1 live** — schema + plan attach; next CR-2 after OP6 dogfood gate |
| **Next Malibu ENG** | Track E `scene_tag_enrich` → Phase C heroes → `seo_published` → GSC (`docs/gsc-handoff.md`) |
| **Next harness** | G3 dogfood (Principal) · G4 → OP9b prod flip · Principal Atlas/KYB |
| **Deferred** | PR-11h v2 Pika · sourceless toggle · casual Quick defaults · blue teardown (HITL) · CI grok-live scheduled |
| **EPS (corporate)** | `eps-20260622` — 5-node portfolio incl. `makato_operator`; S3 `ops/architecture/eps/` + `operator/` |

### Live URLs

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Fan Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| Ops catalog | https://ops.montgomerymarkland.com/catalog.html |
| Makato Operator | https://operator.marklandmakato.one/ |
| CI | https://github.com/mlmarkland/maliburoad/actions |

---

## PR-11 roadmap (post UX Reevaluation 1)

**UX authority:** `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`  
**Plan DAG:** `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md`

```
DONE: PR-11a–d, PR-11e browse, PR-11g decoder, PR-11h v1, PR-11i mezzanine, studio stability
DONE (fan): PR-11d2 Download, PR-11j Watch CTA, Quick simplify, PR-10d FFmpeg, mobile UX v1, X share embed
DONE (guided): Guided Remix presets API + 3-tab Studio UI + mobile wizard
DONE (grok): Advanced v1 live (26/26), unification spec, chain logging, second extend trim
DONE (ops thin): PR-11f-acts, PR-11f-hero (40 auto), PR-11e-browse-c facets, PR-11f-full enrichment tab
DONE (placement): Phase 1b smoke + PR-1b-f PlaceWorkflow SFN live
DONE (eng): master merge, GitHub Actions CI (api + hub-mobile)
DONE (phase A): PR-studio-trim-preview (a/b/c), PR-studio-grok-stepper, PR-studio-rate-ux, desktop deep QA (994ba8c)
DONE (wave 1): PR-2, PR-1, PR-5, PR-6a-prep — PR #4 merged
DONE (wave 2): PR-CR-0/1, PR-6a, PR-9, PR-7, decode funnel — PR #5 merged; PR-8, PR-M2op — PR #6 merged
DONE (operator): harness PR-OP0–OP5 — custom domain, browser UI, EPS makato_operator node
DESIGN: 2026-06-21-malibu-road-conversion-phase-design.md (rev 4) + code review
NEXT Malibu: PR-0 ∥ PR-3 (OPS hero curation) → PR-CR-2 after OP6 · PR-12 swarm thumbs
NEXT harness: PR-OP6 dogfood E2E → PR-OP7 corpus
DEFER: PR-11h v2, sourceless toggle, casual Quick defaults, blue stack teardown (HITL)
```

### Fan output policy (locked 2026-06-16)

Fan-derived outputs are **content artifacts**, not billboards. **No burn-in branding** on any output (mezzanine clips, gen video, static renders). User-authored text on meme/quote templates is content overlay, not marketing.

Conversion lives in the **share sheet** (Watch on Tubi/Amazon), short links, and the authoritative full feature — not defacing pixels. Outputs must stay clean for re-ingest into Studio and recursive generative chains.

---

## Key commands

```powershell
cd C:\dev\maliburoad
git checkout master
npm run test:studio-mobile
npm run test:studio-mobile-deep
npm run test:api
node scripts/test-grok-live-checklist.mjs
node scripts/test-studio-deep.mjs
npm run build:hub
pwsh scripts/deploy-hub-green.ps1
pwsh scripts/deploy-aws-green.ps1
gh run list --limit 3
```

---

## Recover a crashed session

1. `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`
2. `docs/sessions/LATEST-SESSION.json`
3. Session summary: `docs/sessions/2026-06-21-conversion-wave1-overnight.md`
4. Grok transcript (local): `docs/sessions/LATEST-SESSION.json` → `grokTranscript`

## Corporate governance (canonical spec — read-only from this repo)

**Ownership & drift remediation:** `C:\dev\markland-makato-harness\docs\superpowers\specs\2026-06-23-markland-corporate-verticals-governance-design.md`  
Malibu agents: use `executor: malibu` on PRs; do not deploy harness/terraform from this repo. **PD-1:** B→A (2026-06-23) — God interim; R3 → dedicated corporate account on exit trigger.

---

## EPS cross-ref (corporate — read-only from this repo)

Malibu vertical feeds Makato Harness Executive Proprioception (Phase 1 weekly brief):

| Malibu artifact | EPS use |
|-----------------|---------|
| `docs/sessions/LATEST-SESSION.json` | READ narrative — moved/stalled/next |
| `infra/green/LATEST-PHASE2.json` | SEE topology — green prod, 2f DNS, HITL gates |
| `infra/green/LATEST-STATUS.json` | MOMENTUM — roadmap.completed / next |
| Conversion scorecard | Outcome weights — 60% Tubi / 40% Amazon |

Canonical EPS spec: `C:\dev\markland-makato-harness\docs\superpowers\specs\2026-06-18-executive-proprioception-agentic-engineering-design.md`  
Live snapshot: `C:\dev\markland-makato-harness\infra\LATEST-EPS.json` (`brief_id=eps-20260622`, 5 portfolio nodes incl. `makato_operator`) · S3 mirror `ops/architecture/eps/LATEST-EPS.json`

**RINX** (`C:\dev\rinx`) is a separate vertical — never modified from Malibu sessions.

---

## Do not commit

- `services/lambda/mezzanine_*/boto3*` (pip debris)
- `tmp-*`, `agent-tools/`, root stray `app/`/`data/`