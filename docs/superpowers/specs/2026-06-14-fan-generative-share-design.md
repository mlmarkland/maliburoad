# Fan Generative Share Studio — Design Spec (Future PR)

| Field | Value |
|-------|-------|
| **Date** | 2026-06-14 |
| **Status** | Draft — queued after staff HITL lane (PR-3+) |
| **PR ID** | PR-10 (Fan Studio) |
| **Owner** | Montgomery Markland |
| **Surfaces** | `www.montgomerymarkland.com/studio` · mobile Web Share |
| **Plan** | `docs/superpowers/plans/2026-06-14-fan-generative-share-plan.md` |

---

## 1. Objective

Let **end users** (fans, viewers) create **generative AI variations** of approved Malibu Road images and video clips — including scene-level cuts from the full film — then **share** outputs to social networks, chat apps, and SMS **from their own accounts**.

This is a **consumer-facing** lane, separate from the staff **HITL swarm** (`ops.montgomerymarkland.com`). Staff bundles require principal approval; fan shares are **self-serve** within pre-approved guardrails.

---

## 2. Product principles

| Principle | Rule |
|-----------|------|
| **Rights-safe** | Only licensor-approved asset catalog; no raw feature download |
| **Clip-bounded** | Max 60s fan clip; full-movie access = scene picker + timestamps, not file export |
| **Branded output** | Watermark + `montgomerymarkland.com` UTM on every export |
| **No deepfake faces** | Face-swap / synthetic presenter blocked for fans |
| **Rate-limited** | Per-IP + per-device quotas; abuse → Turnstile |
| **Moderation** | Automated NSFW/policy filter on outputs; blocklist hooks |

---

## 3. User journey

```
Hub / Studio (/studio)
  → Pick template (noir poster, meme card, scene clip, quote card)
  → Pick source (onesheet, still, trailer moment, licensed scene)
  → Choose style (psychedelic, neo-noir, meme, subtitled)
  → GenAI job (async) → preview
  → Share sheet (Web Share API + channel deep links)
      ├─ X / Instagram / TikTok / Facebook (intent URLs + copy)
      ├─ WhatsApp / Telegram / iMessage (share text + media link)
      └─ SMS (sms: URI + short link via maliburoad.film/s/{id})
```

---

## 4. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  PUBLIC STUDIO (hub /studio)                                     │
│  Turnstile · rate limit · template picker                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ POST /fan/jobs
┌────────────────────────────▼────────────────────────────────────┐
│  FAN CREATIVE PLANE (API + workers)                                │
│  S3 maliburoad-fan-source (read-only catalog mirrors)              │
│  S3 maliburoad-fan-derived (TTL 7d, watermarked)                   │
│  DynamoDB maliburoad-fan-jobs                                      │
│  Bedrock / FFmpeg workers (scene clip, style transfer, captions)   │
└────────────────────────────┬────────────────────────────────────┘
                             │ presigned GET (short-lived)
┌────────────────────────────▼────────────────────────────────────┐
│  SHARE PLANE                                                       │
│  GET /fan/share/{id} → OG page + Web Share metadata                │
│  Short links maliburoad.film/s/{slug} → derived asset              │
│  Event log: fan_share_* → scorecard secondary track                │
└───────────────────────────────────────────────────────────────────┘
```

**Full-movie constraint:** Scene index in `fan/scenes.json` (timecode in, timecode out, rating, spoiler tier). User selects scene → worker extracts subclip from encrypted mezzanine in `maliburoad-creatives-source/film/mezzanine/` — never exposes master file.

---

## 5. Transform catalog (fan-safe)

| Template | Input | Output | Max duration |
|----------|-------|--------|--------------|
| `poster_style` | Onesheet | Styled 1:1 / 9:16 image | — |
| `meme_card` | Still + user hook text | Branded meme PNG | — |
| `scene_clip` | Licensed scene | 15–60s MP4 + optional captions | 60s |
| `quote_card` | Dialogue line + still | OG image | — |
| `trailer_recut` | Trailer segment | 15s vertical cut | 15s |

Blocked for fans: `hub_hero`, unreleased BTS, director-only assets, face synthesis.

---

## 6. Share channels

| Channel | Mechanism | Notes |
|---------|-----------|-------|
| **Web Share API** | `navigator.share({ files, text, url })` | Primary on mobile |
| **X** | Intent URL `https://twitter.com/intent/tweet?text=&url=` | User posts from their account |
| **Facebook** | Sharer URL | Link preview from `/s/{id}` OG |
| **WhatsApp** | `https://wa.me/?text=` | Media via short link |
| **Telegram** | `https://t.me/share/url` | Same |
| **SMS** | `sms:?body=` + short link | No server-side SMS send |
| **Instagram / TikTok** | Download + native app handoff | No direct API (user-owned post) |
| **Copy link** | Clipboard | Fallback desktop |

**Important:** Fan lane does **not** use staff placement adapters (X API, SES bulk). Users publish from their devices.

---

## 7. API (planned)

| Endpoint | Purpose |
|----------|---------|
| `GET /fan/templates` | List allowed templates + styles |
| `GET /fan/scenes` | Scene picker metadata (spoiler-gated) |
| `POST /fan/jobs` | Enqueue fan transform (rate-limited) |
| `GET /fan/jobs/{id}` | Poll status + preview URL |
| `GET /fan/share/{id}` | Public share landing + OG tags |
| `POST /fan/events` | `fan_share_click`, `fan_job_complete` |

---

## 8. Legal & policy

- Terms: user grants non-exclusive promo license to studio output; film © retained
- DMCA / takedown contact in footer
- China/IR/Venezuela/NK ban messaging consistent with film marketing
- COPPA: no account required; no PII collection beyond analytics events

---

## 9. PR plan (DAG)

| PR | Scope |
|----|-------|
| **PR-10a** | Design + scene index + hub `/studio` shell |
| **PR-10b** | Fan jobs API + S3 fan-derived + watermark Lambda |
| **PR-10c** | Image templates (poster, meme, quote) |
| **PR-10d** | Scene clip worker (FFmpeg + mezzanine) |
| **PR-10e** | Share sheet UI + short links + OG pages |
| **PR-10f** | Turnstile + rate limits + moderation filter |

**Exit criteria:** User creates meme from onesheet → shares to WhatsApp via Web Share → `fan_share_click` logged with UTM.

---

## 10. Differentiation from staff swarm

| Dimension | Staff (ops HITL) | Fan Studio |
|-----------|------------------|------------|
| Approval | Principal Approve & Push | Automated policy filter only |
| Channels | 25 APIs + SES/SMS bulk | User-owned share intents |
| Assets | Full creative library | Licensed catalog subset |
| Movie access | Full masters for Craft | Scene picker only |
| Goal | Conversion campaigns | Organic advocacy + virality |