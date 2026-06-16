# Bootstrap — Malibu Road session (if context lost)

Use this file when resuming work after a crash or new chat without transcript.

---

## Bootstrap command

```
/maliburoad-bootstrap
```

Or paste the short bootstrap from `docs/CONTEXT-PORT.md` § Short bootstrap.

---

## One-line state

**Branch** `pr-11-fan-catalog-design` · **Last code** `19c9c17` · **Fan track complete** · **Next: ops thin (PR-11f-acts)** · **Studio live + thumbnails fixed**.

---

## Current session

| Field | Value |
|-------|-------|
| **Session ID** | `019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b` |
| **Updated** | 2026-06-16 |
| **Summary** | `docs/sessions/2026-06-16-studio-qa-thumbnail-fix.md` |
| **Pointer** | `docs/sessions/LATEST-SESSION.json` |
| **Transcript** | `C:\Users\19727\.grok\sessions\C%3A%5Cdev%5Cmaliburoad\019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b\updates.jsonl` |

---

## Read order (5 min)

1. `AGENTS.md`
2. `docs/CONTEXT-PORT.md`
3. `docs/sessions/LATEST-SESSION.json`
4. `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md` ← **authoritative UX sequencing**
5. `docs/sessions/2026-06-16-studio-qa-thumbnail-fix.md` ← **latest shipped work**

Optional: `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md` (DAG + backlog)

---

## What was done (2026-06-16)

| Deliverable | Reference |
|-------------|-----------|
| PR-11j Watch CTA | `af4abf8` |
| PR-11j Quick simplify + model bar flash fix | `65538e5`, `cff844b` |
| No-watermark content policy + PR-10d FFmpeg | `0a5e6b9` |
| Gallery thumbnail hard-refresh fix | `19c9c17` (deployed live) |
| Thumb regression tests | `scripts/test-studio-thumbs.mjs`, `scripts/test-studio-thumb-race.mjs` |

### Fan track (Track 1) — **complete**

- PR-11d2 Download
- PR-11j Watch CTA
- PR-11j Quick simplify
- PR-10d FFmpeg extract worker
- No-watermark fan output policy

---

## Current priority (ops thin — Track 2)

1. **PR-11f-acts** — Ops act cuts (3 act end TCs)
2. **PR-11f-hero** — 30–50 hero scenes with titles/tags
3. **PR-11e-browse-c** — Facet chips (after enrichment)

**Not next:** full 886-scene ops editor, PR-11h v2 Pika, facet chips before enrichment.

---

## Live URLs

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| Ops catalog | https://ops.montgomerymarkland.com/catalog.html |

---

## Verify before claiming done

```powershell
cd C:\dev\maliburoad
node scripts/test-studio-thumb-race.mjs
node scripts/test-studio-thumbs.mjs
node scripts/test-studio-deep.mjs
node scripts/test-studio-browse.mjs
node scripts/test-hub-paths.mjs
cd services/api && python -m pytest tests/test_fan.py tests/test_gen_live.py -q
```

Deploy: `npm run build:hub` then `pwsh scripts/deploy-aws.ps1` (full bundle; CloudFront invalidation included)

AWS auth: `aws login` (complete browser prompt promptly — SSO expires if idle)

---

## Resume command

```
Continue Malibu Road — implement PR-11f-acts director cuts per UX Reevaluation 1
```

Or: `/maliburoad-bootstrap` then paste short bootstrap from `CONTEXT-PORT.md`.