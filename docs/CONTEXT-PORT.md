# Malibu Road — Context port for new sessions

**Updated:** 2026-06-21 (post wave-1)
**Repo:** `C:\dev\maliburoad`  
**GitHub:** `https://github.com/mlmarkland/maliburoad`  
**Branch:** `master` (`cceaa72`) · **PR #4:** `night/conversion-wave1` (`b6ff7a3`) — ready for review  
**Latest session:** `019ee773-3aba-77b3-a082-313797bd14d1` — see `docs/sessions/LATEST-SESSION.json`  
**Session summary:** `docs/sessions/2026-06-21-conversion-wave1-overnight.md`
**Conversion phase design:** `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` (rev 4)  
**Character reference factory:** `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md` · plan `docs/superpowers/plans/2026-06-21-character-reference-factory-pr.md`
**AWS inventory:** `infra/AWS-INVENTORY.json` · **Green truth:** `infra/green/LATEST-PHASE2.json`  
**Full throttle:** `.grok/skills/full-throttle/SKILL.md` · `/full-throttle`  
**EPS (corporate):** `markland-makato-harness` — Executive Proprioception feeds off `LATEST-SESSION.json` + green pointers  
**Connectivity:** `infra/connectivity/LATEST-CONNECTIVITY.json` · corporate mirror `s3://markland-corporate-ops-100002491542/ops/architecture/connectivity/`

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

Fan track + Guided Remix + Grok Advanced on master. Phase A polish live. Conversion wave 1 (PR-2, PR-6a-prep, PR-1, PR-5) deployed green from night/conversion-wave1; PR #4 ready for review (274 pytest).
Next: merge PR #4 → PR-0 director cuts → Montgomery hero curation → PR-3 SEO landers.

Say: "Continue Malibu Road — [task]"
```

---

## Short bootstrap (copy-paste)

```
/maliburoad-bootstrap
Branch: master (cceaa72) · PR #4 night/conversion-wave1 (b6ff7a3) ready for review
Read: LATEST-SESSION.json → 2026-06-21-conversion-wave1-overnight.md → conversion-phase-design rev 4
Fan track: DONE · Wave 1 deployed green (browse sort, hero SEO ops, prompt preview, dynamo scan prep)
CI: master 265 pytest · PR #4 274 pytest · hub-mobile 14 smoke + 21 deep · desktop deep 7
Next: merge PR #4 → PR-0 → hero curation → PR-3 → PR-CR-0 char refs · EPS feeds LATEST-SESSION + infra/green/LATEST-PHASE2.json
Studio: https://www.montgomerymarkland.com/studio.html
```

---

## What this project is

**Malibu Road Swarm Platform** converts trailer awareness into platform watches (Tubi/Amazon) and review advocacy via:

1. **Public hub** (`www.montgomerymarkland.com`) — watch router, SEO, decode ritual, fan studio
2. **Command center** (`ops.montgomerymarkland.com`) — scorecard, catalog, HITL
3. **AWS swarm plane** — Bedrock multi-agent + Step Functions (`maliburoad-*` only)

---

## Where we are (2026-06-21)

| Item | Status |
|------|--------|
| Hub + API + Ops | **Live** on green `371397508650` — DNS 2f complete |
| **master branch** | **Merged** — `pr-11-fan-catalog-design` fast-forward (~140 commits) |
| **GitHub Actions CI** | **Green** — `master` 265 pytest · **PR #4** 274 pytest · hub-mobile 14 smoke + 21 deep · desktop deep 7 |
| Mezzanine + 886 scenes | **Complete** (PR-11i) · v1-hls-standard parity encode active |
| Fan track (Track 1) | **Complete** — Download, Watch CTA, Quick simplify, PR-10d, mobile UX v1, X share embed |
| **Guided Remix** | **Live** — 3-step mobile wizard · presets API · Grok prompt engineer |
| **Grok Advanced v1** | **Live verified** — 26/26 checklist · 7 workflows · chain logging |
| **Grok unification** | **Live** — Guided + Advanced shared prompts; second extend hop trim fix |
| **Mobile studio** | **Operational** — action bar layering, gallery pick flow, deep test harness (21 checks) |
| **Trim preview** | **Live** — `GET /fan/assets/{id}/preview-clip` · fan-extract Lambda FFmpeg · Studio `#timeline-preview` |
| **Phase A polish** | **Complete** — trim preview ✓ · Grok stepper ✓ · rate meter ✓ · desktop deep ✓ · prompt visibility ✓ (PR-5, green) |
| **Conversion wave 1** | **Deployed green** — PR-2 browse sort · PR-1 hero SEO ops · PR-5 prompt preview · PR-6a-prep dynamo scan · [PR #4](https://github.com/mlmarkland/maliburoad/pull/4) ready for review |
| **Conversion phase design** | **Approved rev 4** — hero → SEO → history → full-film → scorecard → swarm |
| Ops thin (Track 2) | **Live** — hero **32** auto-stub (1 reviewed), SEO panel ready, facet stubs, enrichment tab |
| Phase 1b placement | **PlaceWorkflow live** — smoke X/SES/Telegram complete |
| Connectivity | **Live** — Spaceship SM, SES cross-account, EventBridge |
| Dual SES exit | **Complete** — Malibu HITL + Harness EPS weekly send |
| **Char ref factory** | **Planned** — Fan Studio Grok consistency; batch cast A→B→D; plan `2026-06-21-character-reference-factory-pr.md` |
| **Next** | Merge PR #4 → PR-0 director cuts → Montgomery hero curation → PR-3 SEO landers → PR-CR-0 |
| **Deferred** | PR-11h v2 Pika · sourceless toggle · casual Quick defaults · blue teardown (HITL) · CI grok-live scheduled |
| **EPS (corporate)** | Makato Harness ingests `LATEST-SESSION.json` + green pointers → weekly SEE/READ/TACTILE brief |

### Live URLs

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Fan Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| Ops catalog | https://ops.montgomerymarkland.com/catalog.html |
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
DONE (wave 1, green): PR-2 browse sort, PR-1 hero SEO ops, PR-5 prompt visibility, PR-6a-prep dynamo scan — PR #4 open
DESIGN: 2026-06-21-malibu-road-conversion-phase-design.md (rev 4) + code review
NEXT: merge PR #4 → PR-0 → Montgomery hero curation → PR-3 → PR-CR-0..4 → PR-6a + PR-9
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

## EPS cross-ref (corporate — read-only from this repo)

Malibu vertical feeds Makato Harness Executive Proprioception (Phase 1 weekly brief):

| Malibu artifact | EPS use |
|-----------------|---------|
| `docs/sessions/LATEST-SESSION.json` | READ narrative — moved/stalled/next |
| `infra/green/LATEST-PHASE2.json` | SEE topology — green prod, 2f DNS, HITL gates |
| `infra/green/LATEST-STATUS.json` | MOMENTUM — roadmap.completed / next |
| Conversion scorecard | Outcome weights — 60% Tubi / 40% Amazon |

Canonical EPS spec: `C:\dev\markland-makato-harness\docs\superpowers\specs\2026-06-18-executive-proprioception-agentic-engineering-design.md`  
Live snapshot: `C:\dev\markland-makato-harness\infra\LATEST-EPS.json` (Malibu node may lag until next EPS refresh)

**RINX** (`C:\dev\rinx`) is a separate vertical — never modified from Malibu sessions.

---

## Do not commit

- `services/lambda/mezzanine_*/boto3*` (pip debris)
- `tmp-*`, `agent-tools/`, root stray `app/`/`data/`