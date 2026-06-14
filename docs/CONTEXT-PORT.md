# Malibu Road — Context port for new sessions

**Updated:** 2026-06-14  
**Repo:** `C:\dev\maliburoad`  
**GitHub:** `https://github.com/mlmarkland/maliburoad`  
**Branch:** `pr-11-fan-catalog-design`  
**Latest session:** `019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b` — see `docs/sessions/LATEST-SESSION.json`

**Bootstrap:** Run `/maliburoad-bootstrap` in Grok, or load skill `.grok/skills/maliburoad/SKILL.md`.

---

## Bootstrap prompt for new session

```
You are working on the Malibu Road Swarm Platform — agentic marketing for the
independent film Malibu Road (director: Montgomery Markland). This is NOT RINX.

Read these first (in order):
1. C:\dev\maliburoad\AGENTS.md
2. C:\dev\maliburoad\docs\CONTEXT-PORT.md
3. C:\dev\maliburoad\infra\LATEST-STATUS.json
4. C:\dev\maliburoad\docs\sessions\LATEST-SESSION.json
5. C:\dev\maliburoad\docs\superpowers\plans\2026-06-14-fan-catalog-ingest-studio-workflows-plan.md

Hard rules:
- Repo root: C:\dev\maliburoad ONLY. Never edit C:\dev\rinx or deploy to rinx.win.
- RINX is a separate closed Political SuperPAC project. Zero shared imports, DBs,
  secrets, IAM, Terraform state, or DNS with RINX.
- AWS account 100002491542, us-east-1. All resources prefixed maliburoad-*.
- Canonical domain: montgomerymarkland.com (live). API: api.montgomerymarkland.com.
- Conversion scorecard default: 60% Tubi / 40% Amazon.
- HITL before any public outreach. Run commands yourself.
- Always full-bundle deploy (scripts/deploy-aws.ps1); no partial S3 uploads.

Current step: PR-11 fan catalog — PR-11d (studio UI) done; next PR-11e (thumbs polish)
or PR-11f (ops catalog). Mezzanine pipeline complete (886 scenes, 98 min HLS).

Say: "Continue Malibu Road PR-11 — [task]"
```

---

## What this project is

**Malibu Road Swarm Platform** converts trailer awareness into platform watches (Tubi/Amazon) and review advocacy via:

1. **Public hub** (`www.montgomerymarkland.com`) — watch router, SEO, decode ritual, fan studio
2. **Command center** (`ops.montgomerymarkland.com`) — scorecard, TAM map, HITL queue
3. **AWS swarm plane** — Bedrock multi-agent + AgentCore + Step Functions (`maliburoad-*` only)

---

## Where we are (2026-06-14)

| Item | Status |
|------|--------|
| Hub + API + Ops | **Live** on `montgomerymarkland.com` |
| Fan Studio (PR-10) | Template-first studio shipped |
| PR-11 mezzanine pipeline (PR-11i) | **Complete** — Drive → MediaConvert HLS → scene detect → catalog refresh |
| Fan catalog | 886 scenes, ~98 min mezzanine, stills + onesheets in S3 |
| Catalog API (PR-11c) | `/fan/catalog`, `/presets`, `/assets`, `/assets/{id}/thumb`, job resolver |
| Studio dual workflow (PR-11d) | **Complete** — Quick (3 lanes) + Custom (gallery tabs) deployed |
| Next | PR-11e thumbs/timeline · PR-11f ops catalog · PR-11g decoder · PR-11h gen adapters |

### Live URLs

| Surface | URL |
|---------|-----|
| Hub | https://www.montgomerymarkland.com |
| Fan Studio | https://www.montgomerymarkland.com/studio.html |
| API | https://api.montgomerymarkland.com |
| Ops | https://ops.montgomerymarkland.com |

### Key S3 paths (creatives-source bucket)

| Path | Contents |
|------|----------|
| `fan/film/source/MalibuRoad_MotionPicture.mp4` | 7.64 GB source |
| `fan/film/mezzanine/` | 1080p24 HLS (~1,013 segments, master.m3u8) |
| `fan/film/scenes.json` | 886 auto-detected scenes |
| `fan/stills/`, `fan/onesheets/` | Principal stills + one-sheets |
| `fan/thumbs/` | WebP thumbs for studio gallery |

### Mezzanine pipeline scripts

| Script | Purpose |
|--------|---------|
| `scripts/deploy-mezzanine-pipeline.ps1` | Deploy Step Functions + Fargate + Lambdas |
| `scripts/start-cloud-mezzanine.ps1` | Start ingest (`-SkipDriveIngest`, `-SkipMediaConvert`, `-NoWait`) |
| `scripts/deploy-aws.ps1` | Full hub + API + ops deploy |

---

## PR-11 roadmap (fan catalog + studio)

**Design:** `docs/superpowers/specs/2026-06-14-fan-catalog-ingest-studio-workflows-design.md`  
**Plan:** `docs/superpowers/plans/2026-06-14-fan-catalog-ingest-studio-workflows-plan.md`

```
PR-11a (schema + ingest) ─► PR-11b (scenes + assets) ─► PR-11c (catalog API)
  ├─ PR-11d studio Quick/Custom UI          ✅ done (commit 6d6face)
  ├─ PR-11e thumbs + timeline slice UI      ○ next
  ├─ PR-11f ops/catalog.html + BYOK         ○ planned
  └─ PR-11g decoder UX                      ○ planned
        └─ PR-11h gen adapters + webhooks
              └─ PR-10d FFmpeg extract worker
```

---

## AWS isolation quick reference

| Malibu Road | Never use |
|-------------|-----------|
| `maliburoad-*` prefix | `rinx-*` anything |
| `maliburoad-creatives-source-100002491542` | RINX S3 buckets |
| `api.montgomerymarkland.com` | `api.rinx.win` |
| `ops.montgomerymarkland.com` | `ops.rinx.win` |

---

## Restart instructions

1. `File → Open Folder → C:\dev\maliburoad`
2. Checkout branch: `git checkout pr-11-fan-catalog-design`
3. New Grok chat → `/maliburoad-bootstrap` or paste bootstrap prompt above
4. Agent reads `infra/LATEST-STATUS.json` + `docs/sessions/LATEST-SESSION.json`

Do **not** open `C:\dev\rinx` as workspace for this project.

### Recover a crashed session

Grok transcript (local, not in repo):

```
C:\Users\19727\.grok\sessions\C%3A%5Cdev%5Cmaliburoad\019ec6a0-5ae5-7bc0-9e2e-02d2cbbdb18b\updates.jsonl
```

Repo session summary: `docs/sessions/2026-06-14-pr11-mezzanine-studio.md`

---

## Do not commit

- `services/lambda/mezzanine_*/boto3*` (pip install debris)
- `infra/godaddy-swagger.json`, `infra/mezzanine-pipeline/LATEST-DEPLOY.json` (local deploy artifacts)