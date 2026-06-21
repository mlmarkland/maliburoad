# Studio Imagine Unification — Guided + Advanced

| Field | Value |
|-------|-------|
| **Date** | 2026-06-20 |
| **Status** | Approved — Approach 1 + Advanced LLM fallback (B) |
| **Branch** | `pr-11-fan-catalog-design` |
| **Extends** | `2026-06-20-studio-advanced-grok-v1-design.md` |

## Objective

Single Grok Imagine backend for Guided and Advanced Studio. Only control breadth differs. Prompts must preserve recognizable source video composition.

## Architecture

1. **`grok_job_plan.py`** — shared `gen_target_sec` / `gen_extend_sec` normalization for scene video jobs.
2. **`remix_prompt.py`** — shared LLM prompt engineer (master system prompt + bucket modifiers + source-fidelity rules).
3. **`build_prompt()`** — fidelity envelope for Advanced user-authored video-edit prompts; LLM outputs pass through unchanged.
4. **Advanced job create** — when user text is empty or minimal (<30 chars), run same LLM pipeline as Guided (template + style as preset).
5. **Advanced UI** — output length + extend sliders per Advanced Grok v1 design.

## Prompt tiers

| Tier | Guided | Advanced |
|------|--------|----------|
| LLM engineer | Pre-create `/guided-remix/prompt` | At job create when text minimal |
| User steer | ≤80 chars tweak | Optional prompt field |
| Submit envelope | LLM output → `build_prompt` | User text gets fidelity prefix; LLM sets `remix_prompt` |

## Locked decisions

- Advanced empty/minimal prompt → LLM (option B); users learn to steer over time.
- `gen_extend_sec` default 0; `gen_target_sec` default match-trim for scene animated.
- Human UI labels: Grok short remix / Grok extender (not raw API names).