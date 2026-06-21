# Malibu Road Conversion Phase — Code Review Notes

**Reviewed:** 2026-06-21  
**Design doc:** `docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md` (rev 3 at review time → **rev 4 incorporates findings**)  
**Repo:** `C:\dev\maliburoad` · commit `994ba8c` (trim preview QA)  
**Reviewer:** Code review persona (read-only)  
**Disposition:** Findings integrated into design rev 4 (2026-06-21)

---

## A. Design Document Accuracy (vs codebase)

### Issue 1: Swarm catalog S3 key is wrong
- **Severity**: major
- **Category**: design-accuracy
- **File:Line**: `docs/.../2026-06-21-malibu-road-conversion-phase-design.md` §7.1 (`CATALOG_KEY = "config/fan-catalog.json"`)
- **Description**: Design specifies `config/fan-catalog.json` for swarm supervisor catalog reads. Production catalog is published to `fan/catalog.json` (`services/api/app/ops/catalog.py:24`, `publish_catalog()` at `:76-82`). Mezzanine refresh Lambda also defaults to `fan/catalog.json` (`services/lambda/mezzanine_catalog_refresh/handler.py:33`).
- **Suggestion**: Change §7.1 to `CATALOG_KEY = "fan/catalog.json"` (same bucket: `CREATIVE_SOURCE_BUCKET`). Add acceptance test that supervisor load path matches `CATALOG_S3_KEY` in `catalog.py`.
- **Status**: open

### Issue 2: `hero_summary()` omits `marketing_blurb` — PR-1 UI plan incomplete
- **Severity**: major
- **Category**: design-accuracy
- **File:Line**: `services/api/app/ops/hero.py:153-175` vs design §1.3 (hero panel `#hero-marketing`)
- **Description**: Design says add `marketing_blurb` to hero panel and notes API already accepts it via `patch_hero_scene()`. True for PATCH, but `GET /ops/catalog/hero` returns a trimmed hero object that **excludes** `marketing_blurb` (and `sort_order`, `seo_*`). Ops `catalog.js` `fillHeroForm()` (`ops/js/catalog.js:421-433`) never loads marketing text; only the asset tab `#field-marketing` does.
- **Suggestion**: Extend PR-1 scope to include `hero_summary()` response fields + `fillHeroForm()` / `collectHeroPatch()` wiring. Document that hero tab cannot show existing blurbs without this API change.
- **Status**: open

### Issue 3: PR-6 scan pattern reference should be `fan_gallery`, not `rate_limit`
- **Severity**: minor
- **Category**: design-accuracy
- **File:Line**: design §4.3 vs `services/api/app/fan/rate_limit.py:26-29` vs `services/api/app/ops/fan_gallery.py:132-136`
- **Description**: Design tells implementers to copy the `rate_limit.py:26` scan pattern for history MVP. That scan has **no pagination** (`LastEvaluatedKey`). `fan_gallery.py` already paginates full-table scans correctly.
- **Suggestion**: Update PR-6a to reference `_list_dynamodb_fan_jobs()` in `fan_gallery.py` as the canonical scan template; note `rate_limit.py` as an anti-pattern at scale.
- **Status**: open

### Issue 4: Watch-click per-job attribution is more complete than design states
- **Severity**: minor
- **Category**: design-accuracy
- **File:Line**: design §6.2 (`complete_to_watch_rate` semantics) vs `hub/js/share-sheet.js:332-355,508-545`
- **Description**: Design defers per-job complete→watch join and cites “partial” `share-sheet.js` instrumentation. In code, `openWatch()` / `trackWatch()` spread `extra` containing `fan_job_id` and `template_id` into `POST /fan/events` for `fan_studio_watch_click`. Join is feasible today if scorecard aggregates on `fan_job_id` (both complete and watch events carry it).
- **Suggestion**: Revise §6.2: MVP global ratio is a product choice, not a instrumentation blocker. Per-job join blocked mainly by missing `workflow` / `scene_id` / `output_mode` on **complete** events (see B.11).
- **Status**: open

### Issue 5: `verify:seo` hero URL assertion is proposed, not present
- **Severity**: minor
- **Category**: design-accuracy
- **File:Line**: design §2 step 4 vs `scripts/verify-seo-build.mjs:1-31`
- **Description**: Design says PR-3 adds hero URL count assertion when catalog has `seo_published` heroes. Current `verify-seo-build.mjs` only checks static hub artifacts (robots, sitemap shape, JSON-LD). No hero lander or count checks exist yet.
- **Suggestion**: Accurate as **future PR-3** work; label explicitly “not shipped” in §2 current-state table to avoid implying gate exists today.
- **Status**: open

### Issue 6: Line references drift (studio data path)
- **Severity**: nit
- **Category**: design-accuracy
- **File:Line**: design §1.4 (`studio.js:613`, `:924-927`) vs `hub/js/studio.js:611-618`, `:924-927`
- **Description**: Static fallback is `loadStaticData()` at ~611–618 (`fetchJson("/data/fan-catalog.json")`), not line 613. API scene reload is `ensureSceneCatalog()` at 906–921; `loadData()` API branch starts at 924.
- **Suggestion**: Refresh line citations in rev 4 for maintainability.
- **Status**: open

### Issue 7: Auto-bootstrap on hero tab open not documented
- **Severity**: minor
- **Category**: design-accuracy
- **File:Line**: `services/api/app/main.py:319-326` vs design §1.3 workflow
- **Description**: `GET /ops/catalog/hero` calls `bootstrap_hero_scenes()` when `hero_count < 30` (hardcoded), independent of `HERO_TARGET_DEFAULT` (40) or prod `hero_target: 32`. Prod (32 heroes) won't hit this; a partial wipe dropping below 30 would silently re-bootstrap on tab open.
- **Suggestion**: Document the `< 30` gate in §1.3 or align it with `HERO_TARGET_MIN` / `hero_target` from catalog.
- **Status**: open

### Issue 8: PR-2 dependency on PR-1 is overstated
- **Severity**: nit
- **Category**: design-accuracy
- **File:Line**: design PR Plan (`PR-2 Depends: PR-1`)
- **Description**: `_sort_scenes()` hero-rank fix (`catalog_api.py:54-61`) uses only `ops.hero_scene`, `hero_rank`, `needs_review`, `sort_order` — all present on stub heroes today. No `seo_slug` / `seo_published` required.
- **Suggestion**: Mark PR-2 as parallelizable with PR-1 (soft dependency for release ordering only).
- **Status**: open

### Issue 9: Trim preview retry (994ba8c) shipped — design silent
- **Severity**: nit
- **Category**: design-accuracy
- **File:Line**: `hub/js/studio.js:2421-2427` · commit `994ba8c`
- **Description**: Design Overview claims Phase A trim preview is live but does not mention the shipped retry fix: `applyPreviewClip()` reloads same URL when wrap is in error state; deep tests in `scripts/test-studio-deep.mjs`.
- **Suggestion**: Add “Recent shipped” bullet under Background for QA commit 994ba8c so PR planners don't re-implement.
- **Status**: open

### Issue 10: Catalog baseline claims verified — accurate
- **Severity**: nit
- **Category**: design-accuracy
- **File:Line**: `hub/data/fan-catalog.json:36636-36642` · `services/api/data/fan-catalog.json` (mirror)
- **Description**: Verified: 32 `hero_scene`, 1 `needs_review: false`, `browse_enrichment.pass: 0`, `acts_mode: placeholder_thirds`, 886 scenes in assets. Matches design table.
- **Suggestion**: None — baseline is correct.
- **Status**: open (informational; no action)

---

## B. Codebase Issues (existing bugs / risks relevant to next PRs)

### Issue 11: `_sort_scenes()` ignores hero rank — browse order unaffected by curation
- **Severity**: major
- **Category**: both
- **File:Line**: `services/api/app/fan/catalog_api.py:54-61`
- **Description**: Sort key uses `sort_order` + `created_at` only. Reviewed heroes with `hero_rank` (e.g. scene-001 `hero_rank: 1`, `sort_order: 1` at `hub/data/fan-catalog.json:605-610`) do not sort ahead of non-heroes. `list_assets()` → `_sort_scenes()` is the prod Studio path (`studio.js:913`).
- **Suggestion**: Implement design §1.4 sort key in PR-2; add `test_fan.py` cases for reviewed hero precedence.
- **Status**: open

### Issue 12: `patch_hero_scene()` missing SEO + `sort_order` sync on mark reviewed
- **Severity**: major
- **Category**: both
- **File:Line**: `services/api/app/ops/hero.py:179-230`
- **Description**: No `seo_slug`, `seo_published`, or `sort_order = hero_rank` on `mark_reviewed`. No spoiler/review gates for `seo_published`. Confirmed no `seo_slug`/`seo_published` anywhere in repo.
- **Suggestion**: PR-1 as designed; add validation tests in `test_ops_hero.py`.
- **Status**: open

### Issue 13: Ops hero panel cannot edit `marketing_blurb`
- **Severity**: major
- **Category**: codebase
- **File:Line**: `ops/js/catalog.js:461-474` · `ops/catalog.html` (no `#hero-marketing`)
- **Description**: `collectHeroPatch()` sends decode/moods/locations/characters but not `marketing_blurb`. Field exists only on asset detail tab (`#field-marketing`, `catalog.js:226,246`).
- **Suggestion**: PR-1 UI + extend `hero_summary()` payload (see A.2).
- **Status**: open

### Issue 14: `FanEventIn` regex + handler drop attribution fields
- **Severity**: major
- **Category**: both
- **File:Line**: `services/api/app/main.py:619-629,947-960` · `services/api/app/scorecard.py:21-27,76-77`
- **Description**: Only 5 event types allowed. `fan_event()` forwards a fixed 7-field dict — no `workflow`, `scene_id`, `output_mode`, `guided_preset_id`, etc. `compute_scorecard()` counts flat event types only; no `fan_funnel` / `fan_by_workflow` / `hero_seo` blocks.
- **Suggestion**: PR-9 as designed; add regression test that `workflow` on `fan_job_complete` persists in Dynamo.
- **Status**: open

### Issue 15: `studio.js` sends `workflow` on complete but API strips it
- **Severity**: major
- **Category**: codebase
- **File:Line**: `hub/js/studio.js:3098-3107,3146-3156` · `main.py:619-629`
- **Description**: Client POST includes `workflow: job.workflow`, but `FanEventIn` has no `workflow` field (Pydantic ignores extra keys) and handler never logs it. `maliburoadTrack` receives workflow; Dynamo does not.
- **Suggestion**: Expand `FanEventIn` + handler in PR-9; enrich payload with `scene_id`, `output_mode`, `guided_preset_id` as design §6.2 specifies.
- **Status**: open

### Issue 16: `plan_fan_job()` returns only `grok_progress` — no prompt preview
- **Severity**: major
- **Category**: both
- **File:Line**: `services/api/app/fan/jobs.py:128-129,546-557` · `hub/js/studio.js:575-600`
- **Description**: `FanJobPlanOut` has single field. `refreshGrokPlan()` renders `data.grok_progress` only; no `#advanced-prompt-preview` in `hub/studio.html`.
- **Suggestion**: PR-5; guard `resolved_prompt` per design §3.1 table (`short_video` excluded — aligns with `_grok_video_job_payload` at `grok_imagine.py:173-182`).
- **Status**: open

### Issue 17: No remix history / visitor identity / extend path
- **Severity**: major
- **Category**: both
- **File:Line**: `services/api/app/fan/jobs.py:60-84` · `services/api/app/main.py:979-986`
- **Description**: No `source_job_id`, `visitor_id`, `GET /fan/jobs/history`. `maliburoad_action` handler supports `process_fan_job` and placement only — no `complete_full_film_job`. `output_mode` Literal lacks `full_film_remix` (`jobs.py:74`).
- **Suggestion**: PR-6a → PR-8 → PR-10c sequencing as design; do not start UI history before cookie auth lands.
- **Status**: open

### Issue 18: `rate_limit.py` Dynamo scan lacks pagination — undercount risk
- **Severity**: major
- **Category**: codebase
- **File:Line**: `services/api/app/fan/rate_limit.py:26-29`
- **Description**: Single-page `scan` with `FilterExpression` on `client_ip`. Tables larger than one scan page can undercount jobs, weakening hourly rate limit. Contrast `fan_gallery.py:132-136` which paginates.
- **Suggestion**: Fix pagination before PR-6 adds another scan; or prioritize PR-6b GSI. Document as pre-existing risk in design §4.3.
- **Status**: open

### Issue 19: Preview-clip rate limit is in-process memory only
- **Severity**: major
- **Category**: codebase
- **File:Line**: `services/api/app/fan/rate_limit.py:86-105` · `services/api/app/fan/preview_clip.py:252`
- **Description**: `check_preview_clip_rate_limit()` uses module-level `_preview_clip_hits` dict. API Lambda concurrent instances do not share state; limit resets on cold start. Trim preview is live (Phase A) and triggers FFmpeg/Lambda work.
- **Suggestion**: Move preview limits to Dynamo (partition key `client_ip` + TTL) or API GW throttling; note in observability §.
- **Status**: open

### Issue 20: `build-hub.mjs` — static 10-page sitemap only
- **Severity**: major
- **Category**: both
- **File:Line**: `scripts/build-hub.mjs:194-231` · `hub/data/seo.json:20-31`
- **Description**: Sitemap generated from `seo.pages` (10 URLs). No `fan-catalog.json` read, no `/scene/{slug}.html` emission, no thumb copy. Matches design gap statement.
- **Suggestion**: PR-3 pipeline as designed; block GSC handoff (PR-13) on hub deploy gate.
- **Status**: open

### Issue 21: `deploy-hub-green.ps1` missing SEO gate steps
- **Severity**: major
- **Category**: both
- **File:Line**: `scripts/deploy-hub-green.ps1:24` vs `scripts/deploy-aws.ps1:400-401`
- **Description**: Green hub deploy runs `npm run build:hub` only — no `fetch-hero-thumbs.mjs`, no `npm run verify:seo`. Full bundle deploy includes verify. Design correctly flags this; code confirms green path is weaker.
- **Suggestion**: Add verify (and thumb fetch) to `deploy-hub-green.ps1` in PR-3; fail deploy on mismatch.
- **Status**: open

### Issue 22: CI has no hub SEO / build-hub job
- **Severity**: minor
- **Category**: both
- **File:Line**: `.github/workflows/ci.yml:9-41`
- **Description**: Jobs: `api`, `hub-mobile` only. No static `build:hub` or `verify:seo`. Matches design “optional PR-3 follow-up”.
- **Suggestion**: Add `hub-seo` job (no AWS creds) per design §2.
- **Status**: open

### Issue 23: Swarm supervisor — text-only bundles, catalog env unused for assets
- **Severity**: major
- **Category**: both
- **File:Line**: `services/lambda/swarm_supervisor/handler.py:51-87,127,161`
- **Description**: `CREATIVE_SOURCE_BUCKET` used only for mission report JSON (`swarm/reports/`). HITL bundles have caption text + `hook_id` refs only — no hero thumbs, no fan job assets, no catalog read.
- **Suggestion**: PR-12 as designed; fix catalog key (A.1) before implementation.
- **Status**: open

### Issue 24: `maliburoad-fan-jobs` absent from Terraform
- **Severity**: minor
- **Category**: both
- **File:Line**: `infra/terraform/` (only `placement.tf`, `creatives.tf`, `main.tf`) · `infra/green/LATEST-STATUS.json:31`
- **Description**: Table exists in green (`fanJobsTable`) but not in IaC. Design PR-6b plan is accurate.
- **Suggestion**: Import table before GSI to avoid drift.
- **Status**: open

### Issue 25: Full-film remix blocked on `acts_mode: placeholder_thirds`
- **Severity**: major
- **Category**: both
- **File:Line**: `hub/data/fan-catalog.json:36566` · `services/api/app/ops/catalog.py:335-343` · `guided-remix-presets.json` (`whole_film.enabled: false`)
- **Description**: Director cuts API exists (`PATCH /ops/catalog/film`) but prod catalog still placeholder. Guided scope `whole_film` disabled. No full-film SFN/Lambdas in repo.
- **Suggestion**: PR-0 (Montgomery HITL) before PR-10 spike; design prerequisite table is correct.
- **Status**: open

### Issue 26: `complete_external_job()` cannot complete pre-stitched full-film output
- **Severity**: major
- **Category**: both
- **File:Line**: `services/api/app/gen/webhooks.py:95-114`
- **Description**: Always uploads in-memory bytes to `fan/{job_id}/{adapter_id}-derived.{ext}`. Design's `complete_job_with_output_key()` is required for `full-remix.mp4` — not implemented.
- **Suggestion**: PR-10c exactly as sketched; add unit test with mock S3 head_object.
- **Status**: open

### Issue 27: Enrichment live gate inconsistent if `needs_review` patched without `mark_reviewed`
- **Severity**: minor
- **Category**: codebase
- **File:Line**: `services/api/app/ops/hero.py:192-196,225-227`
- **Description**: `patch_hero_scene` accepts `ops.needs_review` via patch dict, and always recomputes `hero_reviewed` + pass at end. Good. But `mark_reviewed` boolean and direct `ops.needs_review: false` are dual paths — UI uses `mark_reviewed` only (`catalog.js:464`). Low risk.
- **Suggestion**: PR-4 tests should cover both paths; document single preferred path in Ops copy.
- **Status**: open

### Issue 28: Preview clip stub MP4 in `auto` mode when FFmpeg/Lambda unavailable
- **Severity**: minor
- **Category**: codebase
- **File:Line**: `services/api/app/fan/preview_clip.py:139-145,238-241`
- **Description**: `_preview_stub_mp4()` writes minimal valid MP4 (~tens of bytes) when no FFmpeg/Lambda. Studio video may fail to decode; user sees error state. Prod green has Lambda path; local dev risk only.
- **Suggestion**: Return 503 instead of stub in production `auto` mode; keep stub for unit tests only.
- **Status**: open

### Issue 29: `studio-browse.js` — no hero badge, no client sort (accurate gap)
- **Severity**: minor
- **Category**: codebase
- **File:Line**: `hub/js/studio-browse.js:191-207`
- **Description**: `filteredScenes()` filters only; no sort by `hero_rank`. Design PR-2 hero-badge chip not present. Facet helpers prefer hero moods in stub mode (`:64, :74`) — works but order is wrong until API fix.
- **Suggestion**: PR-2 API sort first; badge chip optional UX.
- **Status**: open

### Issue 30: CloudFront invalidation may miss future `/scene/*` paths
- **Severity**: minor
- **Category**: codebase
- **File:Line**: `scripts/deploy-hub-green.ps1:29`
- **Description**: Invalidation paths are explicit list + `/*` (which should cover scene landers). Design should note `/*` invalidation already present — lower risk than stated.
- **Suggestion**: After PR-3, add smoke check that a new `/scene/{slug}.html` returns 200 post-deploy.
- **Status**: open

### Issue 31: `list_ops_fan_jobs` full-table scan for swarm fan-asset pick
- **Severity**: minor
- **Category**: codebase
- **File:Line**: `services/api/app/ops/fan_gallery.py:127-137,189-212`
- **Description**: PR-12 design proposes filtering completed jobs via `GET /ops/fan-jobs`. Endpoint works but loads **all** jobs via paginated scan, filters in memory, then pages — O(n) per request. Acceptable at current volume; will hurt as table grows.
- **Suggestion**: Add `workflow` / `status` query params or GSI before swarm missions run frequently.
- **Status**: open

---

## Summary Verdict

| Severity | Open issues |
|----------|-------------|
| **critical** | 0 |
| **major** | 18 |
| **minor** | 11 |
| **nit** | 3 |
| **Total open** | **32** (31 actionable + 1 informational) |

### Top 5 blocking themes

1. **Hero curation invisible to fans** — browse sort ignores `hero_rank`; no SEO fields/landers; Ops hero tab missing `marketing_blurb`; API summary strips fields (Issues 11–13, 20).
2. **Conversion measurement not wired** — `FanEventIn`/handler/scorecard gaps; complete events missing dimensions (Issues 14–15).
3. **Studio iteration loop absent** — no visitor cookie, history, extend, or full-film path (Issues 17, 25–26).
4. **Hub SEO deploy gate incomplete on green** — `build-hub` static-only; `deploy-hub-green.ps1` skips `verify:seo` and thumb fetch (Issues 20–21).
5. **Scale / abuse risks in Dynamo scans and in-memory rate limits** — affects history MVP and live trim preview (Issues 18–19, 31).

### Design doc overall accuracy

**Mostly accurate (rev 3)** — catalog baseline, enrichment 50% rule, gap analysis, PR sequencing, and `complete_external_job` limitation are well verified. **Must-fix doc errors:** swarm catalog S3 key (A.1), `hero_summary()` omission for PR-1 (A.2), scan template reference (A.3). Design is implementation-ready after those revisions.

---

*End of review.*