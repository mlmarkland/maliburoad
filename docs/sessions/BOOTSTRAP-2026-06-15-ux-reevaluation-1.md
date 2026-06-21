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

**Branch** `master` (`cceaa72`) · **PR #4** `night/conversion-wave1` ready for review · **Green prod** `371397508650` · **Wave 1 deployed** (browse sort, hero SEO ops, prompt preview) · **CI** master 265 / PR #4 274 pytest · **Next: merge PR #4 → PR-0 → hero curation → PR-3**.

---

## Current session (2026-06-21)

| Field | Value |
|-------|-------|
| **Session ID** | `019ee773-3aba-77b3-a082-313797bd14d1` |
| **Updated** | 2026-06-21 |
| **Summary** | `docs/sessions/2026-06-21-conversion-wave1-overnight.md` |
| **Pointer** | `docs/sessions/LATEST-SESSION.json` |
| **Transcript** | `C:\Users\19727\.grok\sessions\C%3A%5Cdev%5Cmaliburoad\019ee773-3aba-77b3-a082-313797bd14d1\updates.jsonl` |
| **EPS** | Makato `LATEST-EPS.json` — Malibu feeds SESSION + `infra/green/LATEST-PHASE2.json` |
| **Full throttle** | `.grok/skills/full-throttle/SKILL.md` — reversible work at max tempo; HITL on irreversible gates |

---

## Read order (5 min)

1. `AGENTS.md`
2. `docs/CONTEXT-PORT.md`
3. `docs/sessions/LATEST-SESSION.json`
4. `docs/superpowers/specs/2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md` ← **authoritative UX sequencing**
5. `docs/sessions/2026-06-21-conversion-wave1-overnight.md` ← **latest shipped work**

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

## Shipped 2026-06-21 (Phase A polish)

| PR | Commit | Status |
|----|--------|--------|
| PR-studio-trim-preview (a/b/c) | `43c9dce` … `d4d239f` | Live — preview-clip API + Studio video + mobile deep |
| PR-studio-grok-stepper | `72e74a6` | Live — pre-flight plan + in-job phases |
| PR-studio-rate-ux | `7a32e4d` | Live — hourly remix quota meter |

## Shipped 2026-06-21 (desktop deep + design)

| Item | Status |
|------|--------|
| Desktop deep QA | `npm run test:studio-deep` — 7 checks (`994ba8c`) |
| Conversion phase design | rev 4 approved — `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` |
| Code review | `docs/superpowers/reviews/2026-06-21-malibu-road-conversion-phase-code-review.md` |

## Shipped 2026-06-21 (conversion wave 1 — green prod)

| PR | Status |
|----|--------|
| PR-2 browse sort | Live — `_sort_scenes()` + hero badges (`cd2bc49`) |
| PR-1 hero SEO ops | Live — marketing blurb, seo_slug, seo_published panel |
| PR-5 prompt visibility | Live — `resolved_prompt` on plan + Advanced preview UI |
| PR-6a-prep | Live — paginated Dynamo rate-limit scan |
| PR #4 | Ready for review — https://github.com/mlmarkland/maliburoad/pull/4 |

## Current priority

1. **Merge PR #4** — brings wave 1 onto `master` (274 pytest)
2. **PR-0** — Film director cuts (`PATCH /ops/catalog/film`)
3. **Montgomery hero curation** — Ops › Hero scenes (31/32 need review)
4. **PR-3** — Hero SEO landers + sitemap
5. **PR-6a** — Remix history API
6. **PR-CR-0..4** — Character reference factory (Fan Studio Grok consistency) — after PR #4 merge
7. **Blue teardown** — Principal HITL only (`hitl_gates: blue_stack_teardown`)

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
npm run test:studio-mobile
npm run test:studio-mobile-deep
npm run test:api
node scripts/test-grok-live-checklist.mjs
gh run list --limit 3
```

Deploy green: `pwsh scripts/deploy-aws-green.ps1` (full bundle; production `371397508650`)

AWS auth: `aws login` (complete browser prompt promptly — SSO expires if idle)

---

## Resume command

```
Continue Malibu Road — merge PR #4 → hero curation → PR-3 SEO landers
```

Or: `/maliburoad-bootstrap` then paste short bootstrap from `CONTEXT-PORT.md`.