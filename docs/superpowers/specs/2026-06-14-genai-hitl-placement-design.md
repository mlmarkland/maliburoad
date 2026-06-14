# GenAI Creative Pipeline + HITL Placement — Design Addendum

| Field | Value |
|-------|-------|
| **Date** | 2026-06-14 |
| **Status** | Draft — future PR stack |
| **Parent spec** | `2026-06-14-maliburoad-swarm-platform-design.md` |
| **Canonical domain** | `montgomerymarkland.com` (GoDaddy → AWS) |
| **Owner** | Montgomery Markland |

---

## 1. Purpose

Extend the Malibu Road Swarm Platform with:

1. **Generative AI transformation** of owned film image/video assets (posters, stills, trailer cuts) into segment-ready creatives.
2. **Single-button HITL publish** — principal reviews a bundle, taps **Approve & Push**, and the system queues placement to social, email, SMS, and encrypted channels.
3. **Parallel private-channel workflow** — same creative bundle, different adapters (not a separate approval path).

**Hard rule unchanged:** No autonomous public publish. Every outbound action requires `committed` HITL status.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  SOURCE ASSETS (S3 maliburoad-creatives-source)                     │
│  Filmhub onesheets · trailer masters · stills · approved clips        │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│  CREATIVE PLANE (Phase 1b — stubs in Phase 0 baseline)              │
│  POST /creative/jobs          → enqueue transform                   │
│  Bedrock (Claude + image models) + Step Functions                     │
│  ├─ image_transform   noir/psychedelic variants, aspect crops       │
│  ├─ video_transform   clip cuts, captions, 9:16/1:1/16:9 exports    │
│  ├─ copy_transform    hooks, 17-language captions, A/B variants     │
│  └─ hub_transform     dynamic OG images, comp-lander hero swaps     │
│  Output → S3 maliburoad-creatives-derived                           │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ preview URLs
┌───────────────────────────────▼─────────────────────────────────────┐
│  HITL QUEUE (ops.montgomerymarkland.com)                                 │
│  Bundle = creatives[] + captions[] + channel_targets[] + schedule   │
│  States: draft → pending_review → committed | rejected              │
│  **Approve & Push** → single Step Functions execution               │
└───────────────┬─────────────────────────────┬───────────────────────┘
                │                             │
    ┌───────────▼──────────┐      ┌───────────▼──────────┐
    │  SOCIAL ADAPTER      │      │  PRIVATE ADAPTER     │
    │  X · IG · TikTok …   │      │  Email · SMS · TG …  │
    └──────────────────────┘      └──────────────────────┘
```

---

## 3. Social channel target list (25)

Priority order for API integration and HITL UI. **X is tier-0.**

| # | Channel | API / method | Phase | Notes |
|---|---------|--------------|-------|-------|
| 1 | **X** | X API v2 (OAuth 2.0) | 1b | Primary — trailer clips, hooks, quote cards |
| 2 | **Instagram** | Meta Graph API | 1b | Reels + Stories + Feed; 9:16 from video_transform |
| 3 | **TikTok** | Content Posting API | 2 | Short clips; cult-discovery segment |
| 4 | **YouTube** | Data API + Community | 1b | @Maliburoadmovie — Shorts + Community posts |
| 5 | **Substack** | REST / email cross-post | 2 | Long-form decode essays, director notes |
| 6 | **Threads** | Meta Graph (linked IG) | 2 | Mirror IG with native copy |
| 7 | **Facebook Page** | Meta Graph API | 2 | Older demo overlap with Tubi audience |
| 8 | **Bluesky** | AT Protocol API | 2 | Cult-indie / film Twitter diaspora |
| 9 | **LinkedIn** | Marketing API | 3 | Director brand, MK-Ultra doc angle |
| 10 | **Reddit** | OAuth submit (HITL strict) | 3 | Segment subs only; no spam |
| 11 | **Pinterest** | Pinterest API | 3 | Noir stills, comp-title boards |
| 12 | **Discord** | Webhook / bot | 2 | Cult community server |
| 13 | **Mastodon** | ActivityPub API | 3 | Fediverse film nerds |
| 14 | **Snapchat** | Marketing API | 4 | Gen-Z discovery |
| 15 | **Vimeo** | API upload | 3 | Trailer mirror, embed source |
| 16 | **Letterboxd** | Manual / link gateway | 1b | Review advocacy, no auto-post |
| 17 | **IMDb** | Manual updates | 3 | News/updates when available |
| 18 | **Twitch** | EventSub + clips | 4 | Watch-party streams |
| 19 | **Medium** | Import / cross-post | 3 | MK-Ultra essay SEO |
| 20 | **Telegram Channel** | Bot API | 1b | See private adapter |
| 21 | **WhatsApp Channel** | Cloud API | 2 | Status/broadcast |
| 22 | **Triller** | Partner API | 4 | Music/psychedelic overlap |
| 23 | **Tumblr** | API v2 | 4 | Neo-noir aesthetic community |
| 24 | **Patreon** | Webhook post | 4 | Behind-scenes for superfans |
| 25 | **XChat / X DMs** | X API DM (restricted) | 4 | VIP advocates only; HITL per recipient |

**Phase 1b MVP adapters (stub now, wire in PR stack):** X, Instagram, YouTube, Telegram, Email.

---

## 4. Private / encrypted channel adapter

Runs **in parallel** with social adapter from the same HITL bundle. Shared creative assets; per-channel formatting rules.

| Channel | Transport | Phase | Constraint |
|---------|-----------|-------|------------|
| **Email** | Amazon SES | 1b | Segment lists in DynamoDB; CAN-SPAM footer |
| **SMS** | Amazon Pinpoint / SNS | 2 | Opt-in only; short link + UTM |
| **Telegram** | Bot API → channel/group | 1b | Public channel + optional private group |
| **Signal** | No publish API | 1b | HITL exports link + copy; manual paste |
| **WhatsApp** | Cloud API (Business) | 2 | Template messages; media headers |
| **XChat** | X DM API | 4 | 1:1 advocate outreach; per-message HITL |
| **iMessage** | No API | — | Copy-to-clipboard from ops UI only |

---

## 5. Single-button HITL workflow

```
1. Craft/GenAI agents produce bundle → status: pending_review
2. Principal opens ops.montgomerymarkland.com → preview all variants
3. Optional: edit caption per channel, toggle channel checkboxes
4. Click **Approve & Push**
   → bundle.status = committed
   → Step Functions: PlaceWorkflow
       ├─ parallel: SocialPlacementMap (enabled social adapters)
       └─ parallel: PrivatePlacementMap (enabled private adapters)
5. Each adapter returns placement_id + platform_url
6. Measure agent logs UTM / post IDs → scorecard secondary track
```

**Reject path:** `rejected` + reason archived; no placement.

---

## 6. Generative transform types (baseline stubs)

| Job type | Input | Output | Model lane |
|----------|-------|--------|------------|
| `image_variant` | Onesheet PNG | 1:1, 4:5, 9:16, 16:9 + noir filter | Bedrock image / Stability |
| `video_clip` | Trailer master | 15s/30s/60s cuts per segment | FFmpeg + optional Runway stub |
| `caption_pack` | Segment + comp | 5 hooks × 17 languages | Bedrock Claude |
| `og_dynamic` | Comp slug | Per-lander Open Graph image | Image compositor Lambda |
| `hub_hero` | Stills | Seasonal hero swap on montgomerymarkland.com | S3 + CloudFront invalidate |
| `meme_template` | Still + hook | Branded meme cards | Image + text overlay |

**Stub endpoints (Phase 0 baseline):**
- `POST /creative/jobs` — enqueue job (returns `job_id`, `status: queued`)
- `GET /creative/jobs/{id}` — poll status
- `GET /creative/jobs/{id}/outputs` — list derived asset URLs (stub empty)

---

## 7. Bleeding-edge deployment concepts (Phase 4+)

| Concept | Description |
|---------|-------------|
| **Segment-native generation** | Scout agent detects trending format (e.g. "Tubi roulette" POV) → Craft generates matching clip style |
| **Real-time stream overlays** | OBS/WebRTC layer with generative lower-thirds during watch parties |
| **Interactive decode branches** | Generative "choose your theory" short clips linking to `/decode` |
| **CTV dynamic creatives** | Programmatic 15s spots for Tubi/Amazon cross-promo (HITL) |
| **Geo-variant routing** | Transform + caption in local language before placement |
| **Synthetic presenter** | Director-approved AI avatar reads decode essays (deepfake policy: disclosed) |
| **Agentic A/B at scale** | 10 hook variants → Measure picks winner → auto-propose next bundle (still HITL) |
| **WebXR poster room** | 3D generative gallery of film stills (cult engagement) |
| **Platform SEO injection** | Generated Amazon A+ content drafts, Tubi tag suggestions (human publish) |

---

## 8. Repository additions (planned PR stack)

```
services/
  api/app/
    creative/          # transform job stubs
    place/             # channel registry + HITL dispatch stubs
  swarm/               # Bedrock agent definitions (Phase 2)
infra/terraform/
  creatives-s3.tf      # source + derived buckets
  place-queues.tf      # SQS placement queues per adapter
```

---

## 9. Domain & hosting (montgomerymarkland.com)

| Host | Role |
|------|------|
| `montgomerymarkland.com` | Public hub (Malibu Road primary) |
| `www.montgomerymarkland.com` | 301 → apex |
| `api.montgomerymarkland.com` | API Gateway custom domain |
| `ops.montgomerymarkland.com` | Command center (CF Access or Cognito) |

**Registrar:** GoDaddy (held). **Hosting:** AWS (unified account `100002491542`).

See main spec §12 updated for DNS cutover steps.

---

## 10. PR plan (DAG)

| PR | Scope |
|----|-------|
| PR-1 | Creative job stubs + S3 bucket scaffold |
| PR-2 | Channel registry + HITL bundle model |
| PR-3 | Place adapter interface + X/SES/Telegram stubs |
| PR-4 | ops UI: preview + Approve & Push |
| PR-5 | Bedrock image_transform worker |
| PR-6 | Meta (IG) + TikTok adapters |
| PR-7 | SMS + WhatsApp adapters |
| PR-8 | AI caption/translation lane (VTT overlay + optional YT locale uploads) — see `plans/2026-06-14-ai-caption-translation-lane.md` |