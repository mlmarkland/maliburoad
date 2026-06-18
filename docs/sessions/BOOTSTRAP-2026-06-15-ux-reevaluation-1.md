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

**Branch** `pr-11-fan-catalog-design` · **Green prod** `371397508650` · **Fan track complete** · **Ops thin live** (hero/facets/enrichment) · **Next: Phase 1b placement live**.

---

## Current session (2026-06-18)

| Field | Value |
|-------|-------|
| **Session ID** | `019edabd-379b-7301-ace4-4945178060f4` |
| **Updated** | 2026-06-18 |
| **Summary** | `docs/sessions/2026-06-18-hero-facets-ops-thin.md` |
| **Pointer** | `docs/sessions/LATEST-SESSION.json` |
| **Transcript** | `C:\Users\19727\.grok\sessions\C%3A%5Cdev%5Cmaliburoad\019edabd-379b-7301-ace4-4945178060f4\updates.jsonl` |
| **EPS** | Makato `LATEST-EPS.json` — Malibu feeds SESSION + `infra/green/LATEST-PHASE2.json` |
| **Full throttle** | `.grok/skills/full-throttle/SKILL.md` — reversible work at max tempo; HITL on irreversible gates |

---

## Read order (5 min)

1. `AGENTS.md`
2. `docs/CONTEXT-PORT.md`
3. `docs/sessions/LATEST-SESSION.json`
4. `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md` ← **authoritative UX sequencing**
5. `docs/sessions/2026-06-18-hero-facets-ops-thin.md` ← **latest shipped work**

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

## Shipped 2026-06-18 (ops thin — Track 2 complete)

| PR | Status |
|----|--------|
| PR-11f-acts | Live — Film structure tab |
| PR-11f-hero | Live — 40 scenes auto-bootstrap, Hero tab |
| PR-11e-browse-c | Live — facet chips (stub until hero reviewed) |
| PR-11f-full | Live — Enrichment tab, 886 queue |

## Connectivity live (2026-06-18)

| Item | Value |
|------|-------|
| Spaceship secret | `markland/corporate/spaceship-dns-marklandmakato` (Secrets Manager) |
| SES cross-account | `arn:aws:iam::100002491542:role/maliburoad-ses-sender` |
| EventBridge | `markland-corporate-events` / `markland-pointer-changed-eps` |
| Corporate mirror | `s3://markland-corporate-ops-100002491542/ops/architecture/connectivity/LATEST-CONNECTIVITY.json` |

## Dual SES exit (complete 2026-06-18)

| Exit | Result |
|------|--------|
| Malibu HITL | Bundle `90413d7f-6744-4efa-a0e2-ff607f69e9d7` → `ses:sent:0100019edcb14135-...` |
| Harness EPS | `eps-20260618` sent `eps@marklandmakato.one` → `montgomery@marklandmakato.one` |

## Current priority

1. **Phase 1b** — X + Telegram placement live (HITL test bundles only)
2. Principal review — Hero queue + act cuts (optional quality pass)
3. **Blue teardown** — Principal HITL only (`hitl_gates: blue_stack_teardown`)

**Not from Malibu:** RINX PAC (`C:\dev\rinx`) — separate repo; use `/rinx-pac` in RINX workspace only.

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

Deploy green: `pwsh scripts/deploy-aws-green.ps1` (full bundle; production `371397508650`)

AWS auth: `aws login` (complete browser prompt promptly — SSO expires if idle)

---

## Resume command

```
Continue Malibu Road — Phase 1b placement live (X/SES/Telegram) per plan doc
```

Or: `/maliburoad-bootstrap` then paste short bootstrap from `CONTEXT-PORT.md`.