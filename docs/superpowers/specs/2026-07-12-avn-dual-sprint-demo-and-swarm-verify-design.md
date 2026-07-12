# Design: Dual sprint C — Layperson voice proof + Swarm Stage 1 verify (Malibu)

**Date:** 2026-07-12  
**Status:** Approved (Principal)  
**Product:** Makato · **Component:** AVN · **Tenant dogfood:** `malibu_road`  
**Authority:** Brainstorm session C — demo-first + Swarm Stage 1 in parallel, hard scope freeze

---

## 1. Goals and success criteria

| Goal | Success (Principal can check without AWS console) |
|------|-----------------------------------------------------|
| **Demo** | Open one local HTML file. See faces (or clear names), read plain English, play short audio; conclusion: “This voice is Raymond Forrester.” |
| **Swarm Stage 1** | One command (or CI) produces a **pass/fail report** for Malibu AVN laws + health; Principal can read a short English summary file |

**Cardinal alignment:** Perception proof supports “beat the NLE”; Stage 1 verify loop advances **96% agentic** without requiring Principal click-paths for health checks.

---

## 2. Scope freeze

### In scope

1. Layperson **“Who is talking?”** demo (scene-054) + one-command generator  
2. Swarm **Stage 1**: sense → verify → report (no catalog mutation)  
3. Principal pack script that runs both and prints two artifact paths  
4. Optional ECAPA cost note / idle delete flag (default: leave endpoint as-is)

### Out of scope

- Multi-agent role mesh / unattended act loop (Stage 3–4)  
- Marketing `swarm_supervisor` go-live  
- Hosting consolidation (GoDaddy/Spaceship → Cloudflare)  
- Generative movie version beyond cut-list v0  
- New SageMaker/DLC rebuilds unless demo is blocked by endpoint failure (then research-before-redeploy)  
- RINX or other tenants  

---

## 3. Demo architecture (“Who is talking?”)

### Story spine (fixed)

1. This is a moment from *Malibu Road* (scene-054).  
2. You can **see Dorothy Crowder**.  
3. You may **not see Raymond Forrester**, but you can **hear** him.  
4. Makato listened and concluded: **this voice is Raymond Forrester**.  
5. Presence law in plain English: *off-screen voice still counts as present*.

### Data flow

```
Film evidence (existing pointers + ASR windows)
  → short WAV (~5–10s) for Raymond at scene-054
  → ECAPA endpoint maliburoad-voice-embed (preferred)
  → JSON { character, confidence, mode, scene_id }
  → static HTML report + LATEST-VOICE-DEMO.json
```

### Choices

| Piece | Decision |
|-------|----------|
| Scene | **054** only (Dorothy face + Raymond voice already in enrich) |
| Stills | Char-ref / scene thumb if available; else large typographic names |
| Audio | Extract short clip via local ffmpeg (`scripts/tools/ffmpeg` or PATH); **never** full feature m4a to endpoint |
| Match | Live ECAPA if endpoint InService; fallback modes must be **labeled in plain English** on the page (never silent theater) |
| Output HTML | `infra/green/demo/avn-voice-who-is-talking.html` |
| Output pointer | `infra/green/LATEST-VOICE-DEMO.json` |
| Generator | `scripts/demo-voice-who-is-talking.ps1` (or `.py` helper + thin PS1 wrapper) |

### HTML page sections (required)

1. What you’re looking at  
2. What you can hear (native `<audio controls>`)  
3. What Makato concluded  
4. Why it matters (presence = face ∨ voice ∨ …)  
5. Optional: link to Operator AVN Desk `https://operator.marklandmakato.one/avn?tenant=malibu_road`

### Failure modes

| Condition | Behavior |
|-----------|----------|
| ECAPA down / invoke fail | Page shows clear “could not complete voice check” + mode; non-zero exit optional with `-Strict` |
| No usable film window | Do **not** fake film audio; fail demo incomplete or offer separate “tech tone check” page labeled **not the film** |
| Payload too large | Clip must be short; reject before invoke |

---

## 4. Swarm Stage 1 — verify loop

### Honest target

Closed **verify + report** loop. Not unattended multi-agent. Not catalog auto-act.

```
sense → verify laws → write machine + human reports
         act_skipped = true
```

### Sense (hybrid)

1. **Preferred:** live green API health / dogfood signals when operator token available  
2. **Always:** local Malibu pointers via existing `malibu_avn_health` / `load_malibu_pointers`  
3. Galaxy dual-write: if easy, note presence of corporate-ops edge URI or last emit pointer  

### Verify laws (hard fail)

| Law | Pass condition |
|-----|----------------|
| bind_rate | ≥ 0.8 |
| scene-054 cast | No Sally Dorsey |
| scene-054 Dorothy | face evidence present |
| scene-054 Raymond | voice evidence present |
| pointers | identity_bindings + scene_tag_enrich + transcript present |

Packs retained as config SSOT:

- `markland-makato-harness/config/mission-packs/avn-perception-verify.json`  
- `markland-makato-harness/config/mission-packs/avn-identity-improve.json`  

### Outputs

| Artifact | Path |
|----------|------|
| Machine | `markland-makato-harness/infra/LATEST-AVN-SWARM-VERIFY.json` |
| Human | `markland-makato-harness/docs/handoff/AVN-SWARM-VERIFY-READABLE.md` (or `infra/` if preferred for agents) |
| EPS | Reuse `malibu_avn_health` / EPS snapshot fields so Operator `avn_status` stays consistent |

### Runner

- Extend dry-run path: `scripts/run-avn-swarm-verify.py` (or `run-avn-mission-pack-dry.py --stage1`)  
- `act_skipped: true` always in Stage 1  
- Exit code 0 = all laws pass; non-zero = fail (CI-friendly)

### CI

- Reuse existing `dogfood-avn-desk.ps1` / harness `avn-dogfood-live`  
- Stage 1 verify may be invoked from same job or a sibling step; no new secret classes  

### Stage 1 exit criteria

Every morning (or on demand): Malibu AVN health proven **without** opening AWS console or guessing from chat.

---

## 5. Principal pack (one command)

```powershell
# From either repo with paths resolved — preferred entry in maliburoad or harness:
pwsh scripts/run-dual-sprint-c.ps1
# Prints:
#   VERIFY: <path to READABLE.md>  PASS|FAIL
#   DEMO:   <path to avn-voice-who-is-talking.html>
```

Optional: `-DeleteEndpoint` after demo (default off — cost is Principal choice).

---

## 6. Implementation order

1. Swarm Stage 1 runner + machine JSON + readable MD  
2. Demo: window/clip resolve → ECAPA invoke → HTML + `LATEST-VOICE-DEMO.json`  
3. Dual pack script wiring both  
4. Smoke once; document ECAPA cost  

**Doctrine:** research-before-redeploy if endpoint/image fails; no thrash rebuilds.

---

## 7. Non-goals (restate)

Multi-agent mesh · marketing swarm live · hosting merge · generative re-version · silent demo theater  

---

## 8. Future stages (not this sprint)

| Stage | Meaning |
|-------|---------|
| 2 | Propose-only packs to Operator / EPS HITL |
| 3 | Narrow auto-act (e.g. galaxy re-emit only) |
| 4 | Multi-agent roles + marketing supervisor |

---

## 9. References

- Cardinal: `docs/CARDINAL-RULES.md`  
- ECAPA research: `infra/sagemaker/voice-embed/RESEARCH-NOTES.md`  
- Mission packs: harness `config/mission-packs/avn-*.json`  
- Dry-run: harness `scripts/run-avn-mission-pack-dry.py`  
- Desk: `docs/superpowers/specs/2026-07-11-avn-desk-v1-design.md`  
- Swarm honesty: session `agentic.note` — packs + CI exist; unattended multi-agent not yet operational  

---

## 10. Approval

- Brainstorm approaches: **C** (dual sprint)  
- Design sections: Principal **approve** 2026-07-12  
- Next: implementation plan via writing-plans after Principal reviews this file  
