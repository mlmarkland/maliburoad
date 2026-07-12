# Cardinal rules — Makato / AVN (Malibu = first tenant)

**Authority:** Principal (2026-07-11, amended 2026-07-12). Binding for product, AVN Desk, swarm design.

---

## 1 — Beat the NLE or do not ship the step

> If a human can do this faster in an NLE, the system serves no purpose and provides no value for movies (one of the most complex and interesting use cases).

**Test:** Before any feature ships, ask: *would a competent editor finish this faster by hand in their NLE?* If yes, redesign or kill.

---

## 2 — End state is agentic generative re-versioning

> The true end goal the umbrella product will reach is that the system can agentically and generatively create new versions of any movie.

Horizon: given **any** movie (or A/V stream), agent swarm produces new versions with AVN ground truth — faster than a human cutting room for the same brief.

---

## 3 — Agency targets

> **Current target: 96% of everything is agentic. Final target: 99% of everything is agentic.**

| Target | Meaning |
|--------|---------|
| **96% (now)** | Humans direct, approve, and handle the hard residual; swarm dogfoods, runs missions, fixes, reports |
| **99% (final)** | Near-full agentic loop; humans only strategic gates and exception HITL |

**Implications:** Do not design workflows that require the Principal to click every path. Agents loop; Principal approves.

---

## 4 — AVN replaces the NLE (go-forward)

> **AVN and all go-forward related subsystems — using Malibu Road as first tenant — are a replacement for the NLE**, not a companion gadget next to Premiere/Avid.

| Is | Is not |
|----|--------|
| System of record for presence, identity, narrative structure, version proposals | “Nice dashboard while you still cut everything in an NLE” |
| Where face + voice + narrative truth lives and improves | Export helper for timeline XML only |
| Makato umbrella product surface (multi-tenant) | Malibu marketing ops toy |

If a feature only makes sense *inside* an NLE workflow and never displaces editor labor, it is out of go-forward AVN scope unless it is explicit interim scaffolding.

---

## 5 — Swarm learns from full AVN, not “voice bank” alone

**Audio · Visual · Narrative** — the swarm self-improves from the whole stack:

| Modality | Examples |
|----------|----------|
| **A — Audio** | Diarization, voice identity, enroll/match, ambient |
| **V — Visual** | Faces, character refs, scene stills, on-screen presence |
| **N — Narrative** | Dialogue/transcript/subtitles, scene decode, high-agency scene meaning, continuity |

**Forbidden copy:** “Agent swarm uses the voice bank and self-improves” as the product doctrine.  
**Correct copy:** Swarm uses **audio, visual, and narrative context** to self-improve; humans inspect and correct.

Voice bank is one memory store under **A**, not the product.

---

## Product ownership (umbrella)

| Layer | Owner |
|-------|--------|
| **AVN Desk** | **Makato** — multi-tenant subsystem |
| **AVN perception plane** | Makato component |
| **Malibu Road** | First tenant dogfood / stress-test only |
| **Agent work** | Harnessed swarm loops; Principal directs and approves; Galaxy = corporate/Makato knowledge when full |

**Forbidden:** “Malibu AVN Dashboard” as product name.

---

## How these rules rank work

1. Full AVN perception at scale (face ∨ voice ∨ narrative continuity) → **in**  
2. Swarm self-improvement across A+V+N → **in**  
3. Surfaces that *use* that truth (Desk, Operator, version rails) → **in**  
4. NLE replacement path (not NLE parity busywork) → **in**  
5. Agency ≥ 96% execution by agents → **in**  
6. Token paste, raw JSON, human-as-primary-operator → **out / interim only**  
7. GSC / marketing chrome while AVN cannot re-version → **low**

---

## Related

- AVN plane: `docs/superpowers/specs/2026-07-11-makato-agentic-perception-plane-design.md`
- AVN Desk: `docs/superpowers/specs/2026-07-11-avn-desk-v1-design.md`
- Commercial auth backlog: `docs/superpowers/specs/2026-07-11-ops-commercial-auth-backlog.md`
- Harness pointer: `markland-makato-harness/docs/product/AVN-DESK.md`
