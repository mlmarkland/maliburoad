# Backlog PR: Ops commercial auth (no secret paste)

**Status:** Planned — do not ship token paste as product UX  
**Date:** 2026-07-11  
**Surfaced by:** Principal — Scene Scout / Curator operator token is not commercial

## Problem

Movie-dashboard users must paste an AWS Secrets Manager operator token (`X-Markland-Operator-Token`) into browser `sessionStorage`. That is ENG dogfood only. Commercial tenants will not know (or should not handle) secret keys.

## Product requirement

| Persona | Auth experience |
|---------|-----------------|
| Studio / producer user | Email/SSO or invite magic-link → normal session cookie |
| ENG / root dogfood | Optional break-glass token (hidden behind “advanced”) |

No raw secret field on primary curator flows.

## Proposed PR stack (future)

1. **PR-ops-auth-session** — Cognito (or existing Markland IdP) hosted UI; HttpOnly session cookie on `ops.montgomerymarkland.com`
2. **PR-ops-auth-api** — API accepts session JWT or exchanges cookie → short-lived operator capability; retire browser paste as default
3. **PR-ops-auth-rbac** — roles: viewer / curator / admin; voice run = curator+
4. **PR-ops-auth-breakglass** — keep SM token path for automation + ENG only

## Interim (current)

- Token paste on **Curator** + Scene Scout (sessionStorage only)
- Voice identity buttons require signed-in session token
- Label copy points at this backlog

## Out of scope here

- Renaming routes (`/catalog.html` may stay for URLs; nav label is **Film Ops**)
- Changing Secrets Manager layout
