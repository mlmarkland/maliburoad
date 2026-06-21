---
description: Bootstrap a new Malibu Road Grok session — load context, status, and latest session log
argument-hint: [optional task, e.g. "implement PR-11d2 Download"]
allowed-tools: [Read, Glob, Grep, Bash, Write, Edit]
---

# Malibu Road session bootstrap

The user invoked this command with: $ARGUMENTS

## Instructions

When `/maliburoad-bootstrap` is invoked:

1. Load skill `C:\dev\maliburoad\.grok\skills\maliburoad\SKILL.md` and follow its session bootstrap steps
2. Read these files in order:
   - `C:\dev\maliburoad\AGENTS.md`
   - `C:\dev\maliburoad\docs\CONTEXT-PORT.md`
   - `C:\dev\maliburoad\infra\green\LATEST-STATUS.json`
   - `C:\dev\maliburoad\docs\sessions\LATEST-SESSION.json`
   - `C:\dev\maliburoad\docs\superpowers\specs\2026-06-15-ux-proposal-mid-roadmap-reevaluation-1.md`
3. If `summaryFile` exists in LATEST-SESSION.json, read that session log too
4. If context was lost, also read `docs/sessions/BOOTSTRAP-2026-06-15-ux-reevaluation-1.md`
5. Run `git -C C:\dev\maliburoad status -sb` and `git -C C:\dev\maliburoad log --oneline -3` to confirm branch state
6. Reply with a compact status block:
   - Session ID (from LATEST-SESSION.json)
   - Branch + ahead/behind origin
   - Last commit SHA + message
   - `nextStep` from LATEST-SESSION.json (fan track first)
   - Roadmap mode: dual-track fan-weighted (persona D default)
   - Live URLs (hub, studio, API, ops)
   - What completed last session vs what is next
7. If the user provided `$ARGUMENTS`, begin that task immediately
8. Otherwise ask: "What should we tackle — hero curation, GSC sitemap, or placement production cadence?"

## Hard rules (never violate)

- Workspace: `C:\dev\maliburoad` only
- Never touch `C:\dev\rinx`
- AWS prefix `maliburoad-*`, green prod `371397508650`, blue legacy `100002491542`, region `us-east-1`
- Run commands yourself; full-bundle deploy via `scripts/deploy-aws-green.ps1`