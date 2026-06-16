# Malibu Road — Context port for new sessions

**Updated:** 2026-06-16  
**Repo:** `C:\dev\maliburoad`  
**GitHub:** `https://github.com/mlmarkland/maliburoad`  
**Branch:** `pr-11-fan-catalog-design`  
**Latest session:** `019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b` — see `docs/sessions/LATEST-SESSION.json`  
**Session summary:** `docs/sessions/2026-06-16-studio-qa-thumbnail-fix.md`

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
- AWS account 100002491542, us-east-1. Prefix maliburoad-*.
- Canonical: montgomerymarkland.com · API: api.montgomerymarkland.com
- Conversion scorecard: 60% Tubi / 40% Amazon.
- HITL before public outreach. Run commands yourself. Full-bundle deploy only.

Fan track (Track 1) complete: PR-11d2 Download, PR-11j Watch CTA, Quick simplify, PR-10d FFmpeg, no-watermark policy.
Current step: ops thin — PR-11f-acts → PR-11f-hero (not full 886 review UI first).
Last code: 19c9c17. Studio live; gallery thumbnails fixed after hard refresh.

Say: "Continue Malibu Road — [task]"
```

---

## Short bootstrap (copy-paste)

```
/maliburoad-bootstrap
Branch: pr-11-fan-catalog-design · commit 19c9c17
Read: LATEST-SESSION.json → 2026-06-16-studio-qa-thumbnail-fix.md → UX spec 2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md
Fan track: DONE (Download, Watch CTA, Quick simplify, PR-10d, no-watermark)
Next: PR-11f-acts director cuts → PR-11f-hero 30-50 scenes (ops thin)
Studio: https://www.montgomerymarkland.com/studio.html
```

---

## What this project is

**Malibu Road Swarm Platform** converts trailer awareness into platform watches (Tubi/Amazon) and review advocacy via:

1. **Public hub** (`www.montgomerymarkland.com`) — watch router, SEO, decode ritual, fan studio
2. **Command center** (`ops.montgomerymarkland.com`) — scorecard, catalog, HITL
3. **AWS swarm plane** — Bedrock multi-agent + Step Functions (`maliburoad-*` only)

---

## Where we are (2026-06-16)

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
| Fan track (Track 1) | **Complete** — Download, Watch CTA, Quick simplify, PR-10d, no-watermark |
| Studio gallery thumbnails | **Fixed** (`19c9c17`) — hard-refresh race + thumb hydration |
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
DONE (fan): PR-11d2 Download, PR-11j Watch CTA, Quick simplify, PR-10d FFmpeg, no-watermark policy
DONE (fix): gallery thumbnail hard-refresh (19c9c17)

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
3. Grok transcript (local): path in `grokTranscript` field of LATEST-SESSION.json
4. Session summary: `docs/sessions/2026-06-16-studio-qa-thumbnail-fix.md`

---

## Do not commit

- `services/lambda/mezzanine_*/boto3*` (pip debris)
- `tmp-*`, `agent-tools/`, root stray `app/`/`data/`