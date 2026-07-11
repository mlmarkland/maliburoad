# Makato Agentic Perception Plane (AVN) — Product Design

**Date:** 2026-07-11  
**Status:** Approved (Principal 2026-07-11) — with suite integration amendment  
**Product:** **Makato** (sovereign agentic engine / AI C-Suite)  
**This component:** **AVN** — Audio · Visual · Narrative perception  
**First dogfood tenant:** Malibu Road (`malibu_road` / `feature_film`) — **tenant, not product**  
**Canonical dogfood repo (this write):** `maliburoad`  
**Apex product home:** `markland-makato-harness` (cross-link required)  
**Audience:** Principal, Makato Operator ENG, harness EPS/Galaxy, tenant spokes  

**Related (subordinate / channel specs under this plane):**

| Doc | Role |
|-----|------|
| `docs/superpowers/specs/2026-07-11-identity-face-voice-plane-design.md` | Face ∪ voice ∪ continuity presence (film dogfood) |
| `docs/superpowers/specs/2026-07-11-character-identity-perception-frame.md` | Pipeline E face perception narrative |
| `docs/superpowers/specs/2026-07-11-face-id-tooling-rekognition-design.md` | Rekognition tool decision |
| Harness `docs/product/PRODUCT-BRIEF.md` | Makato component map (Operator, EPS, Galaxy, FIF) |
| Harness `docs/superpowers/specs/2026-06-18-executive-proprioception-agentic-engineering-design.md` | EPS SEE · READ · TACTILE |
| Harness `docs/superpowers/specs/2026-06-25-operator-grok-mantle-design.md` | Grok as Operator mantle |
| Galaxy Brain (`MyKnowledgeGalaxy`) | Knowledge engine — vault, graph, provenance |

---

## 1. Intent (what we are inventing)

Makato is **not** a film-marketing tool that grew agents. Makato is an **enterprise agentic suite** that perceives, binds, and acts on:

| Modality family | Examples |
|-----------------|----------|
| **A — Audio** | Speech, diarization, voice identity, ambient acoustic events |
| **V — Visual** | Faces, bodies, scenes, security video, jobsite camera, stills, OCR/layout |
| **N — Narrative** | Language, doctrine, marketing, compliance text, briefs, cues |
| **D — Data** *(suite peers, not AVN internals)* | Tables, logistics, telemetry, raw operational records |
| **T — Text / docs** | Contracts, codes, SOPs, discovery corpora |
| **G — Design / geometry** | CAD, plans, BIM, set design, layout |
| **C — Code** | Repos, IaC, mission DAGs, agent skills |

**AVN is the perception component** of that suite for **time-based and frame-based human sensory content**. It **must link** into:

1. **Knowledge Galaxy** — durable facts, entities, provenance, graph  
2. **EPS + Operator** — executive proprioception (SEE · READ · TACTILE) and mission control  
3. **Harness swarm** — self-improving missions that improve **in-product** quality and **of-product** capability  

**Novel invention:** a **modality-unified presence + identity linker** under multi-tenant policy, with **swarm-closed feedback**, that generalizes from a **stress-test dogfood** (feature film cast identity — continuous subparts, off-screen speech, false-positive contagion) to **any enterprise A/V + narrative stream**, without re-centering the architecture on cinema.

Malibu’s complexity is **load-bearing R&D**: if AVN survives Malibu Road, weaker tenants (single-camera retail aisle, podcast cast of three) are configuration, not rewrites.

---

## 2. Product hierarchy (critical naming)

```
Makato product (apex)
├── Operator UI + chat (Grok mantle preferred)
├── Harness mission plane (DAG, verify, HITL)
├── EPS (Executive Proprioception)
├── Knowledge Galaxy (facts, graph, provenance)
├── FIF / spokes (tenant packaging)
├── Model router (pluggable inference)
└── AVN Perception Plane  ← THIS SPEC
        ├── V Visual adapters
        ├── A Audio adapters
        ├── N Narrative adapters
        ├── IdentityLinker
        ├── Segment / Presence Tagger
        └── Swarm mission packs (identity / perception)
```

| Role | Name | Rule |
|------|------|------|
| **Product** | Makato | Owns interfaces, policies, swarm contracts |
| **Component** | AVN | Owns A/V/N perception + identity bind + presence |
| **Knowledge** | Galaxy | Owns long-term truth graph; AVN **emits** evidence edges |
| **Executive** | EPS + Operator | Owns SEE/READ/TACTILE; AVN **feeds** snapshots and missions |
| **Tenant** | Malibu, RINX, S2R, future | Mount profiles; never redefine the product |

**Forbidden language:** “Malibu is the platform.”  
**Correct language:** “Malibu is tenant dogfood of Makato AVN.”

---

## 3. Scale of tenants (why AVN must not be film-shaped)

| Vertical | A/V perception load | Non-A/V suite peers | Example entities |
|----------|---------------------|---------------------|------------------|
| **Independent film (Malibu)** | Feature film, mezz scenes, cast voice | Catalog, SEO, conversion | Characters, actors, scenes |
| **Residential construction (S2R path)** | Jobsite cameras, robot POV | Code compliance, BIM, schedules | Workers, zones, defects, code clauses |
| **Big-box retail** | Security video, floor cameras | Workforce, logistics, POS | Persons-of-interest *policy-bound*, SKUs, lanes |
| **Law enforcement / military** | Bodycam, UAV, C2 audio | Doctrine, chain-of-custody, ROE | Units, subjects (strict policy), sites |
| **Podcast / audio-only** | Voice only | Show notes, sponsors | Speakers, guests |
| **Brand / still libraries** | Visual only | Campaign text | Models, products |

**Policy is first-class.** LE/military and retail security require **retention, access control, redaction, and HITL** far stricter than film marketing. AVN **interfaces** stay the same; **tenant policy packs** differ. No agent invents surveillance law.

---

## 4. Presence law (content-type agnostic)

For any **segment** (scene, shot, camera window, audio chapter, live time-slice):

```
present(entity, segment)  ⇔
    V_match(segment)
  ∨ A_match(segment)            # enrolled voice / speaker active in span
  ∨ continuity(V ∪ A)           # tight temporal flood; never act-wide neighbor
  ∨ N_mention(segment)          # high-confidence text only
```

| Source | Writes entity presence? | Notes |
|--------|-------------------------|--------|
| Visual match | **Yes** | e.g. Rekognition ≥ tenant threshold (Malibu default 96%) |
| Audio / voice match | **Yes** | **Off-screen / off-camera speech = present** |
| Continuity cluster | **Yes** | gap ≤ N s; max_span; max_hops — **per-entity flood**, not mega-union |
| Narrative mention | **Yes** | bible / doctrine / OCR high conf |
| Neighbor / co-occurrence copy | **No** | Malibu scene-054 Sally FP — product ban |

Evidence always stored per entity (tenant schema may rename fields):

```text
entity_evidence = { "Dorothy Crowder": ["face_match"], "Raymond Forrester": ["continuity_cluster", "voice_match"] }
```

---

## 5. Architecture — AVN inside the suite

```
                         ┌─────────────────────────────┐
                         │   Tenant Entity Bible SSOT  │
                         │  people / roles / assets    │
                         └──────────────┬──────────────┘
            ┌───────────────────────────┼───────────────────────────┐
            ▼                           ▼                           ▼
   ┌─────────────────┐        ┌─────────────────┐        ┌─────────────────┐
   │ V VisualAdapter │        │ A AudioAdapter  │        │ N NarrativeAdpt │
   │ faces/body/OCR  │        │ ASR+diarize     │        │ LLM + bible     │
   │ layout events   │        │ voice enroll    │        │ cues / blurbs   │
   └────────┬────────┘        └────────┬────────┘        └────────┬────────┘
            └──────────────────────────┼──────────────────────────┘
                                       ▼
                            ┌─────────────────────┐
                            │   IdentityLinker    │
                            │ bind modalities→id  │
                            └──────────┬──────────┘
                                       ▼
                            ┌─────────────────────┐
                            │ Presence / Segment  │
                            │ Tagger              │
                            └──────────┬──────────┘
                    ┌──────────────────┼──────────────────┐
                    ▼                  ▼                  ▼
           ┌────────────────┐ ┌────────────────┐ ┌────────────────┐
           │ Tenant catalog │ │ Knowledge      │ │ EPS / Operator │
           │ / ops graph    │ │ Galaxy edges   │ │ SEE snapshots  │
           └────────────────┘ └────────────────┘ └────────────────┘
                                       │
                                       ▼
                            ┌─────────────────────┐
                            │ Harness Swarm loop  │
                            │ sense→propose→act   │
                            │ →verify→EPS→HITL    │
                            └─────────────────────┘
```

### 5.1 VisualAdapter (V)

- **Contract:** `match_visual(frame|crop) → [{entity_id, score, modality}]`  
- **Malibu impl:** AWS Rekognition collection (`maliburoad-char-identity`)  
- **Other tenants:** may swap body/logo/PPE detectors; **same contract**  
- **Never:** LLM vision as sole biometric matcher for identity write (Grok may assist N/cues only)

### 5.2 AudioAdapter (A)

- **ASR + diarize:** Amazon Transcribe batch (H1); streaming later (H3)  
- **Voice identity:** enroll/match embeddings (SageMaker ECAPA / equivalent)  
- **Anonymous speakers:** `spk_i` only until IdentityLinker binds  

### 5.3 NarrativeAdapter (N)

- LLM + entity bible + ops_manual chips  
- Writes **mentions** and marketing language; never overwrites V/A evidence  

### 5.4 IdentityLinker

- Co-temporal unique V during A window → bind `spk → entity_id`  
- Enroll A embedding under entity when quality gates pass  
- Ambiguous multi-entity windows: **no bind** (Malibu law)  

### 5.5 Suite links (amendment — required)

| Link | AVN emits | Consumer does |
|------|-----------|---------------|
| **Knowledge Galaxy** | Evidence edges: entity, segment, modality, score, provenance URI, time | Graph + vault + provenance; queryable “who was present when” across tenants |
| **EPS** | Pointers + metrics: coverage, FP fixtures, bind rate, job health | SEE/READ briefs; TACTILE options for Principal |
| **Operator** | Mission packs + chat tools for perception status | Executive control; Grok mantle preferred for agentic loops |
| **Data / Text / Design / Code planes** | Time-aligned **join keys** (segment_id, site_id, job_id) | Enterprise fusion without stuffing all modalities into AVN |

AVN does **not** become the warehouse for BIM, FEC, or POS. It **aligns time and identity** so the suite can reason jointly.

---

## 6. Horizon ladder (linear first → live later)

| Horizon | Content | Mode | Status |
|---------|---------|------|--------|
| **H1** | Linear/static A/V (film, series, podcast, recordings, stills) | Batch offline | **Active dogfood (Malibu)** |
| **H2** | Near-live dumps (same-day events, post-shift jobsite) | Batch + short lag | Prep after H1 stable |
| **H3** | Live real-time (streams, bodycam live, robot teleop) | Streaming adapters | **Interfaces reserved only** |

Hard rule: **contracts stable across horizons**; only transport changes (S3 job vs stream).

---

## 7. Swarm self-improvement (harness preparation)

### 7.1 Dual loops

| Loop | Improves | Examples |
|------|----------|----------|
| **In-product** | Tenant content quality | Re-tag FP scenes, densify sparse entities, re-link unbound spk, GSC landers |
| **Of-product** | Makato AVN capability | Continuity hop limits, thresholds, new adapters, fixture expansion |

### 7.2 Mission contract (portable)

```
Sense   → LATEST-* pointers, Galaxy edges, CI, fixture results, EPS prior
Propose → plan delta (flags, jobs, PR scope) — agentic, reviewed
Act     → reversible batch (tag, Transcribe, linker, dry-run)
Verify  → fixtures (scene-054 class, Malark B&W, bind-rate smoke)
EPS     → snapshot momentum vs motion
HITL    → irreversible only (public mass action, destroy, surveillance policy)
```

### 7.3 Readiness artifacts (this program prepares)

1. Pointer schema (`LATEST-TRANSCRIPT`, `LATEST-IDENTITY-BINDINGS`, `LATEST-VOICE-BY-SCENE`, …)  
2. Mission pack templates (identity improve / perception verify)  
3. Acceptance fixtures  
4. Flags as policy surface  
5. Galaxy emit schema (minimal evidence edge)  
6. EPS fields for AVN health  

Full multi-agent FIF runtime is **harness-owned**; AVN supplies **spoke + contracts**.

---

## 8. Malibu dogfood status (facts as of 2026-07-11)

| Phase | Deliverable | Status |
|-------|-------------|--------|
| P0 | Primary evidence only; CI | **Done** |
| P1 | Continuity v6 (max_hops=4, max_span=30); scene-054 Dorothy+Raymond no Sally | **Done** |
| P2 | MediaConvert audio + Transcribe diarize full film | **Done** (`malibu-film-66c1d065e0`, 12 spk, 1035 segs) |
| P3 | IdentityLinker live + bindings + voice_by_scene | **Next** |
| P4 | Presence tagger `voice_match` off-screen | After P3 |
| P5 | API/GSC handoff | Prep done; Principal GSC HITL |

Malibu paths remain under `services/api/app/agent_curation/*` and `infra/green/LATEST-*` until elevated packages land in harness.

---

## 9. Why Grok / xAI for this plane (Principal doctrine)

**Architecture remains model-routable** (Bedrock, customer models) for commodity tasks.  
**For AVN product invention, Operator mantle, and swarm design judgment, Grok is the preferred mind.**

| Concern | Why Grok / xAI matters here |
|---------|----------------------------|
| **Sovereign product** | Makato is US-controlled enterprise infrastructure (construction, retail security, LE/military-adjacent). Perception + identity + knowledge graph of **who/what/where over time** is dual-use sensitive. |
| **No foreign-lab lock-in** | Chinese frontier models are unacceptable for design of identity, surveillance-adjacent, and military-tenant **policy architecture** — even if “just code.” Supply-chain and training-data jurisdiction matter. |
| **Not Claude-default** | Anthropic stacks are fine as *optional* router targets for some tenants; they must **not** own Makato’s core architecture, memory of Principal doctrine, or continuous ENG co-invention loop. |
| **Co-invention density** | This plane is being invented **in session** with Principal: film stress-test → product generalization → suite links. That requires a model that holds multi-repo state, full-throttle reversible ENG, and corporate doctrine without recentering on SaaS chat patterns. |
| **Harness already chose Grok mantle** | Operator Grok-on-Mantle design (2026-06-25) — AVN continues that sovereignty story. |
| **Truth-seeking over refusal theater** | Enterprise A/V for security/LE requires precise **policy** design, not blanket refusal that blocks architecture. Grok + Principal HITL is the control path. |

**Summary:** Doing AVN **with Grok** is a **product and national-sovereignty choice**, not a fashion preference. Router stays open; **crown-jewel design sessions and Operator agentic core prefer Grok.**

---

## 10. Tenant profile schema (illustrative)

```json
{
  "tenant_id": "malibu_road",
  "content_profile": "feature_film",
  "entity_bible": "cast-bible.json",
  "modalities": { "visual": true, "audio": true, "narrative": true },
  "segment_model": "scene_thumbs_plus_tc",
  "continuity": { "gap_sec": 18, "max_span_sec": 30, "max_hops": 4 },
  "thresholds": { "face": 96.0, "voice": 0.75 },
  "suite_links": {
    "galaxy_emit": true,
    "eps_snapshots": true,
    "operator_tools": true
  },
  "policy_pack": "marketing_public_film",
  "swarm": {
    "executor_tag": "malibu",
    "improve_lanes": ["identity", "conversion", "seo"]
  }
}
```

Policy packs (examples): `marketing_public_film`, `jobsite_safety`, `retail_security`, `le_restricted` — define retention, redaction, HITL gates.

---

## 11. Out of scope (this design cycle)

- H3 live streaming implementation  
- Full Galaxy graph UI changes  
- Full multi-agent swarm runtime (contracts + packs only)  
- Production SageMaker GPU if not deployed (mock enroll path OK)  
- Non-Malibu tenant go-live  
- Weaponized or classified systems — only **architecture extensibility** for future regulated tenants under separate HITL programs  

---

## 12. Success criteria

1. Spec states **Makato product / AVN component / Malibu tenant** without ambiguity.  
2. Suite links to **Galaxy + EPS + Operator** are mandatory design elements.  
3. Enterprise verticals listed; policy packs recognized.  
4. A/V/N + linker + presence + continuity laws are product-level.  
5. Swarm dual-loop + mission contract documented.  
6. H1 batch first; H3 deferred explicitly.  
7. Grok preference for crown-jewel AVN/Operator invention documented with sovereignty rationale.  
8. P3 Malibu dogfood produces bindings + voice_by_scene after plan execution.  
9. Memory + CONTEXT-PORT + harness cross-link updated.  

---

## 13. Implementation sequence (post-approval)

1. Commit this design; update CONTEXT-PORT / MEMORY / session pointer.  
2. Write plan: P3 live linker + pointer emit + optional Galaxy edge stub + EPS fields.  
3. Execute P3 on Malibu film (catalog face timeline × Transcribe).  
4. P4 voice_match re-tag.  
5. Harness cross-link + mission pack stubs.  

---

## 14. Self-review (inline)

| Check | Result |
|-------|--------|
| Placeholders | None intentional; SageMaker GPU = ops later |
| Consistency | Presence law matches face-voice sub-spec; continuity hop/span from v6 |
| Scope | One plane design; live H3 and full FIF deferred |
| Ambiguity | Product vs tenant naming fixed; AVN vs suite peers fixed |
| Novel claim | Stress-test dogfood → enterprise AVN + suite fusion — explicit |

---

**Approved:** Principal 2026-07-11 (design B + suite/Galaxy/EPS/enterprise amendment + Grok sovereignty).  
**Next gate:** Implementation plan → P3 live dogfood.
