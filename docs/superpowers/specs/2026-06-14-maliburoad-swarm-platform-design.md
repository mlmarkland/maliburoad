# Malibu Road Swarm Platform — Design Spec

| Field | Value |
|-------|-------|
| **Date** | 2026-06-14 |
| **Status** | Draft — awaiting principal sign-off |
| **Owner** | Montgomery Markland |
| **Repo** | `C:\dev\maliburoad` · GitHub `mlmarkland/maliburoad` |
| **Canonical domain** | `montgomerymarkland.com` (GoDaddy → AWS) |
| **Redirect domain** | `maliburoadmovie.com` → 301 → `montgomerymarkland.com` (optional, TBD) |
| **GenAI + HITL addendum** | `2026-06-14-genai-hitl-placement-design.md` |
| **AWS account** | `100002491542` · `us-east-1` · **fully separated** from RINX |

---

## 1. Executive summary

**Malibu Road Swarm Platform** is an agentic marketing command system for the independent film *Malibu Road* (directed by Montgomery Markland). It maximizes **Total Addressable Market (TAM) reach** and converts awareness into **platform watches** and **review advocacy**.

The product has two surfaces:

| Surface | Audience | Job |
|---------|----------|-----|
| **Public Hub** (`montgomerymarkland.com`) | Film discovery audience | Trailer → smart watch router → Tubi/Amazon → review nudge |
| **Command Center** (`ops.montgomerymarkland.com`) | Principal + approved staff | Scorecard, TAM map, swarm missions, HITL approval queue |

**Architecture choice (approved):** Hub-first conversion engine (**B**) + platform-native algorithm optimization (**C**).

**Primary conversion metric (approved):** Balanced scorecard (**D**) with adjustable weights. Default: **60% Tubi** · **40% Amazon**. Review velocity (RT / Letterboxd / IMDb) is a **secondary track**, not blended into the default A+B score unless weights are changed.

**Deployment order:** Web hub + command center first · Native app second.

**Hard isolation:** This project is **unrelated** to RINX PAC (`C:\dev\rinx`). No shared code imports, databases, DNS zones, secrets, IAM roles, Terraform state, or deploy pipelines. Patterns may be **read-adapted** from RINX; RINX must never be modified or deployed from this repo.

---

## 2. Film context (marketing inputs)

### 2.1 Product

| Attribute | Detail |
|-----------|--------|
| **Title** | Malibu Road |
| **Director / writer / lead** | Montgomery Markland |
| **Runtime** | ~95 min (R) |
| **Genre** | Psychedelic thriller · neo-noir romance · mystery |
| **Logline** | UCLA psych professor + Hollywood starlet ingest LSD (New Year's Eve 1960); CIA mind-control experiment turns deadly — identity, sex, drugs, murder loop |
| **Comps cited by audience** | *Mulholland Drive*, *Fear and Loathing in Las Vegas*, *The Big Sleep*, *X-Files*, Lynch-adjacent indie |
| **Traction** | 20M+ trailer views · 92 countries · 17 languages · 500K+ unique viewers (target 1M) |
| **Distribution** | 23+ platforms; **Tubi** = lowest friction; **Amazon** = highest visibility |
| **Audience signal** | Cult discovery ("Tubi roulette"); polarizing — ambitious/cinematic lovers vs pacing/confusion detractors |
| **Controversy hook** | Banned in China, North Korea, Venezuela, Iran |

### 2.2 Conversion funnel

```
Awareness (20M trailers)
  → Hub visit (owned CTA, UTM attributed)
    → Platform click (Tubi 60% default · Amazon 40%)
      → Watch completion (proxy metrics)
        → Review + share (secondary track)
          → Sequel / merch / community (future)
```

**Core problem:** Massive top-of-funnel (trailer views) with a gap to watch completions and advocacy. The platform optimizes **trailer → watch**, not raw impressions.

### 2.3 TAM segments

| Segment ID | Description | Primary hook |
|------------|-------------|--------------|
| `psychedelic` | Psych culture, festivals, r/psychedelicrock | "First Americans on LSD — New Year's 1960" |
| `cult-indie` | Tubi roulette, Letterboxd lists, cult indie fans | "Lynch-adjacent cult discovery" |
| `neo-noir` | Mulholland Drive / Big Sleep searchers | "If you liked Mulholland Drive…" |
| `mkultra` | Conspiracy / true-story curious | "CIA mind control — the backstory" |
| `la-60s` | Hollywood golden-era nostalgia | "Malibu hotel, 1960 — the other side of Paradise" |
| `free-stream` | Tubi / Pluto / Xumo hunters | "Free on Tubi right now" |
| `intl` | 17-language / 92-country reach | Localized landing + platform routing |

---

## 3. Reference sites (design research)

### 3.1 Single-film `.film` hubs (visual / IA reference)

| Site | What to borrow |
|------|----------------|
| [americanriver.film](https://www.americanriver.film/) | Cinematic hero, minimal nav, trailer-first |
| [hope.film](https://www.hope.film/trailer/) | Trailer hierarchy (theatrical vs teaser) |
| [belowthebelt.film](https://www.belowthebelt.film/trailer) | Bold poster-led indie aesthetic |
| [outthere.film](https://www.outthere.film/trailer) | Documentary/indie trailer page pattern |
| [thestoryofeverything.film](https://www.thestoryofeverything.film/) | Clean single-purpose film site |
| [pavements.official.film](https://pavements.official.film/trailer) | Official subdomain pattern on `.film` |

**Pattern:** One job per page above the fold — **watch or trailer**. No studio-site bloat.

### 3.2 Distribution / smart-link reference

| Site | What to borrow |
|------|----------------|
| [JustWatch — Malibu Road](https://www.justwatch.com/us/movie/malibu-road) | Platform list by geo; rent vs free badges |
| [Filmhub smart link docs](https://help.filmhub.com/turn-your-film-into-revenue-with-one-smart-link) | Single smart link → best monetization path |
| [Tubi title page](https://tubitv.com/movies/703260/malibu-road) | Free-watch CTA copy; genre tags |
| YouTube `@Maliburoadmovie` | Existing audience; embed best-performing trailer cut |

**Pattern:** Malibu Road owns **one canonical smart router** — not a generic JustWatch clone, but **film-branded** with segment-aware copy.

### 3.3 Cult / community reference (Phase 2)

| Pattern | Reference |
|---------|-----------|
| Plot decoder / theory wall | Letterboxd review tone ("confusing but rewatchable") |
| Comp-title SEO landers | "Movies like Mulholland Drive free" long-tail pages |
| Review gateway | Rotten Tomatoes / Letterboxd deep links with talking points |

### 3.4 What we are NOT building

- Multi-film aggregator (JustWatch competitor)
- Social network
- VOD platform (we route to Tubi/Amazon, not host video long-term)
- RINX political tooling

---

## 4. Design principles

1. **One button to watch** — hero CTA routes to best platform for user geo/device.
2. **Score what matters** — default 60/40 Tubi/Amazon; reviews are advocacy, not noise in the primary score.
3. **Agents propose, humans publish** — no autonomous public posts without HITL approval.
4. **Own the funnel** — every outbound link carries UTM + segment ID for attribution.
5. **Walled from RINX** — separate everything in AWS; zero cross-project coupling.
6. **Web proves attribution before swarm scale** — Phase 0 hub + analytics before Bedrock spend.
7. **Cult-friendly** — lean into mystery, rewatch value, and "decode the plot" without dumbing down.

---

## 5. System architecture

### 5.1 High-level diagram

```
┌─────────────────────────────────────────────────────────────────┐
│  PUBLIC (Cloudflare)                                            │
│  maliburoad.film          maliburoadmovie.com ──301──► .film    │
│  ├─ Static hub (Pages)    trailer · comps · decoder · router    │
│  └─ Edge worker           geo detect · UTM inject · A/B hooks  │
└───────────────────────────────┬─────────────────────────────────┘
                                │ HTTPS
┌───────────────────────────────▼─────────────────────────────────┐
│  PRIVATE (AWS — maliburoad-* only)                              │
│  ops.maliburoad.film ──► Cloudflare Access / staff auth         │
│  api.maliburoad.film  ──► ECS: maliburoad-api (FastAPI)         │
│                                                                 │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │ DynamoDB    │  │ S3 assets    │  │ Aurora Serverless v2   │ │
│  │ campaigns   │  │ creatives    │  │ segments · events ·    │ │
│  │ utm/events  │  │ filmhub art  │  │ hitl jobs              │ │
│  └─────────────┘  └──────────────┘  └────────────────────────┘ │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ SWARM PLANE                                                 ││
│  │ Step Functions orchestrator                                 ││
│  │ ├─ Bedrock multi-agent (supervisor + role agents)           ││
│  │ ├─ Bedrock AgentCore runtime (production agent hosting)     ││
│  │ ├─ Strands Agents SDK (open-source agent logic, portable)   ││
│  │ ├─ Lambda tool workers (router, scout scrape, place queue)  ││
│  │ └─ SQS mission queue · EventBridge schedules                ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  RINX (C:\dev\rinx) — DO NOT TOUCH                              │
│  Separate VPC · IAM · secrets · state · domains                 │
└─────────────────────────────────────────────────────────────────┘
```

### 5.2 AWS isolation from RINX (same account, zero overlap)

| Resource | RINX prefix | Malibu Road prefix |
|----------|-------------|-------------------|
| VPC | `rinx-*` | `maliburoad-vpc` |
| ECS cluster | `rinx-*` | `maliburoad-cluster` |
| IAM roles | `rinx-*` | `maliburoad-*` |
| Secrets Manager | `rinx/*` | `maliburoad/*` |
| Terraform state | `infra/terraform/.../rinx` | `infra/terraform/.../maliburoad` |
| S3 buckets | `rinx-*` | `maliburoad-*` |
| Aurora | RINX voter DB | `maliburoad-analytics` (new cluster) |
| CloudWatch log groups | `/rinx/` | `/maliburoad/` |
| Bedrock agents | N/A (future RINX) | `maliburoad-swarm-*` |

**Rule:** No security group rules, peering, or shared RDS between projects.

### 5.3 Agentic swarm — recommended AWS stack

**Tier 1 — Orchestration (always on)**
- **Step Functions** — mission state machine: `scout → segment → craft → review_gate → place → measure`
- **SQS** — parallel agent work items with DLQ
- **EventBridge** — scheduled campaigns, scorecard rollups

**Tier 2 — Agent runtime (Phase 1+)**
- **Amazon Bedrock** — Claude for reasoning, content generation, segment scoring
- **Bedrock multi-agent collaboration** — supervisor routes to role agents (Scout, Craft, Router, Measure)
- **Amazon Bedrock AgentCore** — production hosting, tool auth, tracing, evaluations
- **Strands Agents SDK** — portable agent code; deploy to AgentCore or Lambda

**Tier 3 — Compute (as needed)**
- **ECS Fargate** — `maliburoad-api` (FastAPI), long-running workers
- **Lambda** — edge integrations, webhooks, lightweight tools
- **EC2** — only if AgentCore/ECS insufficient for custom scrape workers; prefer Lambda + Fargate first

**Not using (initially):** RINX `rinx-swarm-orchestrator` IAM, COG continuity, nocoDB on RINX Postgres.

### 5.4 Agent roles

| Agent | Responsibility | Tools |
|-------|----------------|-------|
| **Supervisor** | Decompose missions, assign workers, enforce spend caps | Step Functions, Bedrock |
| **Scout** | Find communities, comp-title searches, intl gaps | Web search APIs, Reddit/forum monitors (approved sources) |
| **Segment** | Classify prospects into TAM buckets; score intent | DynamoDB + Bedrock |
| **Craft** | Hooks, captions, 17-language variants, A/B copy | Bedrock, S3 creative library |
| **Router** | Optimal platform CTA per geo/device | Platform rules engine, JustWatch-style data |
| **Place** | Queue approved posts, email, micro-ads | SES, Pinpoint, ads APIs (HITL only) |
| **Measure** | UTM attribution, segment ROI, scorecard | Kinesis → Aurora, QuickSight |
| **Review** | Post-watch review nudges (ethical, non-spam) | SES templates, deep links |

### 5.5 HITL workflow (ported pattern from RINX PR-16)

```
agent completes draft
  → job status: pending_review
  → ops.maliburoad.film queue (principal reviews)
  → approved → place agent executes
  → rejected → archived with reason
```

**Never auto-publish** social posts, ads, or mass outreach without `committed` status.

---

## 6. Conversion scorecard

### 6.1 Default formula

```
ConversionScore = (W_tubi × Tubi_clicks) + (W_amazon × Amazon_clicks)

Default: W_tubi = 0.60, W_amazon = 0.40
```

Weights adjustable in command center; stored in `maliburoad/conversion-weights` secret or Aurora config row.

### 6.2 Event taxonomy

| Event | Source | Score impact |
|-------|--------|--------------|
| `hub_visit` | Hub pageview | Funnel top (no score) |
| `trailer_play` | Embedded player | Engagement signal |
| `platform_click_tubi` | Smart router | +0.60 weight unit |
| `platform_click_amazon` | Smart router | +0.40 weight unit |
| `review_click_rt` | Review gateway | Secondary track |
| `review_click_letterboxd` | Review gateway | Secondary track |
| `review_click_imdb` | Review gateway | Secondary track |

### 6.3 UTM schema

```
utm_source   = segment_id (psychedelic, cult-indie, …)
utm_medium   = swarm | organic | social | email
utm_campaign = mission_id
utm_content  = hook_variant (a/b)
```

---

## 7. Public hub — page architecture

### 7.1 Phase 0 pages (MVP)

| Route | Purpose |
|-------|---------|
| `/` | Hero trailer + **Watch Now** smart router + social proof |
| `/watch` | Platform picker fallback (manual selection) |
| `/about` | Director statement, cast, MK-Ultra context |
| `/decode` | Plot decoder / theory wall (SEO + cult engagement) |
| `/like/:comp` | Comp-title landers (`mulholland-drive`, `fear-and-loathing`, …) |
| `/review` | Review gateway (RT, Letterboxd, IMDb) |
| `/llms.txt` | LLM/search discoverability |

### 7.2 Smart watch router logic

```
1. Detect geo (CF-IPCountry) + device (mobile → Tubi app deep link if possible)
2. Load platform availability table (per country)
3. Default US: Tubi free (60% weighted CTA primary button)
4. Secondary CTA: Amazon rent
5. Log platform_click_* with UTM
6. 302 redirect to deep link
```

### 7.3 Visual direction

- Noir / psychedelic 1960s palette (Malibu at night, neon, film grain)
- Filmhub onesheet assets as source (`OneDrive/.../Filmhub Onesheets/`)
- Trailer embed: best-performing cut from 20M view data
- Mobile-first (Tubi audience skews mobile/CTV discovery)

---

## 8. Command center — ops architecture

| Module | Function |
|--------|----------|
| **Scorecard** | Live conversion score, weight sliders, segment breakdown |
| **TAM map** | Segment size × conversion × cost heatmap |
| **Mission board** | Active swarm missions and agent status |
| **HITL queue** | Draft review, approve/reject, bulk actions |
| **Creative library** | Posters, clips, captions by segment |
| **Analytics** | QuickSight or embedded charts (UTM funnel) |

**Auth:** Cloudflare Access + staff API key (`maliburoad/staff-api-key`). No public indexing (`robots: noindex`).

---

## 9. Repository layout (planned)

```
C:\dev\maliburoad\
├── AGENTS.md                 # Grok/Cursor rules
├── docs/
│   ├── CONTEXT-PORT.md       # Session bootstrap
│   └── superpowers/
│       ├── specs/            # This file
│       └── plans/            # Implementation plans (next step)
├── hub/                      # Public static site source
├── services/
│   └── api/                  # FastAPI (router, events, HITL, swarm hooks)
├── services/
│   └── swarm/                # Agent definitions (Strands / Bedrock)
├── infra/
│   └── terraform/            # maliburoad-only state
├── scripts/                  # build-deploy, smoke tests
└── assets/                   # Filmhub art (copied, not symlinked)
```

---

## 10. Patterns ported from RINX (read-only reference)

| RINX artifact | Malibu Road adaptation |
|---------------|------------------------|
| `staff_ops` HITL | `campaign_ops` — job review/commit |
| `segment_engine` | `audience_segment_engine` — film TAM not voters |
| `build-deploy.mjs` | `build-hub.mjs` — own bundle |
| `agency-ab.js` | `hook-ab.js` — copy variant testing |
| `llms.txt` | Film-specific LLM discovery file |
| Terraform ECS module | New module, new state file |
| FastAPI + static split | Same pattern, new codebase |

**Forbidden:** Any copy-paste of voter SQL, FEC copy, Anedot webhooks, COG, `api.rinx.win` URLs, or RINX secrets.

---

## 11. Phased delivery

| Phase | Scope | Exit criteria |
|-------|-------|---------------|
| **0** | Repo scaffold, hub MVP, smart router, UTM logging, creative/place stubs | Click attribution works on staging |
| **1** | Command center stub, scorecard, HITL queue + **Approve & Push** | Principal can approve/reject and queue placement |
| **1b** | GenAI transform workers (image/caption), X + SES + Telegram adapters | First HITL bundle publishes to 3 channels |
| **2** | Scout + Craft agents (Bedrock), Aurora events | Agents propose segment hooks |
| **3** | Place + Measure agents, A/B hooks, intl routing | Scorecard drives mission priority |
| **4** | Platform-native optimization lane (Amazon/Tubi SEO) | Measurable lift vs baseline |
| **5** | Native app (push, watch party, clip drops) | Web funnel proven |

---

## 12. Domain & DNS plan

| Domain | Role |
|--------|------|
| `montgomerymarkland.com` | Canonical public hub (Malibu Road primary) |
| `www.montgomerymarkland.com` | 301 → apex |
| `ops.montgomerymarkland.com` | Command center (CF Access or Cognito) |
| `api.montgomerymarkland.com` | API (API Gateway custom domain) |
| `maliburoadmovie.com` | Optional 301 → `montgomerymarkland.com` (TBD) |

**Registrar:** GoDaddy (held). **Hosting:** AWS account `100002491542` (unified).

### 12.1 Hosting recommendation (free → scale)

| Layer | Service | Cost profile |
|-------|---------|--------------|
| Hub static | S3 + CloudFront | Pennies at low traffic; scales with CDN |
| API | Lambda + API Gateway HTTP | Free tier → pay per request |
| Events | DynamoDB on-demand | Free tier → pay per read/write |
| Creatives | S3 + Bedrock (Phase 1b) | Storage cheap; model pay-per-use |
| Email | SES | \$0.10/1k emails |
| Ops | CloudFront + S3 or CF Access | Minimal pre-launch |

**Why AWS over Cloudflare-only:** Keeps swarm plane, creatives, events, and API in one IAM/VPC/account. Cloudflare can sit in front later as CDN/WAF without moving origin.

**Alternative:** Cloudflare Pages (hub) + Workers (edge) free tier — good for hub-only, but splits stack from Lambda/DynamoDB.

### 12.2 GoDaddy → AWS cutover steps

1. **ACM certificate** (us-east-1): Request `montgomerymarkland.com` + `www.montgomerymarkland.com` + `api.montgomerymarkland.com` (DNS validation).
2. **CloudFront distribution** → S3 website origin `maliburoad-hub-static-{account}`; attach ACM cert; enable HTTPS redirect.
3. **API Gateway custom domain** → `api.montgomerymarkland.com` → existing HTTP API; ACM cert on regional endpoint.
4. **GoDaddy DNS:**
   - `@` (apex): ALIAS/ANAME to CloudFront **or** forward to `www` (GoDaddy lacks ALIAS — use `www` as primary + forward apex).
   - `www` CNAME → `d1234abcd.cloudfront.net`
   - `api` CNAME → API Gateway domain target
   - `ops` CNAME → ops distribution (Phase 1)
5. **Deploy:** `MALIBUROAD_CANONICAL_URL=https://montgomerymarkland.com npm run deploy:aws`
6. **Smoke:** `curl -I https://montgomerymarkland.com` · `/health` on api subdomain

**Phase 0 without DNS:** `MALIBUROAD_CANONICAL_URL` env var; staging on S3 website URL.

---

## 13. GitHub

- **Org/user:** `mlmarkland`
- **Repo:** `maliburoad` (documentation, spec, future code)
- **Visibility:** Private recommended until hub is public-ready

---

## 14. Open decisions (post sign-off)

| Item | Default recommendation |
|------|------------------------|
| QuickSight vs embedded charts | Start embedded in ops UI; QuickSight when data volume warrants |
| Meta/Google paid ads API | Phase 3; HITL required |
| nocoDB staff plane | Defer; build minimal HITL in ops UI first (RINX nocoDB paused anyway) |
| Native app framework | React Native or Flutter — decide at Phase 5 |

---

## 15. Sign-off checklist

- [ ] Principal approves B+C architecture
- [ ] Principal approves 60/40 default scorecard
- [ ] Principal confirms RINX isolation rules
- [ ] Principal registers `maliburoad.film` + `maliburoadmovie.com`
- [ ] Principal opens Cursor in `C:\dev\maliburoad` for implementation sessions

**Next step after sign-off:** Invoke `writing-plans` skill → `docs/superpowers/plans/2026-06-14-maliburoad-phase-0-plan.md`