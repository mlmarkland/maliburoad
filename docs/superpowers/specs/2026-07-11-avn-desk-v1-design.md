# Makato AVN Desk v1 — Greenfield Shell (Approach B)

**Date:** 2026-07-11  
**Status:** Design — Principal approved Approach B + user model C (one IA, role modes)  
**Amended:** 2026-07-12 — **AVN Desk is a Makato umbrella subsystem**, not a Malibu-only surface  
**Product:** **Makato** (umbrella / AI C-Suite)  
**Subsystem:** **AVN Desk** (UI for AVN perception plane)  
**Tenants:** multi-tenant by design (`malibu_road` = first stress-test dogfood; future: any A/V+N tenant)  
**Repos (v1 dogfood host):** Malibu green ops hosts the **shell temporarily**; **product ownership and IA belong to Makato/harness**. Elevate to Operator (`operator.marklandmakato.one`) as soon as contracts stabilize.  
**Related:**  
- Cardinal rules — `docs/CARDINAL-RULES.md`  
- AVN plane — `docs/superpowers/specs/2026-07-11-makato-agentic-perception-plane-design.md`  
- Identity plane — `docs/superpowers/specs/2026-07-11-identity-face-voice-plane-design.md`  
- Commercial auth backlog — `docs/superpowers/specs/2026-07-11-ops-commercial-auth-backlog.md`  
- Existing APIs — `/ops/catalog/avn/status`, `/presence`, voice-identity (tenant spoke until unified `/v1/avn/*`)  

**Not in v1:** Swarm-driven version briefs as a full product (rail stub only). Generative re-cuts. Real ECAPA. Galaxy edge pipeline (contract only). Marketing Scorecard redesign.

---

## 0. Intent

Ship a **state-of-the-art Makato AVN dashboard** (umbrella product surface) where:

1. The **agent swarm** self-improves from full **AVN** (audio + visual + narrative) across tenants — not voice bank alone.  
2. The **human** (Studio or Operator mode) inspects, corrects, and approves — principal directs; agents dogfood (**96% → 99% agentic**).  
3. **Malibu Road** is the hard dogfood tenant, **not** the product name or ownership boundary.  
4. Go-forward AVN **replaces the NLE**, not sits beside it.  
5. Value: cardinal rules (NLE beat, re-version any movie, agency %, NLE replacement).

**Forbidden language:** “Malibu AVN Dashboard,” “Film Ops is the product,” “swarm uses the voice bank” as sole doctrine.  
**Correct language:** “Makato AVN Desk · tenant = malibu_road (dogfood).” Swarm uses **A+V+N**.

**Forbidden outcome:** Another tab bolted onto Fan Catalog with more raw JSON and token paste as the hero UX.

---

## 1. Users and role modes (model C)

One information architecture. Role changes **capability and default density**, not a second app.

| Mode | Audience | Default home | Can | Cannot (v1 default) |
|------|----------|--------------|-----|---------------------|
| **Studio** | Producer / cut-room HITL | Reel + Presence | View FilmHealth, scene presence, correct face/voice tags, search reel | Secrets UI, S3 paths, force job run as primary CTA, schema dumps |
| **Operator** | Makato ENG / agent desk | Health + Missions | All Studio + swarm controls, break-glass token interim, mission detail | Still no “legacy catalog” as home |

**Mode persistence:** `localStorage` key `makato_avn_desk_mode` = `studio` | `operator`.  
**Default:** `studio` for commercial dogfood; Operator toggle always visible for ENG.

**Auth (v1 interim vs target):**

| Phase | Studio | Operator |
|-------|--------|----------|
| **v1 ship** | Same session token as today (hidden behind “Session” if missing); no raw token field on first paint if session valid | Token + break-glass allowed |
| **Follow-on** | Commercial session (auth backlog) | Same IdP + role claim |

---

## 2. Information architecture

### 2.1 Primary surface

| Item | Decision |
|------|----------|
| **Product home (target)** | Makato Operator — `operator.marklandmakato.one` AVN Desk route (multi-tenant) |
| **Dogfood host (v1)** | `https://ops.montgomerymarkland.com/avn.html` — temporary spoke host only |
| **Nav label** | **AVN Desk** (Makato), never “Malibu Desk” |
| **Tenant chrome** | Visible tenant id/context (`malibu_road` now; switcher later) |
| **Default home (dogfood host)** | Ops root links to AVN Desk (not catalog) |
| **Legacy (tenant)** | `catalog.html` → **Legacy catalog** (Malibu marketing ops only) |
| **Scene Scout** | Folded into Desk **Reel**; `film-intel.html` → `#reel` after M3 |

**Elevation rule:** Any contract invented on the Malibu host (`FilmHealth`, `ScenePresence`, pane IA) is a **Makato product contract** and must land in harness docs/API; Malibu remains a tenant adapter.

### 2.2 Panes (max six — no more modes)

```
┌─────────────────────────────────────────────────────────────┐
│ Makato AVN · Malibu Road          [Studio ▾]  [Session]     │
├──────────────┬──────────────────────────────────────────────┤
│ REEL         │  Viewport (playhead) + scene list / search     │
│ PRESENCE     │  Face · Voice · Both for selected scene        │
│ IDENTITY     │  Swarm banks summary (not job terminal)        │
│ HEALTH       │  FilmHealth strip (bind, enroll, enrich)       │
│ MISSIONS     │  Swarm activity / last outcomes                │
│ VERSIONS     │  Rail stub — “Version briefs: later”           │
└──────────────┴──────────────────────────────────────────────┘
```

| Pane | Studio | Operator | Primary data |
|------|--------|----------|--------------|
| **Reel** | Full | Full | Scenes from catalog; search (fractalizer retrieve optional); playhead |
| **Presence** | View + correct | View + correct | `ScenePresence` |
| **Identity** | Read-only summary | Read + “request swarm refresh” | `IdentityBankSummary` |
| **Health** | Read-only | Read + refresh | `FilmHealth` |
| **Missions** | Status one-liner | Detail + triggers | Job status / agent-curation summary (humanized) |
| **Versions** | Stub copy only | Stub + link to future plan | Empty rail |

**Explicit non-panes in v1:** Assets stills/onesheets, Hero SEO queue, Enrichment queue as separate product, Character ref factory, Integrations, Scorecard (stays on `index.html` as Marketing plane).

### 2.3 Global chrome

- **Working on it** — keep `ops-busy.js` (already global).  
- **No raw `<pre>` JSON** on Studio paths; Operator may expand “Technical detail” disclosure.  
- **Copy rule:** Full AVN doctrine (audio + visual + narrative). Never “voice bank only.” Humans inspect/correct; not primary operators.

---

## 3. Data contracts (machine + UI)

All product fields: **no `s3://` paths**, no secret material, no ENG filenames as labels.

### 3.1 `FilmHealth` (exists ≈ `/ops/catalog/avn/status`)

| Field | Type | UI label |
|-------|------|----------|
| `bind_rate_pct` | number | Speaker bind |
| `speakers_bound` / `speakers_total` | int | Speakers |
| `speakers_enrolled` | int | Voice bank enrolls |
| `voice_job_status` | string | Last voice mission |
| `voice_job_at` | ISO time | When |
| `last_enrich.scenes_tagged` / `coverage` | | Last scene enrich |
| `swarm` | string | Fixed doctrine sentence |
| `example_scene` | `ScenePresence` | Optional showcase |

**Stable route:** `GET /ops/catalog/avn/status` (keep). Alias optional: `GET /ops/avn/health`.

### 3.2 `ScenePresence` (exists ≈ `/ops/catalog/avn/presence`)

| Field | Type | UI |
|-------|------|-----|
| `scene_id` | string | |
| `face[]` | names | Purple chip “face” |
| `voice[]` | names | Teal chip “voice” |
| `both[]` | names | Gold chip “both” |
| `summary` | string | e.g. `Dorothy face | Raymond voice` |
| `has_face` / `has_voice` | bool | |

**Routes:** batch + single (keep).  
**Correction (v1 minimal):** `POST /ops/catalog/avn/presence/{scene_id}/correct`  

```json
{
  "character": "Raymond Forrester",
  "set_modalities": ["voice"],
  "note": "optional human note"
}
```

Writes into catalog `metadata.character_evidence` (or HITL queue if write path unsafe). **If write path not ready in same PR, ship Desk read-only Presence and track correct as PR-2.**

### 3.3 `IdentityBankSummary`

Derived from voice bank + bindings (subset of status + enroll list without clip S3):

| Field | UI |
|-------|-----|
| `enroll_count` | Enrolled speakers |
| `characters[]` | `{ id, display_name, has_voice_enroll, has_face_evidence }` |
| `self_check_ok` | bool |

**Route:** `GET /ops/catalog/avn/identity` (new thin wrapper) **or** embed in status for v1 to reduce surface.

### 3.4 `MissionSummary` (Operator)

Humanized last swarm actions:

| Field | Example |
|-------|---------|
| `title` | Voice identity enroll |
| `status` | COMPLETED |
| `outcome` | 6 speakers enrolled, self-check passed |
| `at` | ISO time |

No raw job JSON in Studio. Operator disclosure optional.

---

## 4. Component architecture

```
ops/avn.html                 # shell + panes
ops/js/avn-desk.js           # IA, mode, routing hash #reel|#presence|...
ops/js/avn-presence.js       # chips + correct UI
ops/js/avn-health.js         # FilmHealth card
ops/js/ops-busy.js           # existing
ops/css/ops.css              # + avn-desk layout tokens
services/api/app/ops/avn_desk.py   # contracts (existing + identity summary)
services/api/app/ops/avn_voice.py  # routes
```

**Reuse:** viewport video pattern from `viewport.js` (import or thin copy into desk).  
**Do not:** grow `catalog.js` further; freeze catalog as legacy.

**Harness:** Optional later mirror of FilmHealth on Operator `avn_status` tool (already partial) — out of critical path for desk HTML ship.

---

## 5. Kill list / demote list

| Item | Action |
|------|--------|
| Fan Catalog as product name | Dead — already Film Ops; becomes Legacy |
| Token card as first hero card | Demote: only if unsigned |
| Raw voice job JSON panel | Operator disclosure only |
| Hero SEO / seo_published in AVN Desk | Legacy only |
| Assets stills/onesheets tabs | Legacy only |
| Enrichment queue as separate mode | Legacy; presence correct is the AVN path |
| Integrations tab | Legacy |
| Scene Scout as separate nav product | Merge into Reel; redirect after cutover |
| “Catalog manifest” version metrics as AVN home | Legacy |
| Version briefs full UX | **Out of v1** — Versions rail stub only |

---

## 6. Migration plan

| Wave | Deliverable | Done when |
|------|-------------|-----------|
| **M0** | Spec approved (this doc) | Principal ACK |
| **M1** | `avn.html` shell + mode toggle + Health + Presence for selected scene + Reel list (catalog scenes) | Hard refresh shows desk; scene-054 chips correct |
| **M2** | Identity + Missions humanized; nav default → AVN Desk; Legacy link | No need for catalog to see presence |
| **M3** | Scene Scout redirect; film-intel deprecated | Single search entry on Reel |
| **M4** | Presence correct API + Studio HITL | Correction without NLE |
| **M5** | Auth backlog (session) | No token paste for Studio |

**Rollback:** `catalog.html` remains deployable; feature flag `AVN_DESK_DEFAULT=1` on ops build optional.

---

## 7. Success criteria (v1)

1. Principal can open **AVN Desk**, switch Studio/Operator, and see **Dorothy face | Raymond voice** on scene-054 **without** opening Legacy catalog or raw JSON.  
2. FilmHealth shows bind %, enrolls, last mission, last enrich — **no S3 URIs**.  
3. Studio mode has **no** primary “Run voice identity” CTA (Operator may).  
4. Cardinal copy present once: swarm uses audio + visual + narrative to self-improve.  
5. New ENG feature request that only adds a 7th catalog tab is **rejected** unless it maps to a pane.  
6. Version pane visible as stub — no fake completeness.

**Beat-NLE test:** Selecting a scene and *reading* who is face vs voice is faster than scrubbing audio in an NLE for the same question. (Correction still may be slower than NLE until M4 + swarm quality; read path must already win.)

---

## 8. Error handling and busy

- All network actions use global **Working on it** bar.  
- Missing auth: Studio shows single “Sign in required” — not a wall of dead buttons.  
- Presence missing: chips empty + “No face/voice tags yet” — not error red unless request failed.  
- API 503 token not configured: Operator-visible; Studio soft message.

---

## 9. Testing

| Layer | Tests |
|-------|-------|
| API | Extend `test_avn_desk.py` for identity summary shape; presence contract |
| UI | Manual dogfood script: open avn.html, mode switch, scene-054, health refresh |
| Regression | Legacy catalog still loads; no broken nav on scorecard/hitl |

---

## 10. PR plan (implementation — after plan skill)

| PR | Scope |
|----|--------|
| **PR-AVN-DESK-1** | Shell `avn.html` + Health + Reel + Presence read + mode toggle + nav |
| **PR-AVN-DESK-2** | Identity + Missions humanize; default home; Legacy demote |
| **PR-AVN-DESK-3** | Scene Scout fold/redirect |
| **PR-AVN-DESK-4** | Presence correct + HITL write |
| **PR-AVN-AUTH** | Commercial session (separate backlog) |

---

## 11. Out of scope (explicit)

- Generative version briefs / cut lists (cardinal rule 2 **later**)  
- SageMaker / real ECAPA  
- Galaxy automatic edge ingest  
- Full Operator.marklandmakato.one UI rewrite  
- Deleting catalog code in M1  

---

## 12. Open decisions (resolved for v1)

| Decision | Resolution |
|----------|------------|
| Approach | **B** greenfield shell |
| Users | **C** one IA, Studio \| Operator |
| Version briefs next? | **No** — rail stub only |
| Where to build | Malibu ops green first; contracts shared with harness tools |

---

## 13. Self-review checklist

- [x] No TBD placeholders for critical path  
- [x] Consistent with cardinal rules and AVN plane  
- [x] Scope = desk shell + contracts + migration; not full re-version product  
- [x] Ambiguity on presence write: deferred to M4 if needed so M1 ships read path  
- [x] Kill list explicit  
