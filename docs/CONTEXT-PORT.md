# Malibu Road — Context port for new sessions

**Updated:** 2026-06-20
**Repo:** `C:\dev\maliburoad`  
**GitHub:** `https://github.com/mlmarkland/maliburoad`  
**Branch:** `pr-11-fan-catalog-design`  
**Latest session:** `019edabd-379b-7301-ace4-4945178060f4` — see `docs/sessions/LATEST-SESSION.json`  
**Session summary:** `docs/sessions/2026-06-18-hero-facets-ops-thin.md`  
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
5. C:\dev\maliburoad\docs\sessions\BOOTSTRAP-2026-06-15-ux-reevaluation-1.md

Hard rules:
- Repo root: C:\dev\maliburoad ONLY. Never edit C:\dev\rinx or deploy to rinx.win.
- Production green account 371397508650; blue legacy 100002491542. us-east-1. Prefix maliburoad-*.
- Deploy green: `pwsh scripts/deploy-aws-green.ps1`. Full throttle on reversible work; HITL on blue teardown.
- Canonical: montgomerymarkland.com · API: api.montgomerymarkland.com
- Conversion scorecard: 60% Tubi / 40% Amazon.
- HITL before public outreach. Run commands yourself. Full-bundle deploy only.

Fan track complete. Ops thin live: PR-11f-acts, PR-11f-hero (40 auto), PR-11e-browse-c facets, PR-11f-full enrichment tab.
Phase 2f DNS on green. Dual SES exit complete. Next: Phase 1b X/Telegram placement live.

Say: "Continue Malibu Road — [task]"
```

---

## Short bootstrap (copy-paste)

```
/maliburoad-bootstrap
Branch: pr-11-fan-catalog-design
Read: LATEST-SESSION.json → 2026-06-18-hero-facets-ops-thin.md → UX spec 2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md
Fan track: DONE · Ops thin: hero 40 auto, facet stubs, enrichment tab — green 371397508650 live
Next: Phase 1b placement live (X/SES/Telegram) · EPS feeds LATEST-SESSION + infra/green/LATEST-PHASE2.json
Reevaluation 2 (platform v1): markland-makato-harness/docs/superpowers/specs/2026-06-19-mid-roadmap-reevaluation-2-platform-v1.md — conversion deferred until portfolio gate.
Studio: https://www.montgomerymarkland.com/studio.html
```

---

## What this project is

**Malibu Road Swarm Platform** converts trailer awareness into platform watches (Tubi/Amazon) and review advocacy via:

1. **Public hub** (`www.montgomerymarkland.com`) — watch router, SEO, decode ritual, fan studio
2. **Command center** (`ops.montgomerymarkland.com`) — scorecard, catalog, HITL
3. **AWS swarm plane** — Bedrock multi-agent + Step Functions (`maliburoad-*` only)

---

## Where we are (2026-06-20)

| Item | Status |
|------|--------|
| Hub + API + Ops | **Live** on green `371397508650` — DNS 2f complete |
| Mezzanine + 886 scenes | **Complete** (PR-11i) · v1-hls-standard parity encode active |
| Fan track (Track 1) | **Complete** — Download, Watch CTA, Quick simplify, PR-10d, mobile UX v1, X share embed |
| Grok Advanced v1 | **Live verified** — 26/26 checklist (`npm run test:grok-live`) · 7 workflows enqueue on prod |
| Ops thin (Track 2) | **Live** — PR-11f-acts, hero 40 auto, facet stubs, enrichment tab |
| Phase 2 parallel stack | **2f_complete** — `infra/green/LATEST-PHASE2.json` |
| Phase 1b placement | **Smoke complete** — `ses:sent:*`, `x:posted:*`, `telegram:sent:*` · **Next:** PR-1b-f PlaceWorkflow |
| Connectivity | **Live** — Spaceship SM, SES cross-account, EventBridge |
| Dual SES exit | **Complete** — Malibu HITL + Harness EPS weekly send |
| **Next** | PR-1b-f PlaceWorkflow → hero curation → GSC sitemap |
| **Deferred** | PR-11h v2 Pika · sourceless toggle · casual Quick defaults · blue teardown (HITL) |
| **EPS (corporate)** | Makato Harness ingests `LATEST-SESSION.json` + green pointers → weekly SEE/READ/TACTILE brief |

### Live URLs

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Fan Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| Ops catalog | https://ops.montgomerymarkland.com/catalog.html |

---

## PR-11 roadmap (post UX Reevaluation 1)

**UX authority:** `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`  
**Plan DAG:** `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md`

```
DONE: PR-11a–d, PR-11e browse, PR-11g decoder, PR-11h v1, PR-11i mezzanine, studio stability
DONE (fan): PR-11d2 Download, PR-11j Watch CTA, Quick simplify, PR-10d FFmpeg, mobile UX v1, X share embed
DONE (ops thin): PR-11f-acts, PR-11f-hero (40 auto), PR-11e-browse-c facets, PR-11f-full enrichment tab
DONE (placement smoke): Phase 1b X/SES/Telegram HITL test sends
DONE: Grok Advanced v1 live checklist (26/26)
NEXT: PR-1b-f PlaceWorkflow → hero curation → GSC sitemap
DEFER: PR-11h v2, sourceless toggle, casual Quick defaults, blue stack teardown (HITL)
```

### Fan output policy (locked 2026-06-16)

Fan-derived outputs are **content artifacts**, not billboards. **No burn-in branding** on any output (mezzanine clips, gen video, static renders). User-authored text on meme/quote templates is content overlay, not marketing.

Conversion lives in the **share sheet** (Watch on Tubi/Amazon), short links, and the authoritative full feature — not defacing pixels. Outputs must stay clean for re-ingest into Studio and recursive generative chains.

---

## Key commands

```powershell
cd C:\dev\maliburoad
git checkout pr-11-fan-catalog-design
node scripts/test-studio-thumb-race.mjs
node scripts/test-studio-thumbs.mjs
node scripts/test-studio-deep.mjs
node scripts/test-studio-browse.mjs
npm run build:hub
pwsh scripts/deploy-aws.ps1
cd services/api && python -m pytest tests/test_fan.py tests/test_gen_live.py -q
```

---

## Recover a crashed session

1. `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`
2. `docs/sessions/LATEST-SESSION.json`
3. Session summary: `docs/sessions/2026-06-18-hero-facets-ops-thin.md`
4. Grok transcript (local): `C:\Users\19727\.grok\sessions\C%3A%5Cdev%5Cmaliburoad\019edabd-379b-7301-ace4-4945178060f4\updates.jsonl`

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