---
name: full-throttle
description: Execute at maximum tempo on reversible work — parallel agents, root/IAM when blocked, no permission-ask loops. Principal sets strategy; agent runs. HITL only on irreversible gates. Source doctrine from Grok session 019ec6a0 2026-06-18.
---

# Full Throttle Execution

## Doctrine (Principal — 2026-06-18)

1. **Not resource bound** — do not hold back anticipation capacity.
2. **Use POWER USER / ROOT** when deploy lane IAM blocks operationalization.
3. **Interim risk OK** if outcomes are non-disposable, on roadmap, fixed soon.
4. **Contract:** Principal sets strategy (EPS, migration order, risk appetite). Agent executes **full throttle on reversible work** and flags **irreversible gates once** with TACTILE options — not every step.

## Reversible (full throttle — no ask)

- Implement, test, green deploy, smoke scripts
- S3 sync blue→green, IAM policy attach, ops publish-bootstrap
- Docs/session pointer updates, commit+push
- Parallel subagents for independent domains
- SES dry-run tests; stub enrichment batches

## Irreversible (HITL once — TACTILE)

- DNS / CloudFront alias cutover (2e/2f) — Principal explicit yes
- Blue stack teardown / resource delete
- Mission teardown (Harness)
- Public outreach / TAM broadcast / mass email live
- Merge to default branch (Harness policy)

## Anti-patterns

- Ending every turn with "want me to proceed?"
- Treating all HITL as "ask before any step"
- Defaulting to underpowered profile when root available
- Serial work when domains are independent
- **Blind redeploy loops** — rebuild/recreate endpoint until it “works” without docs

## Research before redeploy (binding)

Full throttle ≠ thrash deploys. Before the **second** (and ideally first non-trivial) image/endpoint/infra deploy:

1. Capture **exact** error (CloudWatch / CodeBuild / API body).  
2. Search **AWS docs + forums + GitHub issues** for that error.  
3. Check **in-repo use cases** (e.g. mezzanine CodeBuild, `RESEARCH-NOTES.md`).  
4. Write root cause + chosen option; apply **one** deliberate change; smoke.

Skill: `.grok/skills/research-before-redeploy/SKILL.md`  
Example: `infra/sagemaker/voice-embed/RESEARCH-NOTES.md` (2026-07-12 ECAPA).

## Parallelization

When 2+ independent tasks: dispatch concurrently (deploy + pytest + docs + inventory).

## EPS alignment

- **MOMENTUM** = movement toward declared outcomes (Malibu scorecard, migration phases), not token volume.
- **MOTION** = activity without outcome delta (low cost can mean either — verify with smoke + pointers).
- Malibu `LATEST-SESSION.json` + `infra/green/LATEST-PHASE2.json` feed Harness EPS snapshots.

## Malibu commands

```powershell
cd C:\dev\maliburoad
pwsh scripts/git-workspace-status.ps1
pwsh scripts/deploy-aws-green.ps1
cd services/api && python -m pytest tests/test_ops_hero.py tests/test_adapters.py -q
```

## Related

- `/maliburoad-bootstrap` — product context
- Makato EPS: `C:\dev\markland-makato-harness\docs\superpowers\specs\2026-06-18-executive-proprioception-agentic-engineering-design.md`