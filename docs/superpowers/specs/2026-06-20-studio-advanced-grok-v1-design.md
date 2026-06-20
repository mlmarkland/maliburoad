# Studio Advanced — Grok Imagine v1 Workflow Design

| Field | Value |
|-------|-------|
| **Date** | 2026-06-20 |
| **Status** | Live verified — 26/26 checklist 2026-06-20 (`npm run test:grok-live`) |
| **Branch** | `pr-11-fan-catalog-design` |
| **Surfaces** | `hub/studio.html` · `hub/js/studio.js` · `services/api/app/gen/*` · `services/api/app/fan/*` |
| **Authority** | Extends `2026-06-14-fan-catalog-ingest-studio-workflows-design.md` |
| **Next** | Implementation plan via `/execute-plan` after approval |

---

## Locked decisions (2026-06-20 brainstorm)

| Topic | Decision |
|-------|----------|
| Still / one-sheet static PIL | **Removed** — no standalone platform static path |
| Still / one-sheet outputs | **Grok static image** (image edit) or **Grok animated photo** (image-to-video) only |
| Default model | **Grok Imagine** (`grok_imagine`) in Advanced |
| UI vs backend naming | **Split** — backend keeps `output_mode` enum + xAI endpoint names; UI uses human behavior labels (see §2.3) |
| Scene short (human) | **Grok short remix** — reimagine trimmed clip; output length = match trim / 6s / 8s / 10s |
| Scene long (human) | **Grok extender** — reimagine trimmed clip, then **add** seconds (extend slider; 0 = reimagine only) |
| Long extender API | `/videos/edits` → S3 stage → `/videos/extensions` × N |
| Short remix API | `/videos/edits` first; extensions chained **only when** chosen output length exceeds edit output (hidden from user) |
| Edit input length | Timeline trim (API inherits duration, cap **8.7s**) |
| Intermediate edit output | **Stage to S3** (`fan/{job_id}/remix-edit.mp4`) before any extend step |
| Sourceless workflows | **Sub-PR** — not v1 (see §9) |
| Casual defaults | **Out of scope** — pick 3 workflows after Advanced v1 ships |
| Multi-call chains | **Both** short remix and extender may require 1 edit + 0–N extends — must be bounded, persisted, timeout-safe |
| Cost guardrails | Hard caps on API calls + extend seconds; pre-flight estimate in UI; **fail closed** on timeout — no silent retries |
| Fail-friendly | Plain-language errors — e.g. *"Your settings are too long for Grok Imagine — try shortening your duration."* (§4.7) |

---

## 1. Objective

Finalize **Studio Advanced (Custom)** so all seven **sourced** workflows work live with Grok Imagine. Fix long extender failures. Present **human-intuitive** labels and hints while backend dispatch follows xAI API semantics exactly.

**Success criteria (v1)**

- All seven sourced workflows complete in **live** mode with Grok key configured.
- **Grok extender**: reimagine-only (extend=0) and reimagine+add paths work; phased status copy.
- **Grok short remix**: reimagine from video source with output-length picker; no “extension” language in UI.
- Still/one-sheet never fall back to PIL when Grok is selected.
- Tests cover dispatch matrix + S3 staging + Decimal-safe chain persistence.
- No job exceeds **hard API-call cap**; timeouts stop chains (no runaway spend).
- User sees **pre-flight call count + cost estimate** before Create on multi-call modes.

---

## 2. Workflow matrix

### 2.1 Sourced workflows (human intent)

| # | Human intent | Source | UI label | `output_mode` (backend) |
|---|--------------|--------|----------|-------------------------|
| 1 | Restyle still | Still | Grok static image | `static` |
| 2 | Animate still | Still | Grok animated photo | `animated` |
| 3 | Restyle one-sheet | One-sheet | Grok static image | `static` |
| 4 | Animate one-sheet | One-sheet | Grok animated photo | `animated` |
| 5 | Extract film clip | Scene (+ trim) | Mezzanine clip | `short_video` |
| 6 | Reimagine scene clip | Scene (+ trim) | **Grok short remix** | `animated` |
| 7 | Reimagine + add time | Scene (+ trim) | **Grok extender** | `long_remix` |

Still/one-sheet tabs: rows 1–2 only; model locked to Grok. Scene tab: all four output modes.

### 2.2 Backend dispatch map (API truth — not shown verbatim in UI)

| `output_mode` | Source context | xAI calls (in order) |
|---------------|----------------|----------------------|
| `static` | still / onesheet | `POST /v1/images/edits` |
| `animated` | still / onesheet | `POST /v1/videos/generations` + `image` |
| `animated` | scene (+ trim) | `POST /v1/videos/edits` → [if output length > edit duration] `POST /v1/videos/extensions` × N |
| `short_video` | scene | On-platform FFmpeg extract |
| `long_remix` | scene (+ trim) | `POST /v1/videos/edits` → S3 stage → [if `gen_extend_sec` > 0] `POST /v1/videos/extensions` × N |

**Principle:** Short remix may use the extensions endpoint under the hood, but only to reach the user’s chosen **output length**. Extender exposes extension as an explicit second step with its own control.

### 2.3 Human UI copy (never mirror raw API verbs)

| UI element | Human copy | Do **not** say |
|------------|------------|----------------|
| `animated` + scene | **Grok short remix** — “Reimagine your trimmed scene with prompt + style.” | “Extend”, “extension”, “additive seconds” |
| `long_remix` + scene | **Grok extender** — “Reimagine your clip, then optionally add more seconds.” | “Long remix” (internal jargon) |
| Output length (short) | “Output length: Match trim · 6s · 8s · 10s” | “Target extend”, “gen_target_sec” |
| Add time (extender) | “Add after reimagine: 0 · 5 · 10 · 15 · …” | “Total length” (conflicts with short) |
| Status (short) | “Reimagining your clip…” / “Finishing your clip (8s)…” | “Extending +5s” |
| Status (extender) | “Reimagining…” → “Adding +10s more…” | “Remix styled — extending” |

### 2.4 Job fields

| Field | Used by | Meaning (human) | Default |
|-------|---------|-----------------|---------|
| `start_tc` / `end_tc` | Scene modes | Trim handles | Scene default slice |
| `gen_target_sec` | `animated` + scene | **Output length** (match trim = omit or sentinel `0`) | Match trim |
| `gen_target_sec` | `animated` + still | Animated photo duration 6–10 | 8 |
| `gen_extend_sec` | `long_remix` only | **Seconds to add after reimagine** | **0** |
| `gen_resolution` | `animated` (still) | 720p / 480p | 720p |
| `grok_chain` | Multi-step polls | `{phase, prompt, staged_edit_key, …}` | — |

**Match trim sentinel:** `gen_target_sec: null` or `0` → complete after edit pass; no extension calls.

---

## 3. API constraints (xAI)

| Endpoint | Duration | Notes |
|----------|----------|-------|
| `/videos/edits` | Inherits input (≤8.7s) | Primary “reimagine” step for both short + extender |
| `/videos/extensions` | **Added** seconds, 1–15/call | Extender step 2; short remix only when output length > edit duration |
| `/videos/generations` + image | Total 1–15s | Still/one-sheet animated only |
| `/images/edits` | — | Still/one-sheet static |

No single-call reimagine+extend.

**Pricing reference (xAI, 2026):** `grok-imagine-video` ≈ **$0.05 / output second**. A worst-case extender job (8.7s edit + 45s added across 4 extend calls) is on the order of **~$2–3** if every call bills full output length — well below $1,000, but runaway **call loops** (not user intent) are the real risk.

---

## 4. Multi-call reliability & cost guardrails

Both **Grok short remix** and **Grok extender** can require **1 + N** xAI video calls (1× edit, 0–4× extend). v1 must treat every chain as a **state machine persisted in Dynamo**, not ephemeral poll logic.

### 4.1 Hard caps (server-enforced before submit)

| Constant | Value | Rationale |
|----------|-------|-----------|
| `GROK_VIDEO_MAX_API_CALLS` | **5** | 1 edit + max 4 extend hops (15s each) |
| `GROK_EXTEND_MAX_PER_CALL` | **15** | xAI API limit |
| `GROK_EXTENDER_MAX_ADD_SEC` | **45** | UI slider cap (= 3 extend hops) |
| `GROK_SHORT_MAX_OUTPUT_SEC` | **10** | UI output-length cap |
| `GROK_EDIT_MAX_INPUT_SEC` | **8.7** | xAI edit cap |
| `GROK_MAX_PROMPT_SUBMITS` | **5** | Same as API calls — one external submit per hop |

**Pre-flight** (`plan_grok_video_chain()` in `grok_imagine.py`):

```text
planned_calls = 1  # edit always for scene video modes
if short and gen_target_sec > trim_sec: planned_calls += ceil((target - trim) / 15)
if extender and gen_extend_sec > 0:     planned_calls += ceil(gen_extend_sec / 15)
reject job if planned_calls > GROK_VIDEO_MAX_API_CALLS
```

Reject at `POST /fan/jobs` with **fail-friendly** copy (see §4.7) — never raw API codes or internal field names on the fan-facing path.

### 4.2 Persisted `grok_chain` schema

Stored on every `_save` before each new xAI submit:

| Field | Purpose |
|-------|---------|
| `phase` | `edit` \| `extend` \| `complete` |
| `api_calls_used` | Monotonic; increment on each **new** submit |
| `extend_hops_used` | Extend submits only |
| `last_request_id` | Current poll target — ignore stale poll results |
| `staged_edit_key` | S3 key after edit (resume extend without re-edit) |
| `prompt` | Frozen at job start |
| `edit_sec` | Duration after edit poll |
| `target_output_sec` | Short remix total (or null = match trim) |
| `extend_add_sec` | Extender additive target |
| `extend_added_sec` | Running sum after each extend poll |
| `current_sec` | Latest output duration (int, Decimal-safe) |

**Rules**

- Never submit a new xAI call unless `api_calls_used < GROK_VIDEO_MAX_API_CALLS`.
- Never submit extend if `extend_hops_used >= 4` or `extend_added_sec >= extend_add_sec`.
- Poll handler advances chain **only** when `request_id == last_request_id` and `status == done`.
- **No automatic re-submit** on API `failed` or timeout — job → `FAILED` with partial `api_calls_used` in message.
- Worker/Lambda restart: resume by reading `grok_chain` + polling `last_request_id`; if `staged_edit_key` set and `phase == extend`, **do not** re-run edit.

### 4.3 Timeouts (fail closed)

| Layer | Behavior |
|-------|----------|
| **Total job** | Existing `external_deadline_at` — extend `compute_external_timeout_sec()` to count short remix hops too (not only `long_remix`) |
| **Per-hop poll** | No new submit while previous hop still `pending` |
| **GC on timeout** | `fail_external_job_gc()` clears chain, sets `FAILED`, message includes `api_calls_used` — **no further submits** |
| **Client poll** | Studio keeps polling fan job status; no client-side retry of generation |

Formula update:

```text
hops = planned_calls from §4.1
timeout_sec = min(MAX_EXTERNAL_TIMEOUT_SEC,
                  ingest_base + hops * 600 + trim_sec * 2)
```

Ceiling **7200s** (2h) absolute; typical scene short ≈ 15–25 min window.

### 4.4 Runaway spend prevention

| Risk | Mitigation |
|------|------------|
| Infinite extend loop (bug) | `extend_added_sec` must increase after each successful extend poll; else `FAILED` |
| Duplicate submit on re-poll | `last_request_id` gate |
| Retry storm on 5xx | **Zero** auto-retry on submit; poll only |
| User spam | Existing `check_rate_limit()` per IP/hour |
| Accidental max settings | Pre-flight reject + UI shows planned calls **before** Create |
| Ops visibility | Log `fan_job_id`, `api_calls_used`, `last_request_id` per hop |

### 4.5 UI pre-flight (human, not API jargon)

Before Create on scene Grok modes, show inline estimate:

```text
Uses up to 2 Grok video steps · est. $0.20–0.50
```

Computed client-side from trim span + output length / add-seconds (same formula as server; server is authoritative). If over cap, disable Create and show why.

Status during chain:

- Short: `Reimagining… (step 1 of 2)` — never expose “extend” wording.
- Extender: `Reimagining… (step 1 of 3)` → `Adding more… (step 2 of 3)`.

### 4.6 Partial failure policy

| Outcome | User gets | Billing note |
|---------|-----------|--------------|
| Edit completes, extend times out | `FAILED` + message; optional ops recovery from `remix-edit.mp4` on S3 | User not charged for undeployed extends (xAI bills completed calls only) |
| Edit fails | `FAILED`; no extend attempted | Single call max |
| Mid-chain API `failed` | `FAILED` with xAI `error.code` | No chain continuation |

No “resume job” button in v1 — user creates a new job (prevents accidental double-spend).

### 4.7 Fail-friendly messaging (required)

All fan-facing rejections and terminal failures for Grok scene video modes use plain language. **No** `gen_extend_sec`, `planned_calls`, or xAI `error.code` strings in Studio status or `POST /fan/jobs` `detail`.

| Trigger | HTTP | User message (exact or template) |
|---------|------|----------------------------------|
| Planned API calls > 5 | 400 | **Your settings are too long for Grok Imagine — try shortening your duration.** |
| Trim > 8.7s (edit cap) | 400 | **Your clip trim is too long for Grok Imagine — shorten the trim to 8 seconds or less.** |
| `gen_extend_sec` > 45 | 400 | **Your settings are too long for Grok Imagine — try shortening your duration.** |
| Short output > 10s | 400 | **Your settings are too long for Grok Imagine — try shortening your duration.** |
| Pre-flight (UI) | — | Same copy inline above Create; button disabled |
| Total job timeout | — | **Grok Imagine took too long — try a shorter clip or simpler style.** (`api_calls_used` in logs only) |
| xAI `invalid_argument` | — | **Grok Imagine couldn't process this clip — try shortening your duration or simplifying your prompt.** |
| xAI `service_unavailable` | — | **Grok Imagine is busy — wait a moment and try again.** |

**Studio rule:** map server `detail` to `studio-status` as-is when it matches the table; otherwise fall back to the primary duration message.

**Server rule:** `plan_grok_video_chain()` and `jobs.py` validators return the **primary duration message** for any “too long / too many hops” class error.

---

## 5. Grok short remix orchestration (`animated` + scene)

### 5.1 State machine

```
QUEUED → mezzanine extract → presign input_video_url
  → EXTERNAL: /videos/edits (reimagine)
  → poll → stage remix-edit.mp4 to S3
  → if output length ≤ edit duration: COMPLETE
  → else: /videos/extensions × N until total ≈ gen_target_sec
  → COMPLETE
```

### 5.2 Output length logic

Let `edit_sec` = duration returned from edit poll (≈ trim span, ≤8.7).

| User picks | Backend behavior |
|------------|------------------|
| Match trim | Stop after edit; `gen_target_sec` unset/0 |
| 6s / 8s / 10s | If `gen_target_sec > edit_sec`, extend by `gen_target_sec - edit_sec` (chain if >15) |
| 6s / 8s / 10s when `gen_target_sec ≤ edit_sec` | Edit output only (API cannot shorten) — UI shows note if trim > chosen length |

---

## 6. Grok extender orchestration (`long_remix` + scene)

### 6.1 State machine

```
QUEUED → mezzanine extract → presign input_video_url
  → EXTERNAL: /videos/edits (reimagine)
  → poll → stage remix-edit.mp4 to S3
  → if gen_extend_sec == 0: COMPLETE (reimagine only)
  → else: /videos/extensions × N until added ≥ gen_extend_sec
  → COMPLETE
```

### 6.2 Staging (both short + extender)

After any edit poll:

1. Download xAI `video.url`
2. `put_object` → `fan/{fan_job_id}/remix-edit.mp4`
3. Presign for subsequent extension input
4. Store `staged_edit_key` on `grok_chain`

Never pass bare xAI temp URLs into a later extend call.

### 6.3 Status copy (extender)

| Phase | `item.message` |
|-------|----------------|
| Edit submitted | `Reimagining your clip…` |
| Edit done, extend=0 | `Your reimagined clip is ready.` |
| Extend submitted | `Adding +{n}s more ({done}/{target} added)…` |

Short remix uses “Reimagining…” / “Finishing your clip ({n}s)…” — never “Adding +Ns” unless extender mode.

---

## 7. Grok static image (still / one-sheet)

When `output_mode == "static"` and `gen_adapter == "grok_imagine"`:

- `POST /v1/images/edits` with presigned source + `build_prompt()`
- Poll + complete as `output_type: image`
- Skip worker PIL path

`_EXTERNAL_GEN_OUTPUT_MODES` includes `static` when `gen_adapter` is set.

---

## 8. Studio Advanced UI

### 8.1 Lane behavior

| Tab | Model | Output modes (human labels) |
|-----|-------|----------------------------|
| Still | Grok (locked) | Grok static image · Grok animated photo |
| One-sheet | Grok (locked) | Grok static image · Grok animated photo |
| Scene | Grok default | Mezzanine clip · Grok short remix · Grok extender · (Grok static/animated N/A) |

Rename `<option>` text only; keep `value="animated"` etc.

### 8.2 Controls

| Human mode | Controls |
|------------|----------|
| Grok static image | Aspect · Style · Prompt |
| Grok animated photo (still) | Aspect · Style · Prompt · Length 6/8/10 · Resolution |
| Mezzanine clip | Trim · Audio retain |
| Grok short remix | Trim · **Output length** (Match trim / 6 / 8 / 10) · Style · Prompt |
| Grok extender | Trim · **Add after reimagine** (0 / 5 / 10 / 15 / …) · Style · Prompt |

### 8.3 Hints

- Still static: “Grok restyles your image — prompt + style pack.”
- Still animated: “Grok animates your still — pick length and resolution.”
- **Grok short remix:** “Reimagine your trimmed scene from the film. Pick how long the new clip should be.”
- **Grok extender:** “Reimagine your trimmed scene, then add extra seconds if you want a longer version.”
- Mezzanine clip: “Original film audio/video extract — no AI.”

### 8.4 Validation

- Scene trim ≤ 8.7s for Grok video reimagine (warn + server clamp)
- Grok short / extender: always send `start_tc` / `end_tc`
- Extender: `gen_extend_sec` 0–45 (chain in ≤15s API chunks)

---

## 9. Backend file map

| Area | Files | Change |
|------|-------|--------|
| Image client | `grok_imagine.py` | Image edit submit + poll |
| Video dispatch | `grok_imagine.py`, `live_dispatch.py` | Short = edit-first; extender = edit + optional extend; S3 stage; chain caps |
| Chain planner | `grok_imagine.py`, `jobs.py` | `plan_grok_video_chain()` pre-flight reject |
| GC / timeout | `gc.py` | Short remix hop timeout; fail-closed chain clear |
| Job schema | `jobs.py`, `catalog_api.py` | `gen_extend_sec`; expanded `grok_chain` fields |
| Capabilities | `gen_adapter_capabilities.json` | Grok static output; duration bounds |
| Worker | `worker.py` | Skip PIL when external static |
| Hub | `studio.html`, `studio.js` | Human labels, dual controls, hints, pre-flight estimate |
| Tests | `test_grok_*`, `test_gen_live.py`, `test_gen_gc.py`, studio deep | Matrix + staging + cap reject + timeout fail-closed |

---

## 10. Out of scope (v1)

| Item | Track |
|------|-------|
| **Sourceless toggle** (prompt-only T2I / T2V) | **Sub-PR** `studio-advanced-sourceless` after v1 live |
| Reference-to-video | v2 |
| Multi-image edit (≤3 refs) | v2 |
| Files API `file_id` | v2 |
| Casual Quick redesign (3 defaults) | Superseded by Guided Remix — `2026-06-21-guided-remix-persona-roadmap-design.md` |
| Non-Grok still/one-sheet static | v2 |
| Blue prod deploy | HITL gate |

### Sub-PR sketch: sourceless

- Toggle “No source — prompt only” in Advanced
- `source_type: "prompt"`, no `asset_id`
- `static` → `/images/generations`; `animated` → `/videos/generations` prompt-only
- No change to v1 dispatch matrix above

---

## 11. Testing plan

| Test | Assert |
|------|--------|
| Short remix, match trim | `/videos/edits` only |
| Short remix, 8s, trim 3s | Edit → stage → extension total +5s |
| Extender, add 0 | Edit → stage → complete |
| Extender, add 10 | Edit → stage → one extension |
| Extender, add 25 | Edit → stage → 15+10 extensions |
| Still static Grok | `/images/edits`; not PIL |
| `grok_chain` serialize | No float Dynamo errors |
| Studio deep | Human labels; `gen_extend_sec` vs `gen_target_sec` payloads |
| Pre-flight reject | 6 planned calls → 400 + fail-friendly duration message |
| Fail-friendly copy | Assert `detail` contains “too long for Grok Imagine” for cap violations |
| Timeout mid-chain | `api_calls_used=2`, status `FAILED`, no 3rd submit |
| Stale poll | Wrong `request_id` does not advance `api_calls_used` |
| Resume | Lambda re-entry polls `last_request_id`; no duplicate edit |

---

## 12. Rollout

1. Backend dispatch + staging + tests
2. Studio Advanced UI (human copy) + `npm run build:hub`
3. `pwsh scripts/deploy-aws-green.ps1`
4. Live checklist: 7 sourced workflows
5. Sub-PR: sourceless toggle
6. Principal: pick 3 Casual defaults

---

## 13. Approaches considered

| Option | Why not |
|--------|---------|
| UI labels mirror API (“Extend”, “Edit”) | Principal: confusing; short ≠ extension |
| Short = raw extend on mezzanine (no edit) | Not “reimagine”; wrong human model |
| Single total-length knob for extender | Hides explicit “add more” step |
| Sourceless in v1 | Deferred to sub-PR per principal |
| Auto-retry failed xAI hops | Rejected — risk of spend multiplication |
| Unlimited extend chaining | Rejected — hard cap 5 API calls / 45s add |

---

*Review this spec and reply **approved** or list changes before implementation plan.*