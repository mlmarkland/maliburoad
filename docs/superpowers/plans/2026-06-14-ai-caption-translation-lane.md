# AI Caption & Translation Lane — Future PR

> **Status:** Planned · **Priority language:** Spanish (`es`) first, then arbitrary locales  
> **Parent:** `2026-06-14-genai-hitl-placement-design.md`

## Problem

Trailer playlist `PLKNXt0lzCyOK3S2PAmqfXTvmxrNc8RhAr` covers **14 dubbed/embed languages**. Secondary playlist `PLKNXt0lzCyOKMKw58hyiU1gF-8wF3ajlI` is a **subset** (no new IDs).

**Still missing from owned YouTube assets:** Spanish, Chinese, Russian, Arabic, Tagalog (listed in English trailer description but not in playlist RSS).

## Goal

Dynamic, AI-driven system that produces **arbitrary-language trailer captions and embed variants** without manual per-language video uploads — with HITL before publish.

---

## Approach options (ranked)

| # | Lane | Pros | Cons |
|---|------|------|------|
| **A** | **YouTube Studio** — upload English master + auto-translate subtitles + dubbed audio (where enabled) | Free, native player CC, SEO on YT | Manual per video; not on-site embed swap |
| **B** | **YouTube API + Creative plane** — Bedrock translates SRT → burn-in or sidecar → new unlisted YT uploads per locale | Keeps embed swap pattern | Upload quota; HITL per variant |
| **C** | **On-site WebVTT overlay** — single embed + dynamic `track` elements from S3/Bedrock-generated VTT | No new YT videos; instant locale swap | No dubbed audio; sync QA |
| **D** | **Full dub pipeline** — ElevenLabs / Polly + lip-sync (Phase 4+) | Highest TAM | Cost + deepfake policy |

**Recommendation:** **A now** (principal uploads Spanish trailer to YT when ready) → **C in PR-8** (on-site captions) → **B for hero cuts** (burned-in social exports).

---

## PR stack

| PR | Scope |
|----|-------|
| PR-8a | `POST /creative/caption/jobs` — ingest trailer audio/transcript, output VTT per `target_locale` |
| PR-8b | Hub `trailer.js` — load `<track kind="captions">` from API by language |
| PR-8c | YouTube sync worker — optional push unlisted locale renders to `@Maliburoadmovie` |
| PR-8d | Ops UI — preview captions, HITL approve, add to `trailers.json` automatically |

## Spanish fast path (YouTube)

1. YouTube Studio → `Q8elsnf8J04` → Subtitles → **Auto-translate to Spanish** → review
2. Or upload dedicated Spanish trailer if dubbed cut exists
3. On publish: add `{ "id": "...", "lang": "es", "label": "Español" }` to `hub/data/trailers.json`

## Data model (stub)

```json
{
  "locale": "es",
  "sourceVideoId": "Q8elsnf8J04",
  "vttUrl": "s3://maliburoad-creatives-derived/captions/Q8elsnf8J04/es.vtt",
  "embedVideoId": null,
  "status": "pending_review"
}
```

## HITL

Caption/dub bundles follow same `pending_review → committed` flow as social placement. Never auto-publish mistranslated MK-Ultra-sensitive copy.