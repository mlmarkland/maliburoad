---
name: research-before-redeploy
description: Never blindly redeploy. Research AWS docs, forums, in-repo use cases, and CloudWatch evidence before changing images, endpoints, or infra loops. Use when deploying SageMaker/Lambda/CodeBuild, fixing 5xx, or about to re-run a deploy script.
---

# Research before redeploy (binding eng practice)

**Origin:** Principal 2026-07-12 after ECAPA SageMaker thrash (Torch AMP vs SpeechBrain).  
**Applies to:** Malibu, Harness, all Makato infra agents.

## Rule

**Never blind-fire redeploy / recreate endpoint / rebuild container in a loop.**

Before the **second** deploy attempt (and ideally before the first non-trivial one):

1. **Evidence** — CloudWatch / CodeBuild logs / API error body (exact exception).  
2. **Docs** — AWS official (ECR paths, adapt container, framework handlers), vendor (SpeechBrain, PyTorch AMP).  
3. **Forums / GitHub issues** — same error string; prefer solutions over re-guessing.  
4. **In-repo use cases** — existing CodeBuild/mezzanine patterns, RESEARCH-NOTES, prior LATEST-* pointers.  
5. **Write a short diagnosis** (root cause + 1–2 options + chosen path) **then** one deliberate change.

## Full throttle interaction

Full throttle = max tempo on **known-good reversible work**.  
It does **not** mean:

- redeploy until something sticks  
- skip reading stack traces  
- invent Docker/base-image tags without AWS DLC tables  

If stuck after one failed deploy: **research gate** (this skill) before another build.

## Anti-patterns

| Bad | Good |
|-----|------|
| Rebuild image 5× with pin tweaks | Read traceback → docs → one fix |
| Guess DLC tag (`2.3.0` …) | AWS ECR path table → verified tag |
| Redeploy endpoint “to see” | Invoke with minimal fixture + logs first |
| Ignore existing mezzanine CodeBuild | Copy proven cloud-Docker pattern |

## Checklist (infra / ML endpoints)

- [ ] Exact error quoted from logs  
- [ ] Matching doc or issue linked in commit/notes  
- [ ] In-repo precedent checked (`grep`, mezzanine, prior RESEARCH-NOTES)  
- [ ] Single change set; smoke defined before deploy  
- [ ] Cost note if warm resources (SageMaker, GPU)

## References

- Example write-up: `infra/sagemaker/voice-embed/RESEARCH-NOTES.md`  
- Full throttle: `.grok/skills/full-throttle/SKILL.md`  
- AWS: adapt inference container; ECR paths for PyTorch DLC tags  
