# Fan Generative Share Studio — Implementation Plan (PR-10)

**Design:** `docs/superpowers/specs/2026-06-14-fan-generative-share-design.md`

---

## Task DAG

```
PR-10a (studio shell + scene index)
  └─► PR-10b (fan jobs API + S3 + watermark)
        ├─► PR-10c (image templates)
        └─► PR-10d (scene clip FFmpeg worker)
              └─► PR-10e (share sheet + short links)
                    └─► PR-10f (Turnstile + moderation)
```

---

## PR-10a — Studio shell

**Files:**
- `hub/studio.html` — template picker UI (noir theme)
- `hub/data/fan-scenes.json` — scene timecodes + spoiler tiers
- `hub/data/fan-templates.json` — allowed transforms
- `hub/js/studio.js` — job poll + preview

---

## PR-10b — Fan jobs infrastructure

**AWS:**
- `maliburoad-fan-derived-{account}` S3 (lifecycle 7d)
- `maliburoad-fan-jobs` DynamoDB
- Lambda env `FAN_DERIVED_BUCKET`, `FAN_JOBS_TABLE`

**API:**
- `services/api/app/fan/` — jobs, templates, scenes routes
- Watermark Lambda: bottom-right logo + `montgomerymarkland.com`

---

## PR-10c — Image templates

- Bedrock/Stability style transfer on onesheets
- Meme compositor: still + user text (profanity filter)
- Output aspects: 1:1, 4:5, 9:16

---

## PR-10d — Scene clips

- Mezzanine HLS in `creatives-source/film/mezzanine/`
- FFmpeg extract by `fan-scenes.json` timecode
- Optional auto-caption overlay (17 langs, reuse caption lane PR-8)

---

## PR-10e — Share sheet

**Files:**
- `hub/js/share-sheet.js` — Web Share API + fallbacks
- `GET /fan/share/{id}` — OG page for link previews
- Short link route on hub or Lambda@Edge: `/s/{slug}`

**Channel handlers:**
```javascript
shareToX(text, url)   // intent URL
shareToWhatsApp(text, url)
shareSms(text, url)   // sms: body=
navigator.share({ files: [blob], text, url })
```

---

## PR-10f — Guardrails

- Cloudflare Turnstile on `POST /fan/jobs`
- Rate limit: 5 jobs / IP / hour
- Rekognition or Bedrock moderation on image outputs
- Block scene spoilers until `decode.html` engagement signal (optional)

---

## Verification

- [ ] Fan job completes → watermarked PNG/MP4 in fan-derived bucket
- [ ] Web Share opens on iOS Safari with file + text
- [ ] WhatsApp intent opens with short link
- [ ] No raw mezzanine URL exposed in network tab
- [ ] `fan_share_click` events appear in `/ops/scorecard` secondary track