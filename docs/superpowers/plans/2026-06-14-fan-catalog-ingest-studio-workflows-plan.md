# Fan Catalog Ingest + Dual Studio Workflows — Implementation Plan (PR-11)

**Design:** `docs/superpowers/specs/2026-06-14-fan-catalog-ingest-studio-workflows-design.md`  
**Status:** Approved 2026-06-14 — locked decisions in spec §Locked decisions

---

## Canonical roadmap snapshot

| Phase | PRs |
|-------|-----|
| Done | PR-1–4, PR-9, PR-10 |
| **Next** | **PR-11** (mezzanine-first fan catalog + studio UX) |
| Planned | PR-11a–11h, PR-10d, PR-10f |
| Deferred end | PR-5 (caption lane), PR-stub-account |

---

## Task DAG

```
PR-11a (mezzanine 1080p24 HLS ingest + catalog schema)
  └─► PR-11b (aggressive scene detect + stills/onesheets ingest)
        └─► PR-11c (catalog API + presets + audio_mode retain_if_supported)
              ├─► PR-11d (studio Quick/Custom + output modes)
              ├─► PR-11e (thumbs + timeline slice UI)
              ├─► PR-11f (ops/catalog.html — pins, metadata, integrations BYOK)
              └─► PR-11g (Decoder UX — 60s + checklist + cookie + toast)
                    └─► PR-11h (gen adapters: grok_imagine + 5 + webhooks)
                          └─► PR-10d (FFmpeg extract worker on mezzanine)
```

---

## PR-11a — Mezzanine ingest

**Source rules:** 1080p · 24 fps · HLS (`fan/film/mezzanine/`). No 2K/4K until later rung add.

**Files:**
- `scripts/ingest-fan-catalog.ps1` — images + mezzanine trigger
- `scripts/build-mezzanine.ps1` — FFmpeg HLS encode (local or Fargate)
- `services/api/data/fan-catalog.schema.json`
- `fan-ingest/README.md`

**No pre-slice MP4s** — scenes are timecode-only.

---

## PR-11b — Aggressive scene detect

- PySceneDetect low threshold on mezzanine
- Draft `fan/film/scenes.json` — full film coverage over time
- Ops trims false positives in catalog UI

---

## PR-11c — Catalog API

**Endpoints:** `GET /fan/catalog`, `/fan/presets`, `/fan/assets`, `POST /fan/jobs`

**Job fields:** `preset_id` | custom workflow · `output_mode` · `audio_mode: retain_if_supported|generate` · `gen_adapter`

---

## PR-11d — Studio UI

- Quick: 3 lanes + Random + style pack + output mode
- Custom: tabs + gallery (9/page) + carousel mobile
- Quick scene dropdown: **7 non-spoiler only**
- Audio checkbox: **Retain Original Audio if Supported**

---

## PR-11f — Ops catalog + BYOK

- `ops/catalog.html` — pins, spoiler, metadata (characters, cast, director, decode_blurb, timecodes)
- **Integrations** tab — API keys for 6 gen adapters
- `scripts/sync-gen-secrets.ps1`

---

## PR-11g — Decoder

- `decode.html` — checklist, 60s dwell, theory-wall IO, unlock button
- Cookie `maliburoad_decoder=1` + localStorage
- Studio toast: **Spoilers Unlocked!**

---

## PR-11h — Gen adapters

| Adapter | Webhook | Audio retain |
|---------|---------|--------------|
| grok_imagine | `/gen/webhook/grok_imagine` | matrix TBD |
| runway | `/gen/webhook/runway` | partial |
| luma | `/gen/webhook/luma` | partial |
| kling | `/gen/webhook/kling` | partial |
| pika | `/gen/webhook/pika` | partial |
| midjourney | `/gen/webhook/midjourney` | no |

`gen_adapter_capabilities.json` drives UI + routing fallback chain.

**Offload:** gen/remix async; FFmpeg extract stays on AWS.

**FPS:** normalize adapter output; optional 30/60 upsample on derived export.

---

## Verification

- [ ] Mezzanine 1080p24 HLS in S3; ffprobe confirms
- [ ] Aggressive detect produces draft scenes; ops can trim
- [ ] Quick Create uses earliest `created_at` default per lane
- [ ] Random resolves and logs real asset id
- [ ] Decoder cookie persists across browser restart
- [ ] Spoiler scenes excluded from Quick preset dropdown
- [ ] `retain_if_supported` disables gracefully when adapter cannot retain
- [ ] Grok Imagine webhook completes job → watermarked fan-derived

---

## Deferred (roadmap end)

- **PR-5** — AI caption translation lane
- **PR-stub-account** — optional accounts linking decoder + jobs
- **2K/4K mezzanine rungs** — when cool