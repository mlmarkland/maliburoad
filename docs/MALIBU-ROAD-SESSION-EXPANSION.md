# Malibu Road Session Expansion

Reference for expanding Grok Composer / Cursor agent capabilities around **memory**, **background elaboration**, **design consolidation**, and related tooling — inside and outside the Malibu Road repo.

**Audience:** Principal + agents resuming work on `C:\dev\maliburoad`  
**Last updated:** 2026-06-21 (post conversion wave 1)  
**Related:** `AGENTS.md` · `docs/CONTEXT-PORT.md` · `docs/sessions/LATEST-SESSION.json` · `/maliburoad-bootstrap`

---

## Executive summary

Three layers stack together:

| Layer | Role | Malibu Road status |
|-------|------|-------------------|
| **Grok cross-session memory** | Fuzzy recall, session residue, auto-consolidation | **Not enabled** (`[memory]` absent from `~/.grok/config.toml`) |
| **Repo-native memory** | Authoritative design, deploy truth, PR plans | **Strong** — bootstrap skill, session pointers, superpowers specs |
| **Elaboration proxies** | Parallel design/review/implementation without idle cognition | **Available** — subagents, `/design`, `/review`, `/best-of-n`, `/loop` |

**Highest leverage:** Enable Grok `[memory]` and pair it with existing repo bootstrap. Use Grok memory for preferences and debugging patterns; keep git docs as source of truth for architecture and deploy state.

---

## 1. Grok cross-session memory

Memory is **experimental and disabled by default**. When enabled, Grok stores markdown under `~/.grok/memory/` and indexes it with hybrid FTS + vector search.

### Layout

| Path | Scope |
|------|-------|
| `~/.grok/memory/MEMORY.md` | Global — cross-project preferences |
| `~/.grok/memory/<project-slug>-<hash8>/MEMORY.md` | Workspace — repo-specific conventions |
| `~/.grok/memory/<project-slug>-<hash8>/sessions/` | Per-session summaries and logs |

Clones and worktrees of the same `origin` remote share one workspace memory directory.

### Enable

```toml
# ~/.grok/config.toml
[memory]
enabled = true

[memory.dream]
enabled = true
min_hours = 4
min_sessions = 3
```

Alternatives:

- `GROK_MEMORY=1` or `grok --experimental-memory` (per session)
- `/memory on` (mid-session toggle; does not persist to config)

Disable override: `--no-memory` or `GROK_MEMORY=0` (absolute highest priority).

### Commands

| Command | Requires memory enabled? | Purpose |
|---------|--------------------------|---------|
| `/remember [note]` | No (write); search needs memory on | Curated fact → `MEMORY.md` with confirm panel |
| `/flush` | Yes | LLM summary of current session → searchable log |
| `/dream` | Yes | **Consolidation** — merge/dedupe session fragments into topics |
| `/memory` | Yes (browse); toggle works either way | Browse, preview, delete session files, toggle on/off |

### Automatic behavior

- **Session end:** Lightweight metadata summary (topics from user prompts; no LLM). Skipped for trivial sessions.
- **Pre-compaction flush:** `[compaction.memory_flush]` — saves knowledge before context trim (default on).
- **Post-compaction:** Memory search recovers relevant discarded context.
- **First-turn injection:** `[memory.initial_injection]` — relevant memory injected at session start.
- **Auto-dream:** On session end when `min_hours` + `min_sessions` gates pass (default 4h, 3 sessions).

### Search tuning (optional)

```toml
[memory.search.temporal_decay]
enabled = true
half_life_days = 7.0   # session logs decay; workspace/global exempt

[memory.search]
vector_weight = 0.7
text_weight = 0.3
min_score = 0.35
```

### Naming: `/dream` is not creative visioning

Grok’s `/dream` **reorganizes stored memory** — it does not run north-star product imagination. For creative elaboration use `/design`, brainstorming skill, subagents, or a **custom** slash command (e.g. `/maliburoad-vision`).

### Composer caveat

`/flush`, `/dream`, and `/memory` require memory enabled per Grok docs. In Cursor Composer, slash-command availability may differ from the Grok TUI. If a command does not autocomplete, enable memory in config or invoke memory tools through natural language once indexing is on.

### Current environment (2026-06-21)

- `~/.grok/config.toml`: `grok-composer-2.5-fast`, MCP plugins enabled, **no `[memory]` section**
- No `~/.grok/memory/` directory observed yet

---

## 2. Repo-native memory (Malibu Road)

Git-auditable, team-shareable memory. Composer loads this via `AGENTS.md`, skills, and bootstrap.

| Artifact | Role |
|----------|------|
| `AGENTS.md` | Hard constraints, current step, deploy rules |
| `docs/CONTEXT-PORT.md` | Portable state snapshot |
| `docs/sessions/LATEST-SESSION.json` | Machine pointer: `nextStep`, spec paths, CI, `grokTranscript` |
| `docs/sessions/*.md` | Human-readable session handoffs |
| `docs/superpowers/specs/*.md` | Design memory (e.g. conversion phase rev 4) |
| `docs/superpowers/reviews/*.md` | Code review artifacts |
| `infra/green/LATEST-STATUS.json` | Prod infrastructure truth |
| `.grok/skills/maliburoad/SKILL.md` | `/maliburoad-bootstrap` procedural load |
| `.grok/skills/full-throttle/SKILL.md` | Full-tempo execution doctrine |

### Bootstrap sequence (`/maliburoad-bootstrap`)

1. `AGENTS.md`
2. `docs/CONTEXT-PORT.md`
3. `docs/sessions/LATEST-SESSION.json`
4. UX + conversion phase specs
5. `summaryFile` / `BOOTSTRAP-*` if resuming interrupted work

Report: branch, last commit, `nextStep`, live URLs.

### Session transcripts

`LATEST-SESSION.json` → `grokTranscript` points at full logs:

`~/.grok/sessions/<workspace-encoded>/<session-id>/updates.jsonl`

Use for crash recovery; separate from Grok memory indexing.

### Principle

**Repo docs = authoritative.** Grok memory = personal workflow residue and fuzzy recall. Never let experimental memory override committed design specs or `LATEST-STATUS.json`.

---

## 3. Elaboration without background dreaming

No tool today provides continuous idle cognition inside Cursor. Closest equivalents:

### Subagents and skills

| Tool | Use |
|------|-----|
| `Task` / `spawn_subagent` | Isolated context for research, implement, review |
| `/design` | Design-doc-writer ↔ reviewer loop → consensus + PR DAG |
| `/implement` | Implement ↔ multi-reviewer loop until zero issues |
| `/review` | Reviewer subagent on local diff, branch, or GitHub PR |
| `/best-of-n` | N parallel implementations in worktrees; pick winner |
| `/execute-plan` | Topological PR DAG execution with worktree isolation |
| `/check-work` | Verifier subagent on diffs + tests |

On-demand elaboration, not background consolidation.

### Background and periodic automation

| Mechanism | Behavior |
|-----------|----------|
| `background: true` on terminal | Long builds/tests/servers without blocking chat |
| `/loop [interval] <prompt>` | Recurring agent turns; fires immediately, then repeats |
| `monitor` tool | Stream filtered stdout/stderr lines as notifications |
| `scheduler_create` | Lower-level API; `/loop` is a wrapper |
| `Ctrl+G` (TUI) | Send foreground command to background |
| `Ctrl+B` (TUI) | Tasks pane — subagents, background jobs, loops |

#### `/loop` limits

- Interval: `60s` minimum, `Nm`, `Nh`, `Nd`
- Max **50** active scheduled tasks
- Auto-expire after **7 days**
- Each firing = **new agent turn** (consumes context + model)
- `durable: false` by default — **does not survive session close** unless set via scheduler API

### Hooks

Locations: `~/.grok/hooks/*.json`, `<project>/.grok/hooks/*.json`, Cursor/Claude compat paths.

| Event | Malibu Road idea |
|-------|------------------|
| `SessionStart` | Echo `nextStep` + `lastCommit` from `LATEST-SESSION.json` |
| `PostToolUse` | Audit log of deploy/test commands |
| `PreToolUse` | Block `rinx` paths or partial hub uploads |

Project hooks require trust entry in `~/.grok/trusted-hook-projects`.

### Session continuity

| Command | Use |
|---------|-----|
| `/resume` | Load prior session from disk |
| `/fork` | Branch conversation for speculative design |
| `/compact [keep …]` | Compress history; pair with `/flush` before long sessions end |
| `/export` | Archive conversation |

---

## 4. MCP plugins as extended memory

Installed in `~/.grok/config.toml`: cloudflare, chrome-devtools-mcp, sentry, superpowers, vercel, mongodb, firecrawl.

| MCP | Memory-like role |
|-----|------------------|
| **Firecrawl** | Web search/scrape → structured external knowledge |
| **Chrome DevTools** | Live prod truth — LCP, a11y, network |
| **MongoDB** | Structured query if ops data lives in Atlas |
| **Sentry** | Cross-deploy incident memory |
| **Vercel** | Deployment/env (secondary for AWS-primary hub) |

Ground answers in live state; do not replace `LATEST-SESSION.json` or design specs.

---

## 5. Cursor-side (outside Grok)

| Feature | Role |
|---------|------|
| Project rules (`AGENTS.md`, `.cursor/rules`) | Always-injected constraints |
| User rules / Cursor Memories | Cross-project preferences (separate from Grok memory) |
| `@` file references | Pin specs into context |
| Session compaction | Repo pointers survive better than chat alone |

**Three separate stores:** Cursor Memories · Grok `~/.grok/memory/` · git docs. Maintain deliberately.

---

## 6. Recommended stack for Malibu Road

### Tier A — enable now

1. `[memory] enabled = true` in `~/.grok/config.toml`
2. **`/flush`** before long sessions end or before `/compact`
3. **`/remember`** only for durable prefs (e.g. full-bundle deploy, never commit `tmp-preview*.json`)
4. Let **auto-dream** run silently; audit with `/memory` occasionally

### Tier B — keep investing (current practice)

5. Update `LATEST-SESSION.json` + session markdown at milestones
6. **`/maliburoad-bootstrap`** at session start
7. Design specs in `docs/superpowers/specs/` as canonical design memory

### Tier C — optional power-ups

8. **SessionStart hook** → print `nextStep` + last commit
9. **`/loop 2h`** on busy days → CI failures, new PR review comments (see below)
10. **Custom command** `.grok/commands/maliburoad-vision.md` for creative north-star (distinct from Grok `/dream`)
11. Sync `~/.grok/memory/mlmarkland-maliburoad-*/MEMORY.md` to Obsidian; file watcher reindexes edits

---

## 7. What does not exist (yet)

- **True background dreaming** while Cursor is closed — auto-dream only on Grok session end + gates
- **Unified memory** across Cursor + Grok + git — manual layering required
- **Composer `/dream` as vision session** — must be a custom command; builtin is consolidation only

---

## 8. `/loop` for code review (operational note)

If you say **“loop for 2h on code review”**, Grok schedules:

```
/loop 2h <your prompt>
```

**What happens:**

1. **Immediate first run** — agent executes the prompt once now (e.g. run `/review` on `master`, scan open PRs, check `gh pr` comments).
2. **Every 2 hours** — same prompt fires again as a **new agent turn** until cancelled or 7-day expiry.
3. **~12 runs in 24h** if the session stays open that long; fewer if the session ends (non-durable loops do not persist).
4. **Each run costs** context window + model tokens + any subprocess time (`git diff`, `pytest`, `gh api`).
5. **Not incremental by default** — unless the prompt says “only report *new* findings since last check,” each run may repeat full review work.
6. **HITL unchanged** — loop does not auto-merge, auto-deploy, or post public outreach.

**Better Malibu Road loop prompts:**

```
/loop 2h Check github.com/mlmarkland/maliburoad for new PR review comments and CI failures since last check. Report only deltas. Do not merge or deploy.
```

```
/loop 2h Run /review on uncommitted changes if any; else report "clean". Compare against docs/superpowers/specs/2026-06-21-malibu-road-conversion-phase-design.md rev 4 only if code changed.
```

**When to use `/loop` vs one-shot `/review`:**

- **One-shot `/review`** — before merge, after a PR lands, design-vs-code audit (like conversion phase rev 4 review).
- **`/loop 2h`** — babysitting open PRs, waiting on CI, watching for new GitHub comments during a long implementation window.

---

## 9. Quick reference

| Goal | Tool |
|------|------|
| Resume Malibu work | `/maliburoad-bootstrap` |
| Authoritative design state | `docs/superpowers/specs/*.md` + `LATEST-SESSION.json` |
| Save session knowledge | `/flush` (with memory on) |
| Consolidate noisy memory | `/dream` (with memory on) |
| Creative product vision | `/design` or custom `/maliburoad-vision` |
| Code vs spec audit | `/review` |
| Parallel PR implementation | `/execute-plan` |
| Periodic CI/PR watch | `/loop 2h …` |
| Prod verification | Chrome DevTools MCP + `npm run test:studio-deep` |

---

## Changelog

| Date | Change |
|------|--------|
| 2026-06-21 | Initial doc from session expansion research |