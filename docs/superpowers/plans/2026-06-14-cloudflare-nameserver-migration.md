# Cloudflare Nameserver Migration — Future PR

> **Status:** Planned (not executed). GoDaddy DNS is live for Phase 0.
> **Why defer:** NS propagation takes 1–48 hours and risks email (Outlook MX) if records aren't pre-copied.

## Problem

GoDaddy DNS cannot ALIAS apex `@` to CloudFront. Apex forwarding is **UI-only** on GoDaddy (not in REST API). Cloudflare provides CNAME flattening at apex — `montgomerymarkland.com` can point directly to CloudFront without a `www` hop.

## When to execute

- After `www.montgomerymarkland.com` and `api.montgomerymarkland.com` are stable on AWS
- When you want apex HTTPS without GoDaddy forwarding
- When you want free CDN/WAF in front of AWS origin

## Propagation time

| Change type | Typical TTL |
|-------------|-------------|
| DNS record update (same NS) | 5–30 min |
| Nameserver change | 1–4 hours (up to 48h) |

## Steps (PR implementation)

### 1. Cloudflare (free plan)

1. Add site `montgomerymarkland.com` to Cloudflare account
2. Copy all existing GoDaddy records (MX, TXT, SPF, DMARC, Microsoft, ACM CNAMEs)
3. Set records:
   - `@` CNAME → `d2350wzxhnzd8k.cloudfront.net` (proxied orange cloud optional)
   - `www` CNAME → same CloudFront
   - `api` CNAME → `d-hyry13m8o0.execute-api.us-east-1.amazonaws.com` (DNS only / grey cloud)
4. Note Cloudflare nameservers (e.g. `ada.ns.cloudflare.com`, `bob.ns.cloudflare.com`)

### 2. GoDaddy API (nameserver update)

```http
PATCH https://api.godaddy.com/v1/domains/montgomerymarkland.com
Authorization: sso-key KEY:SECRET
Content-Type: application/json

{
  "nameServers": ["ada.ns.cloudflare.com", "bob.ns.cloudflare.com"]
}
```

Requires `GODADDY_API_KEY` + `GODADDY_API_SECRET` in `.env`.

### 3. Verify

- `dig NS montgomerymarkland.com`
- `curl -I https://montgomerymarkland.com`
- Email deliverability (MX unchanged on Cloudflare)

### 4. Remove GoDaddy domain forwarding

Once apex CNAME flattening works, disable GoDaddy forwarding (UI) if previously enabled.

## Rollback

Revert nameservers to `ns65.domaincontrol.com`, `ns66.domaincontrol.com` via same PATCH.