# Bootstrap — UX Reevaluation 1 session (if context lost)

Use this file when resuming work after a crash or new chat without transcript.

---

## One-line state

**Branch** `pr-11-fan-catalog-design` · **Last code** `8101fea` · **Live Studio stable** · **Roadmap rebalanced** per UX Proposal Mid-Roadmap Reevaluation 1.

---

## Read order (5 min)

1. `AGENTS.md`
2. `docs/CONTEXT-PORT.md`
3. `docs/sessions/LATEST-SESSION.json`
4. `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md` ← **authoritative UX sequencing**
5. `docs/sessions/2026-06-15-studio-stability-pr11h-ux-reevaluation.md`

Optional: `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md` (DAG + backlog)

---

## What was done (2026-06-15)

| Deliverable | Reference |
|-------------|-----------|
| Gallery init + model dropdown fix | `8e1e9c1` |
| PR-11h webhooks, lite catalog, batch thumbs | `8101fea` |
| UX mid-roadmap reevaluation | `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md` |

---

## Current priority (fan-weighted default D)

1. **PR-11d2** — Download button (`hub/js/share-sheet.js`)
2. **PR-11j-watch-cta** — Watch on Tubi/Amazon after create
3. **PR-11j-quick-simplify** — Quick panel without model picker
4. **PR-11f-acts** — Ops act cuts (thin)
5. **PR-11f-hero** — 30–50 hero scenes with titles/tags
6. **PR-10d** — FFmpeg extract worker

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
node scripts/test-studio-deep.mjs
node scripts/test-studio-browse.mjs
node scripts/test-hub-paths.mjs
cd services/api && python -m pytest tests/test_fan.py tests/test_gen_live.py -q
```

Deploy: `pwsh scripts/deploy-aws.ps1` (full bundle only)

---

## Grok transcript (local)

```
C:\Users\19727\.grok\sessions\C%3A%5Cdev%5Cmaliburoad\019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b\updates.jsonl
```

---

## Resume command

```
Continue Malibu Road — implement PR-11d2 Download per UX Reevaluation 1
```

Or: `/maliburoad-bootstrap` then paste short bootstrap from `CONTEXT-PORT.md`.