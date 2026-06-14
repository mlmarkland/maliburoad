# Malibu Road — Context port for new sessions

**Generated:** 2026-06-14 (design spec bootstrap)  
**Repo:** `C:\dev\maliburoad`  
**GitHub:** `https://github.com/mlmarkland/maliburoad`  
**Use:** Open Cursor in this folder. Paste the [bootstrap prompt](#bootstrap-prompt-for-new-session) into a fresh Grok session.

---

## Bootstrap prompt for new session

```
You are working on the Malibu Road Swarm Platform — agentic marketing for the
independent film Malibu Road (director: Montgomery Markland). This is NOT RINX.

Read these first:
- C:\dev\maliburoad\AGENTS.md
- C:\dev\maliburoad\docs\CONTEXT-PORT.md (this file)
- C:\dev\maliburoad\docs\superpowers\specs\2026-06-14-maliburoad-swarm-platform-design.md

Hard rules:
- Repo root: C:\dev\maliburoad ONLY. Never edit C:\dev\rinx or deploy to rinx.win.
- RINX is a separate closed Political SuperPAC project. Zero shared imports, DBs,
  secrets, IAM, Terraform state, or DNS with RINX.
- Patterns may be READ from C:\dev\rinx for inspiration; always reimplement clean
  in maliburoad. Never symlink or submodule rinx.
- AWS account 100002491542, us-east-1. All resources prefixed maliburoad-*.
  New VPC, IAM roles, Secrets (maliburoad/*), Terraform state, ECS cluster.
- Canonical domain: maliburoad.film. Redirect: maliburoadmovie.com → .film (TBD register).
- Conversion scorecard default: 60% Tubi / 40% Amazon. Review velocity = secondary track.
- Architecture: Hub-first (B) + platform-native optimization (C). Web first, native app later.
- Agents propose, humans publish (HITL). No auto-public outreach.
- Run commands yourself. Do not hand the user runbooks unless blocked on auth.
- Design spec is approved path; next work is Phase 0 implementation plan then hub MVP.

Film facts:
- 20M+ trailer views, 92 countries, 17 languages, 500K+ viewers (target 1M)
- Tubi = easiest watch; Amazon = highest visibility; 23+ platforms total
- Genre: psychedelic thriller / neo-noir / MK-Ultra-adjacent mystery
- Comps: Mulholland Drive, Fear and Loathing, Lynch-adjacent cult indie
```

---

## What this project is

**Malibu Road Swarm Platform** converts trailer awareness into platform watches (Tubi/Amazon) and review advocacy via:

1. **Public hub** (`maliburoad.film`) — trailer, smart watch router, comp-title SEO, plot decoder
2. **Command center** (`ops.maliburoad.film`) — scorecard, TAM map, swarm missions, HITL queue
3. **AWS swarm plane** — Bedrock multi-agent + AgentCore + Step Functions (maliburoad-* only)

---

## Where we are (2026-06-14)

| Item | Status |
|------|--------|
| Brainstorming | Complete |
| Design spec | Written — awaiting principal sign-off |
| GitHub repo | `mlmarkland/maliburoad` |
| Domain | TBD — register `maliburoad.film` + `maliburoadmovie.com` |
| Code | Not started — Phase 0 next |
| RINX | Untouched — separate project |

---

## AWS isolation quick reference

| Malibu Road | Never use |
|-------------|-----------|
| `maliburoad-vpc` | `rinx-*` VPC |
| `maliburoad-cluster` (ECS) | RINX ECS services |
| `maliburoad/*` secrets | `rinx/*` secrets |
| `maliburoad-analytics` (Aurora) | RINX voter Aurora |
| `api.maliburoad.film` | `api.rinx.win` |
| `ops.maliburoad.film` | `ops.rinx.win` |

---

## Restart instructions

**Yes — restart Grok/Cursor in `C:\dev\maliburoad`.**

1. Register domains when ready (Cloudflare recommended).
2. `File → Open Folder → C:\dev\maliburoad`
3. New Grok chat → paste bootstrap prompt above
4. Say: "Continue Malibu Road — implement Phase 0 per design spec"

Do **not** open `C:\dev\rinx` or `C:\Users\19727` as workspace for this project.

**Optional alias:** `C:\dev\malibu` is fine if you prefer a short path — but pick one canonical folder and stick to it. This repo uses `C:\dev\maliburoad`.