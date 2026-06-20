# OPS Publishable HITL — Design Spec

| Field | Value |
|-------|-------|
| **Date** | 2026-06-20 |
| **Status** | Approved — principal directives incorporated |
| **Owner** | Montgomery Markland |
| **Parent** | `2026-06-14-genai-hitl-placement-design.md` |
| **Branch** | `pr-11-fan-catalog-design` |
| **Account** | Green `371397508650` |

---

## 1. Executive summary

**Goal:** One OPS **Approve & Push** suite where **Malibu Road Ops Team** (`malibu_ops_team`, display: *Malibu Road Ops Team*) can:

1. **Create** team remixes and push them with per-platform copy + **rich media** (audiovisual first, text second).
2. **Browse** fan-made outputs via a **full media viewport** (image/video, audio, scrub timeline), **staff-pick** items, add official captions, and push from brand channels (@MalibuRoadLive, Telegram, SES).

**Fan lane (dual):**

- **Casual:** unchanged — Studio presets, platform gen, share from device (no added complexity).
- **Power users:** optional **BYOK** generative AI keys for more control and to **offload compute/API cost** to users who bring their own adapters (extends existing ops BYOK pattern to fan Advanced path only).

**Long-term:** OPS becomes **agentic** — **AIiTL** generates pushes from both lanes; human HITL evolves to **Thin HITL** (review, correct, retrain agents) rather than hand-compose every post.

**Current gap:** Placement posts text only; fan/team assets not attached. Channel auth (OAuth 1.0 X, SES, Telegram) is live on green.

---

## 2. Locked principles

| # | Principle | Implication |
|---|-----------|-------------|
| **0** | Malibu Road owns film content and remixes; no legal/rights queue in OPS | No rights review before push |
| **1** | **Both** fan self-serve share **and** OPS official amplification | Two lanes, one compose/push workflow |
| **2** | No content moderation queue in Studio or OPS; target platforms moderate | OPS = compose + HITL gate, not taste review |
| **2b** | **Exception:** pipeline integrity — hostile injection of non–Malibu Road content | Integrity guards only (§8); not a moderation queue |
| **3** | **Staff pick** — fan work does not auto-enter HITL | Ops **features** fan jobs into a bundle |
| **4** | **Operator must see fan output** before push consideration | OPS **media viewport**: preview image/video, **audio playback**, **scrub timeline** for clips |
| **5** | **Audiovisual first, text second** | All placement paths prefer embedded/inline media; link-only when platform forces it |
| **6** | **Adapter schema parallelism** | OPS GUI and future agentic compose mirror target adapter fields (X 280 + media, TG photo/video, email enriched + basic) |
| **7** | **Attribution** | `via a fan` (ops toggle, default on for fan_curated) → fan handle when known → `Fan Generated` fallback |
| **8** | **HITL required** for official channels until campaign mode explicitly enabled | No autonomous brand publish |

**Thin HITL (long-term):** Agents draft bundles from team + fan lanes; operators approve, edit, or reject; corrections feed agent retraining. Full hand-compose remains available.

---

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│  FAN LANE (self-serve)                                                   │
│  Studio Quick → platform gen (casual, zero BYOK UI)                      │
│  Studio Advanced → optional fan BYOK keys → heavier gen / control        │
│  Share sheet → device intents (X, WA, TG, …) + fan_events                │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ staff_pick only (integrity-passing)
┌───────────────────────────────▼─────────────────────────────────────────┐
│  OPS LANE (HITL official)                                                  │
│  Fan gallery + Media viewport (audio, timeline scrub)                      │
│  Team ingest (v1: manual asset attach; v2: creative jobs)                │
│  Compose: adapter-parallel fields (per-channel schema)                     │
│  Approve & Push → media-aware X / Telegram / SES (enriched + basic)        │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ future
┌───────────────────────────────▼─────────────────────────────────────────┐
│  AGENTIC OPS (AIiTL)                                                       │
│  Scout/Craft agents propose bundles → Thin HITL review → Place             │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Data model

### 4.1 Placement bundle (extend `maliburoad-placement-bundles`)

```json
{
  "bundle_id": "uuid",
  "status": "draft | pending_review | committed | placed | rejected",
  "provenance": "team | fan_curated | swarm | agent_draft",
  "actor_cohort": "malibu_ops_team",

  "source_ref": {
    "fan_job_id": "optional",
    "creative_job_id": "optional",
    "swarm_hook_id": "optional",
    "agent_mission_id": "optional"
  },

  "assets": [{
    "asset_id": "uuid",
    "kind": "image | video",
    "s3_bucket": "maliburoad-fan-derived-…",
    "s3_key": "fan/…",
    "mime": "image/png | video/mp4",
    "aspect": "1:1 | 9:16 | 16:9",
    "duration_sec": 0,
    "has_audio": true,
    "preview_url": "presigned",
    "share_url": "https://www.montgomerymarkland.com/s/{share_id}",
    "poster_url": "optional for video"
  }],

  "attribution": {
    "display_enabled": true,
    "display": "via a fan",
    "label": "Fan Generated",
    "fan_handle": null,
    "fan_handle_source": null
  },

  "channel_payloads": {
    "x": { "text": "…", "media_asset_id": "…" },
    "telegram": { "text": "…", "media_asset_id": "…", "parse_mode": null },
    "email": {
      "subject": "…",
      "body_text": "…",
      "body_html": "…",
      "format": "enriched | basic"
    }
  },

  "social_channels": ["x"],
  "private_channels": ["telegram", "email"],
  "placement_results": {},
  "placed_at": null
}
```

Legacy `captions` map migrates into `channel_payloads` (v1 accepts both).

### 4.2 Adapter schema parallelism (OPS + agents)

OPS compose UI and AIiTL draft output use **the same shape** as adapter inputs:

| Channel | OPS fields shown | Validation |
|---------|------------------|------------|
| **X** | text (280 counter), media picker | Truncate/warn over limit |
| **Telegram** | text, media, optional parse_mode | Long text OK |
| **Email** | subject, body_text, body_html (enriched), body_text-only (basic) | Both stored; send uses selected format per recipient preference hook (v1: ops picks default enriched; SES multipart both) |

Agents generate `channel_payloads` directly — operators edit the same fields Thin HITL.

### 4.3 Attribution phases

| Phase | Behavior |
|-------|----------|
| **v1** | Toggle `via a fan` (default on for `fan_curated`); metadata `Fan Generated` |
| **v2** | Resolve `fan_handle` from `fan_share_click` events (`fan_job_id` + `channel`) |
| **v3** | On-site fan account + optional OAuth callback for handle |

### 4.4 Fan BYOK (power users)

| Surface | Behavior |
|---------|----------|
| **Quick Create** | No BYOK UI; platform adapter chain only |
| **Advanced** | Optional “Use my API key” per supported adapter (Grok, Kling, …) — keys in browser local vault or `POST /fan/integrations` (scoped, encrypted, fan-owned) |
| **Cost** | Fan-initiated gen billed to fan key when set; platform gen when not |
| **OPS** | Staff-pick gallery **unchanged** — shows output regardless of who paid for gen |

Reuse patterns from ops catalog BYOK (`app/gen/adapters.py`, integrations tab); fan path is a **subset** with stricter scope and no ops secrets exposure.

---

## 5. OPS UI (`ops.montgomerymarkland.com/hitl.html`)

### 5.1 Sections

| Section | v1 | Later |
|---------|-----|-------|
| **Adapter status** | Exists | — |
| **Pending bundles** | + provenance, thumb | Agent draft badge |
| **Media viewport** | **Required:** image/video, **audio**, **timeline scrub** for clips | Waveform optional |
| **Channel compose** | Adapter-parallel fields (§4.2) | Agent-suggested diffs |
| **Fan gallery** | Staff pick, last 30 days paginated | Search, filters |
| **Team create** | Manual asset attach (D1-C) | Creative job remix |
| **Attribution block** | Toggle `via a fan` | Handle preview |
| **Results / Retry** | Per-channel errors | Platform URLs |

### 5.2 Staff-pick flow

1. Fan gallery → operator reviews output in **media viewport** (full A/V).
2. **Feature for push** → `POST /place/bundles/from-fan-job`.
3. Edit adapter-parallel payloads → **Approve & Push**.

---

## 6. API surface

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/ops/fan-jobs` | Gallery: complete jobs, integrity-passing, pagination (30d default) |
| `GET` | `/ops/fan-jobs/{id}/preview` | Presigned media + metadata for viewport |
| `POST` | `/place/bundles/from-fan-job` | Staff pick → bundle |
| `POST` | `/place/bundles/from-asset` | Team manual attach (v1) |
| `POST` | `/place/bundles/from-creative-job` | Team remix (v2) |
| `PATCH` | `/place/bundles/{id}` | `assets`, `channel_payloads`, `attribution` |
| `POST` | `/place/bundles/{id}/approve` | Media-aware place |
| `POST` | `/fan/events` | `fan_share_click` must include `fan_job_id` |
| `POST` | `/fan/integrations` | Fan BYOK store (phase B fan lane) |

---

## 7. Placement adapters (media-aware, rich content)

| Adapter | Rich behavior | Fallback |
|---------|---------------|----------|
| **X** | Media upload + tweet | Text + `share_url` if upload fails |
| **Telegram** | sendPhoto / sendVideo + caption | Text + link |
| **Email** | **Multipart:** `text/plain` (basic) + `text/html` (enriched with embedded/linked media, share page OG) | Recipient client chooses rendering; both parts always sent when enriched selected |

**Principle:** Never text-only if asset exists and channel supports media.

---

## 8. Pipeline integrity (not moderation)

| Guard | Mechanism |
|-------|-----------|
| No arbitrary fan file upload (v1) | Catalog/mezzanine sources only |
| Source allowlist | Template + scene ref validation |
| Output provenance | Gallery lists only worker-complete `fan-derived` keys |
| Text bounds | `validate_user_text`; block external asset injection in overlays |
| Placement gate | Adapter `s3_key` must match bundle `source_ref` |
| Fan BYOK | Same output path — integrity rules unchanged |

---

## 9. Thin HITL + AIiTL (long-term, out of v1 scope)

| Stage | Actor | Action |
|-------|-------|--------|
| Draft | Craft/Placement agents | Propose `channel_payloads` + assets from team/fan lanes |
| Review | Operator | Viewport preview, edit, approve, reject |
| Learn | Agent plane | Rejection reason + edits → training signal |
| Place | Adapters | Same as today |

Swarm Phase 1 text bundles migrate in **Phase C** (D5).

---

## 10. Decisions (locked)

| ID | Decision |
|----|----------|
| **D1** | **C** — Team v1: manual asset attach; creative jobs v2 |
| **D2** | Attribution toggle; default **on** for `fan_curated` |
| **D3** | Fan gallery: last **30 days**, paginated |
| **D4** | Email: **both** enriched HTML + basic plain; multipart send |
| **D5** | Swarm schema migration: **Phase C** |
| **D6** | API `malibu_ops_team`; display *Malibu Road Ops Team* |

---

## 11. Out of scope (v1)

- Fan on-site accounts
- Auto-queue fan jobs to HITL
- Content moderation UI
- Instagram / TikTok adapters
- Full agentic Thin HITL (spec only §9)
- Campaign mode without explicit gate

---

## 12. References

- `2026-06-14-genai-hitl-placement-design.md`
- `2026-06-14-fan-generative-share-design.md`
- `2026-06-14-fan-catalog-ingest-studio-workflows-design.md`
- `2026-06-18-agentic-swarm-malibu-phase1.md`
- Plan: `docs/superpowers/plans/2026-06-20-ops-publishable-hitl-pr.md`