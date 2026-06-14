# Malibu Road Swarm Platform

Agentic marketing command system for the independent film **Malibu Road** (Montgomery Markland).

- **Design spec:** [`docs/superpowers/specs/2026-06-14-maliburoad-swarm-platform-design.md`](docs/superpowers/specs/2026-06-14-maliburoad-swarm-platform-design.md)
- **Session bootstrap:** [`docs/CONTEXT-PORT.md`](docs/CONTEXT-PORT.md)
- **Canonical domain:** `montgomerymarkland.com` (GoDaddy → AWS CloudFront)

This project is **fully isolated** from RINX PAC — separate repo, AWS resources, and deploy targets.

## Phase 0 — Hub MVP

```bash
# Local dev
cp .env.example .env
npm run build:hub
npm run dev:hub          # http://localhost:3000
npm run dev:api          # http://localhost:8000

# Tests
npm run test:api

# Deploy to AWS (maliburoad-* resources)
aws login                # re-auth if session expired
npm run deploy:aws
```

**Hub pages:** `/` trailer + watch CTA · `/watch` platform picker · `/decode` plot theories · `/like/*` comp landers · `/review` RT/Letterboxd/IMDb · `/llms.txt`

**API:** `GET /r/watch` smart redirect · `POST /events` UTM logging · `GET /health`