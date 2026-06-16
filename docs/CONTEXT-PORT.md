# Malibu Road — Context port for new sessions

**Updated:** 2026-06-15  
**Repo:** `C:\dev\maliburoad`  
**GitHub:** `https://github.com/mlmarkland/maliburoad`  
**Branch:** `pr-11-fan-catalog-design`  
**Latest session:** `019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b` — see `docs/sessions/LATEST-SESSION.json`

**Bootstrap:** `/maliburoad-bootstrap` or `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`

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
- AWS account 100002491542, us-east-1. Prefix maliburoad-*.
- Canonical: montgomerymarkland.com · API: api.montgomerymarkland.com
- Conversion scorecard: 60% Tubi / 40% Amazon.
- HITL before public outreach. Run commands yourself. Full-bundle deploy only.

Current step (UX Reevaluation 1): PR-11d2 Download → PR-11j Watch CTA → Quick simplify.
Thin ops in parallel: PR-11f-acts + PR-11f-hero (not full 886 review UI first).
Last code: 8101fea. Studio live and stable.

Say: "Continue Malibu Road — [task]"
```

---

## Short bootstrap (copy-paste)

```
/maliburoad-bootstrap
Branch: pr-11-fan-catalog-design · commit 8101fea
Read: LATEST-SESSION.json → UX spec 2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md
Next: PR-11d2 Download, PR-11j Watch CTA, Quick simplify (fan track)
Ops thin: act cuts + 30-50 hero scenes (not full 886 editor)
Studio: https://www.montgomerymarkland.com/studio.html
```

---

## What this project is

**Malibu Road Swarm Platform** converts trailer awareness into platform watches (Tubi/Amazon) and review advocacy via:

1. **Public hub** (`www.montgomerymarkland.com`) — watch router, SEO, decode ritual, fan studio
2. **Command center** (`ops.montgomerymarkland.com`) — scorecard, catalog, HITL
3. **AWS swarm plane** — Bedrock multi-agent + Step Functions (`maliburoad-*` only)

---

## Where we are (2026-06-15)

| Item | Status |
|------|--------|
| Hub + API + Ops | **Live** on `montgomerymarkland.com` |
| Mezzanine + 886 scenes | **Complete** (PR-11i) |
| Catalog API (PR-11c) | **Complete** — lite catalog + quick scenes + batch thumbs |
| Studio Quick/Custom (PR-11d) | **Complete** |
| Scene browse 3×3 (PR-11e) | **Complete** + stability hardening |
| Decoder (PR-11g) | **Complete** |
| Gen adapters v1 (PR-11h) | **Complete** — Grok/Kling/Luma/Runway poll + webhooks |
| UX mid-roadmap reevaluation | **Approved** — dual-track, fan-weighted default |
| **Next (fan track)** | PR-11d2 Download · PR-11j Watch CTA · Quick simplify |
| **Next (ops thin)** | PR-11f-acts · PR-11f-hero scenes |
| **Deferred** | Full 886 ops editor · PR-11h v2 Pika · facet chips before enrichment |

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

Track 1 (fan):  PR-11d2 Download → PR-11j Watch CTA → Quick simplify → PR-10d FFmpeg
Track 2 (ops):  PR-11f-acts → PR-11f-hero → PR-11e-browse-c facets
DEFER:          full PR-11f, PR-11h v2, advanced upload/reference
```

### Fan output policy (locked 2026-06-16)

Fan-derived outputs are **content artifacts**, not billboards. **No burn-in branding** on any output (mezzanine clips, gen video, static renders). User-authored text on meme/quote templates is content overlay, not marketing.

Conversion lives in the **share sheet** (Watch on Tubi/Amazon), short links, and the authoritative full feature — not defacing pixels. Outputs must stay clean for re-ingest into Studio and recursive generative chains.

---

## Key commands

```powershell
cd C:\dev\maliburoad
git checkout pr-11-fan-catalog-design
node scripts/test-studio-deep.mjs
node scripts/test-studio-browse.mjs
pwsh scripts/deploy-aws.ps1
cd services/api && python -m pytest tests/test_fan.py tests/test_gen_live.py -q
```

---

## Recover a crashed session

1. `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`
2. `docs/sessions/LATEST-SESSION.json`
3. Grok transcript (local): path in `grokTranscript` field of LATEST-SESSION.json
4. Session summary: `docs/sessions/2026-06-15-studio-stability-pr11h-ux-reevaluation.md`

---

## Do not commit

- `services/lambda/mezzanine_*/boto3*` (pip debris)
- `tmp-*`, `agent-tools/`, root stray `app/`/`data/`