# Face ID tooling — is Rekognition best?

**Date:** 2026-07-11  
**Status:** Approved for implement (Principal: want collection face-match + GSC)  
**Context:** Agent Curation AC-3 character cards; Grok 4.5 owns naming/bios, not face pixels.

## Decision

| Layer | Tool | Why |
|-------|------|-----|
| Face **detection** + attributes | **AWS Rekognition `DetectFaces`** | On-demand, no training, already in green, $0.001/image class pricing, WebP→JPEG in-process |
| Face **matching across scenes** | **AWS Rekognition Collection** (`IndexFaces` + `SearchFacesByImage`) | Best fit for “same person on landers A/B/C” without a new vendor; IAM-only setup |
| Display names / bios / SEO copy | **Grok 4.5 (xAI)** | Language + brand voice; not a biometric engine |
| Virtual portrait refs | **Grok Imagine** | Generative stills, not identity |

**Verdict: Yes — Rekognition is the best tool for this stack.** Stay AWS-native. Do **not** use Grok for face matching. Do **not** introduce Azure Face / Face++ unless Rekognition quality fails HITL on cast.

## Alternatives considered

| Approach | Pros | Cons | Choice |
|----------|------|------|--------|
| **A. DetectFaces only** (current v1) | Zero state | No identity across scenes | Keep as baseline |
| **B. Rekognition Collection** (chosen) | True match clusters; AWS; cheap at 40 heroes | Collection is stateful; need ExternalImageId hygiene | **Ship** |
| **C. Grok vision only** | One vendor (xAI) | Costly, nondeterministic IDs, no official face match API | Reject for pixels |
| **D. CLIP/embeddings local** | Full control | Ops burden, cold start, no managed quality | Defer |

## Collection design

- **Name:** `maliburoad-hero-faces`
- **Region:** `us-east-1` (green `371397508650`)
- **ExternalImageId:** `{scene_id}__f{n}` (stable, re-index overwrites)
- **Flow:** mine thumbs → DetectFaces attributes → `IndexFaces` (JPEG bytes) → `SearchFacesByImage` cluster → character card `linked_scenes` + `face_cluster_id`
- **Threshold:** similarity ≥ 90 for auto-link; else singleton cluster
- **IAM:** `CreateCollection`, `DescribeCollection`, `IndexFaces`, `SearchFaces`, `SearchFacesByImage`, `ListFaces`, `DetectFaces`
- **No console setup** beyond IAM (script creates collection)

## Out of scope

- Celebrity recognition / real-person identification against public databases  
- Training custom labels (SageMaker)  
- Storing raw biometrics outside AWS Rekognition face IDs  

## Success

- ≥1 multi-scene cluster on heroes when cast repeats  
- Character cards carry `rekognition.face_ids` + `cluster_id`  
- Grok still names cards; cluster only merges links  
