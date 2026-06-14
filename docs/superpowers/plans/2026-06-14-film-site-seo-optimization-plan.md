# Film Site SEO Optimization — Implementation Plan (PR-9)

**Design:** `docs/superpowers/specs/2026-06-14-film-site-seo-optimization-design.md`  
**Target:** `hub/` → `www.montgomerymarkland.com`

---

## Task DAG

```
PR-9a (audit script)
  └─► PR-9b (robots + sitemap build)
        └─► PR-9c (JSON-LD + OG + canonical)
              ├─► PR-9d (llms.txt + hreflang)
              └─► PR-9e (cache headers + Lighthouse CI)
```

---

## PR-9a — Competitive audit tooling

**Files:**
- `scripts/seo-audit.mjs` — fetch robots, sitemap, llms.txt, meta tags for URL list
- `docs/research/seo-audit-2025-2026.csv` — output matrix

**Run:**
```bash
node scripts/seo-audit.mjs --urls docs/research/top25-film-urls.txt
```

**Columns:** `title`, `url`, `has_robots`, `has_sitemap`, `has_llms`, `canonical`, `og_image`, `json_ld_movie`, `gptbot_policy`, `notes`

---

## PR-9b — robots.txt + sitemap.xml

**Files:**
- `hub/robots.txt` (source template)
- `scripts/build-hub.mjs` — generate `sitemap.xml` from page list + `lastmod`
- `hub/dist/robots.txt`, `hub/dist/sitemap.xml` on build

**Sitemap URLs:** index, watch, about, decode, review, like/* (from glob)

**Deploy:** existing `npm run build:hub` + `deploy:aws` sync; CloudFront invalidation for `/robots.txt`, `/sitemap.xml`

---

## PR-9c — Structured data + social meta

**Files:** all `hub/*.html`, `hub/like/*.html`

**Per page:**
- `<link rel="canonical" href="https://www.montgomerymarkland.com/...">`
- `og:image` → onesheet asset (S3/CloudFront or `/assets/onesheet.jpg`)
- `<script type="application/ld+json">` Movie block (shared partial via build inject)

**Test:** Google Rich Results Test on staging URL

---

## PR-9d — llms.txt + hreflang

**Files:**
- `hub/llms.txt` — add sitemap line, structured data note
- `hub/index.html` — `hreflang` link tags for top trailer locales (en, es, fr, de, ja)

---

## PR-9e — Performance + cache

**Files:**
- `scripts/deploy-aws.ps1` — CloudFront cache policy for `*.xml`, `robots.txt`, `llms.txt` (max-age 86400)
- Optional: `scripts/lighthouse-seo.mjs` smoke in CI

---

## Verification checklist

- [ ] `curl https://www.montgomerymarkland.com/robots.txt` returns Sitemap directive
- [ ] `curl https://www.montgomerymarkland.com/sitemap.xml` lists all public routes
- [ ] `curl https://www.montgomerymarkland.com/llms.txt` references sitemap
- [ ] GSC sitemap submitted and accepted
- [ ] Rich Results Test passes Movie schema on `/`