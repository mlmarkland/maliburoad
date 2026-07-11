# Character Identity Perception Frame

**Date:** 2026-07-11  
**Status:** Operational narrative (post-Pipeline E densify + Robert Malark / Jeremy Craven confirm)  
**Audience:** Grok / other models, new sessions, product tenants, harness multi-tenant reuse  
**SSOT code:** `services/api/app/agent_curation/identity_expand.py`  
**SSOT assets:** `infra/green/char-ref-preview/` (curated face crops + indexes)  
**Related:**  
- Face ID decision — `docs/superpowers/specs/2026-07-11-face-id-tooling-rekognition-design.md`  
- Agent curation plane — `docs/superpowers/specs/2026-07-11-malibu-agent-curation-plane-v2-grok-rekog-design.md`  
- Character ref factory (Tier A/B product) — `docs/superpowers/specs/2026-06-21-character-reference-factory-design.md`  
- Local architecture note — `infra/green/char-ref-preview/README-CHAR-REF-ARCHITECTURE.md`

---

## 1. Why this document exists

This is a **perception frame**: how agents should *see*, *name*, and *grow* character identity for film marketing — not a marketing brief and not a biometric policy paper.

Read this when:

- Bootstrapping cast recognition on a new title or tenant  
- Debugging false positives / empty expands  
- Wiring ops “agentic identity” buttons  
- Teaching another model the hard-won failure modes

**Hard split of labor**

| Layer | Owner | Never use for |
|-------|--------|----------------|
| Face detection + match | **AWS Rekognition** (DetectFaces, IndexFaces, SearchFacesByImage) | Bios, SEO copy, “who is this actor on IMDb” |
| Names, bios, SEO | **Grok / LLM** + cast bible | Pixel identity / face clustering |
| Virtual portraits | **Grok Imagine** (separate product lane) | Seed ground truth for identity |

Do **not** use Grok vision as the face-matcher. Do **not** treat web headshots as ground truth until Principal confirms.

---

## 2. Mental model (Pipeline E)

```
cast-bible.json  ──►  who can exist (SSOT names/actors)
        │
Principal seed / film single  ──►  face crop enroll  ──►  Rekognition collection
        │                                                      │
        │         full-film grid + scene thumbs                 │
        │              per-face SearchFacesByImage              │
        │                    ≥ 96% similarity                   │
        ▼                                                      ▼
   single refs              +              distinction pairs
   {Name}-ReferenceNN.jpg                  {A}-{B}-Distinction-*.jpg
        │
        └── stay in char-ref-preview until explicit Tier A/B promote
```

**Two product ref kinds**

1. **Single** — one character’s face crop. Enrollment + high-confidence match only.  
2. **Distinction** — two principals co-present (union crop). Relative ID when clothing, wigs, tuxedos, or lighting make singles collide (Sally↔Dorothy, Raymond↔Hugo).

**Soft max, not fixed 10.** Default soft max ≈ 24 singles per character, with temporal diversity (Δt ≥ ~25s) and aHash de-dupe. Prefer coverage of the film over duplicate near-frames.

---

## 3. Bootstrap ladder (how to get the first correct face)

Order matters. Skipping steps is how web-noise and party-scene false positives enter the collection.

### Step 0 — Cast vocabulary

- Load `services/api/data/cast-bible.json` (or tenant equivalent).  
- Slugify with **NFKD** (e.g. Garçon → `paul-garcon`). Keep alias table for typos (`labiance`→`labianca`, pre-NFKD slugs).  
- Grok may propose names; **bible + Principal win** over LLM cast hallucinations.

### Step 1 — Principal seed (best)

- Human drops a clear face photo or film still into `char-ref-preview`.  
- Pipeline: EXIF transpose → PNG→JPEG → **face crop** (not full frame) → enroll.  
- One good seed beats twenty web scrapes.

### Step 2 — Film-only expand (default for secondaries)

- Enroll knowns; sample full film (and/or act windows).  
- Match per-face crop at **HIGH_CONF ≥ 96%**.  
- Write singles; optionally distinction pairs for known collision pairs.  
- **Web bootstrap off** for secondary cast after Bing/web seeds produced nonsense for this title.

### Step 3 — Process-of-elimination (POE) for unseeded secondaries

Module: `identity_poe_film.py`.

1. Grow all seeded / known faces on film.  
2. Index faces that match **no** known → unknown clusters.  
3. Rank clusters by frequency + gender attributes.  
4. Assign remaining bible names by elimination heuristics (multi-appear first; rare one-scene last).  
5. Mark provisional labels; Principal re-labels clusters (rename files + index).

### Step 4 — Scene / cue-guided search (hard characters)

When POE and dense expand still miss someone (e.g. **Robert Malark / Jeremy Craven**):

- Use **narrative + production cues**, not actor web search.  
- Example that worked: true B&W sequence, table + bookshelf, seated white-shirt man (~t=4656–4674s).  
- **HSV true grayscale filter** (`is_grayscale_frame`: low chroma + low mean saturation) — party scenes with desaturated lighting are *not* B&W.  
- Deborah drinks water but is female and already seeded — gender + known enrollment prevent water-only false hits from stealing the slot.

### Step 5 — HITL confirm

- Principal reviews face crops in `char-ref-preview` (and ops GUI when live).  
- Confirmed seeds become ground truth for the next densify.  
- Staging unknowns live under `_film_unknown_staging/` until renamed.

---

## 4. Techniques that worked

| Technique | Why it matters |
|-----------|----------------|
| **Face crop singles** | Full frames enroll the wrong person in multi-shot or background faces. |
| **≥96% threshold** | 85–90% looked generous; still mixed Hugo/extras and party doubles. High conf + soft max is safer. |
| **Male/female filter** when cue says so | Cuts half the false clusters on gendered roles. |
| **Distinction pairs** | Relative identity for look-alike principals (women pair / men pair). |
| **Temporal + aHash diversity** | Stops 30 near-identical crops of one monologue. |
| **BAD_SOURCE_SUBSTR** | Reject poster, filmhub, key-art, title-card paths as identity seeds. |
| **Film-only secondary** | Web images for obscure cast were wrong people; film is the only camera that saw them. |
| **Act windows (1/3–2/3, 2/3–1)** | Parallel densify without re-scanning whole runtime every job. |
| **True B&W (HSV sat)** | Isolates 1960s-style sequences from color “mood” frames. |
| **Scene tags = primary evidence only** | `face_match` + `bible_mention` write cast chips; **neighbor never sole authority** (scene-054 Sally FP). |
| **Soft-max competition** | Parallel jobs stop when soft max reached; avoid thrashing. |
| **used_clusters uniqueness (POE)** | One unknown cluster cannot be assigned to two names. |
| **min-cluster=1 denser re-run** | First pass with high min-cluster wrote zero unknowns for sparse secondaries. |
| **JPEG resize before IndexFaces** | Rekognition rejects >5MB; always re-encode crops. |
| **markland-deploy assume-role** | Green account Rekognition/S3; root cannot assume; browser `aws login` (not classic SSO) for default profile. |

---

## 5. Failures and fixes (edge cases)

| Failure | Symptom | Fix |
|---------|---------|-----|
| **Web Bing seeds** | Random modern faces labeled as cast | Purge; disable web_bootstrap for secondary; film-only |
| **Hugo false positives** | Extras / wrong men enrolled | Purge collection refs; face-crop only; ≥96%; male filter |
| **Poster / key-art seeds** | Marketing composite faces | `BAD_SOURCE_SUBSTR` + never index marketing paths |
| **Upside-down seeds** | Bad landmarks | EXIF transpose before crop |
| **PNG leftovers** | Inconsistent pipeline | Convert to JPEG; delete PNG |
| **Sally/Dorothy dual byte-dups** | Same crop under two names | Strip duals; prefer distinction pairs |
| **Party scenes as “B&W”** | Color desat mislabeled | HSV mean saturation + chroma gates |
| **Water cue alone** | Color party frames with glasses | Combine B&W + table + bookshelf + gender |
| **POE double-assign** | Same cluster → two characters | `used_clusters` set |
| **Unknown expand wrote 0** | min-cluster too high | min-cluster=1 + denser sample |
| **Labianca / LaBianca typo** | Split identity folders | Merge + renumber |
| **Convicted-Murdererer typo** | Bad file stem | Rename once; keep aliases |
| **IndexFaces size limit** | API error on large stills | Resize JPEG ≤ limit |
| **NoCredentials in child process** | PowerShell `Start-Process` dropped env | Embed temporary creds in child script or inherit env carefully |
| **Soft-max race** | Parallel jobs over-write | Soft-max checks + separate act staging dirs |
| **LLM cast hallucinations** | Wrong names in catalog | Cast bible + IMDb-canonical purge commit |
| **Neighbor cast contagion (scene-054)** | Scene tagged Sally Dorsey (not on screen); sources `face_match,neighbor` | Face-only for scene-054 = Dorothy only. Neighbor copied ±2 A1.1 scenes and merge **retained** forever. Fix: **primary evidence only** (`face_match`/`bible_mention`); neighbor never sole write; `replace_agent` clears prior agent tags; store `character_evidence` per name |

### Case study — scene-054 false Sally (2026-07-11)

| | |
|--|--|
| **Scene** | `scene-054` · “Psychedelic Reverie on Malibu Shores” · `A1.1` · t=00:04:33 |
| **Wrong tags** | Dorothy Crowder, **Raymond Forrester**, **Sally Dorsey** |
| **Truth (Rekognition @96%+)** | **Dorothy Crowder only** (sim ≈99.99%) |
| **Root cause** | Neighbor radius-2 within act_segment A1.1 (111 scenes) copied cast from adjacent agent-tagged frames; second pass + merge retained neighbor names as if on-screen |
| **Fix** | `scene_tag_enrich` v2: write only primary sources; phased re-tag with `--replace` default |

---

## 6. Case study — Robert Malark (Jeremy Craven)

**Problem:** Secondary male, limited screen time, no reliable web face, easy to confuse with Houston Sloan / Raymond / table guests.

**Failed attempts**

1. Generic secondary densify — sparse hits, wrong clusters.  
2. “B&W only” without true sat filter — color party scenes.  
3. Water / drinking cue alone — Deborah and party extras dominate.

**What worked**

1. True grayscale filter on film samples.  
2. Scene geometry: **table + bookshelf** (DetectLabels / visual context), seated white shirt.  
3. Time neighborhood ~**4656–4674s**.  
4. Write face crops as `Robert-Malark-Reference01–05.jpg`.  
5. Principal confirm: *this is Robert Malark / Jeremy Craven*.

**Lesson for other titles:** for sparse roles, **production geometry + act/time + true monochrome** beats open-web celebrity search.

---

## 7. Ops / product surface

| Surface | Role |
|---------|------|
| `POST /ops/catalog/agent-curation/run` | Background jobs: identity expand, secondary film-unknown, flags |
| Ops GUI (`ops/catalog.html` + `characters.js`) | Push-button agentic identity / curation |
| Flags `infra/green/AGENT-CURATION-FLAGS.json` | `run_identity_expand`, soft max, thresholds; kill via `AGENT_CURATION_AUTOPUBLISH=0` |
| CLI scripts under `scripts/run-identity-*.py`, `run-film-unknown-*.py`, `run-find-malark-*.py` | Offline densify / forensics with green assume-role |
| Collection id | `maliburoad-char-identity` (region us-east-1, green `371397508650`) |

**Promote discipline:** char-ref-preview is **not** auto Tier A/B. Promotion is a separate product decision.

---

## 8. Multi-tenant reuse (umbrella / harness)

Other tenants (non–Malibu Road) should copy the **frame**, not the filenames:

1. **Cast bible SSOT** per title/tenant.  
2. **Local preview dir** for seeds (git or object store).  
3. **Rekognition collection** namespaced per tenant/title.  
4. **Film-only default** for supporting cast; web only with Principal gate.  
5. **Two ref kinds** (single + distinction for known confusable pairs).  
6. **HIGH_CONF ≥ 96%** as starting point; lower only with HITL.  
7. **Narrative perception frame** (this doc pattern) checked into the tenant repo.  
8. Harness / product atlas **points** here; does not fork the full narrative.

Harness pointer: `markland-makato-harness/docs/product/appendices/E-character-identity-perception.md`  
Grok memory: workspace `MEMORY.md` bullet + this path.

---

## 9. Bootstrap checklist (copy into new session)

```
[ ] Cast bible present and Principal-vetted
[ ] Green / AWS creds: markland-deploy assume-role (not bare root)
[ ] At least one face-crop seed per primary character
[ ] Collection created; IndexFaces on seeds only
[ ] Film path / S3 source key correct
[ ] run identity_expand: soft_max, HIGH_CONF=96, no poster paths
[ ] Secondary: film-only POE; web_bootstrap=false
[ ] Hard miss: act window + true B&W + scene labels + Principal confirm
[ ] Write perception notes for the next model
[ ] Do not promote to Tier A/B without explicit decision
```

---

## 10. Production harden (2026-07-11) — fixed for green deploy

| # | Issue | Fix |
|---|--------|-----|
| 1 | Parallel ops jobs | Single-flight lock (`job_lock.py`); POST `/run` → 409 if busy |
| 2 | Flags | `identity_web_bootstrap: false`, soft max 24, threshold 96; kill `AGENT_CURATION_AUTOPUBLISH=0` |
| 3 | Collection hygiene | `external_id_for_crop(slug, bytes)` content-hash IDs; `re_enroll` mode; **no** reset by default |
| 4 | Lambda timeout | Chunked film expand: async self-invoke `identity_expand_chunk` (~8 frames/chunk) + ffmpeg in API zip |
| 5 | Naming debt | Expanded `_NAME_ALIASES` (Labiance, Dorotty, Sherris…); no mass renames |
| 6 | Branch | Merge feature → master then `deploy-api-green` + `deploy-ops-green` |

**Still CLI-only:** `identity_secondary` / film-unknown parallel harvest (needs repo scripts).  
**Tier A/B promote** still separate from identity densify.

---

## 11. Code map (quick)

| Path | Purpose |
|------|---------|
| `identity_expand.py` | Pipeline E core |
| `identity_poe_film.py` | Film-only POE secondaries |
| `identity_web_bootstrap.py` | Web seeds — **use sparingly; off for secondary** |
| `rekognition_faces.py` | Collection helpers |
| `character_utils.py` | NFKD slugify, shared names |
| `agent_curation_actions.py` | Ops HTTP + background jobs |
| `flags.py` / `run.py` | Curation orchestrator flags |
| `scripts/run-identity-expand.py` | CLI entry |
| `scripts/run-film-unknown-*.py` | Parallel act / unknown staging |
| `scripts/run-find-malark-*.py` | Cue-guided Malark forensics (pattern for sparse roles) |
| `tests/test_identity_expand.py` | Unit coverage |

---

## 12. Success snapshot (this title, 2026-07-11)

- Main four densified with singles + distinction pairs.  
- Full speaking cast wired to cast bible + agent-curation path.  
- Secondary cast film-only densify operational.  
- Act2/act3/B&W parallel unknown staging recovered post-crash.  
- **Robert Malark / Jeremy Craven** face crops confirmed by Principal.  
- First-pass speaking cast identity ~complete pending remaining HITL rename polish.

---

*End of perception frame. Prefer updating this file over scattering “what we learned” into chat-only memory.*
