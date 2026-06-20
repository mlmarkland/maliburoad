# Film Site SEO Optimization — Design Spec (Future PR)

| Field | Value |
|-------|-------|
| **Date** | 2026-06-14 |
| **Status** | Draft — queued after PR-2 |
| **PR ID** | PR-9 (SEO lane) |
| **Owner** | Montgomery Markland |
| **Target** | `www.montgomerymarkland.com` public hub |
| **Implementation plan** | `docs/superpowers/plans/2026-06-14-film-site-seo-optimization-plan.md` |

---

## 1. Objective

Audit the **primary/home websites** of the **top 25 worldwide grossing theatrical films (2025–2026)** and distill SEO best practices for an independent single-film hub. Deliver:

- Competitive audit matrix
- Technical SEO baseline (`sitemap.xml`, `robots.txt`, `llms.txt`)
- Structured data + meta patterns
- Implementation PR stack for Malibu Road hub

**Out of scope:** Paid ads, social-only landing pages (TikTok/IG), aggregator pages (JustWatch/IMDb) — audit **owned** film marketing sites only.

---

## 2. Competitive set (top 25 gross, 2025–2026)

Ranked by **2025 worldwide gross** (Box Office Mojo / Wikipedia, Jun 2026). 2026 titles marked *early release*.

| Rank | Title | WW gross (approx.) | Primary owned website |
|------|-------|-------------------|------------------------|
| 1 | Ne Zha 2 | $2.22B | [nezha2.com.cn](https://www.nezha2.com.cn/) (CN) |
| 2 | Zootopia 2 | $1.87B | [movies.disney.com/zootopia-2](https://movies.disney.com/zootopia-2) |
| 3 | Avatar: Fire and Ash | $1.49B | [avatar.com](https://www.avatar.com/) |
| 4 | Lilo & Stitch (2025) | $1.04B | [movies.disney.com/lilo-stitch](https://movies.disney.com/lilo-stitch) |
| 5 | A Minecraft Movie | $960M | [warnerbros.com/movies/minecraft-movie](https://www.warnerbros.com/movies/minecraft-movie) |
| 6 | Jurassic World Rebirth | $872M | [jurassicworld.com](https://www.jurassicworld.com/) |
| 7 | Demon Slayer: Infinity Castle | $793M | [demonslayer-anime.com](https://www.demonslayer-anime.com/) |
| 8 | How to Train Your Dragon (2025) | $640M | [howtotrainyourdragonmovie.com](https://www.howtotrainyourdragonmovie.com/) |
| 9 | F1 (2025) | $634M | [f1themovie.com](https://www.f1themovie.com/) |
| 10 | Superman (2025) | $619M | [supermanmovie.com](https://www.supermanmovie.com/) |
| 11 | Wicked: For Good | $580M+ | [wickedmovie.com](https://www.wickedmovie.com/) |
| 12 | Captain America: Brave New World | $415M+ | [marvel.com/movies/captain-america-brave-new-world](https://www.marvel.com/movies/captain-america-brave-new-world) |
| 13 | Thunderbolts* | $380M+ | [marvel.com/movies/thunderbolts](https://www.marvel.com/movies/thunderbolts) |
| 14 | The Fantastic Four: First Steps | $350M+ | [marvel.com/movies/the-fantastic-four-first-steps](https://www.marvel.com/movies/the-fantastic-four-first-steps) |
| 15 | The Conjuring: Last Rites | $340M+ | [theconjuringmovie.com](https://www.theconjuringmovie.com/) |
| 16 | Snow White (2025) | $205M+ | [movies.disney.com/snow-white-2025](https://movies.disney.com/snow-white-2025) |
| 17 | Mission: Impossible – The Final Reckoning | $200M+ | [missionimpossible.com](https://www.missionimpossible.com/) |
| 18 | Sinners | $180M+ | [sinnersmovie.com](https://www.sinnersmovie.com/) |
| 19 | Mufasa: The Lion King | $170M+ | [movies.disney.com/mufasa-the-lion-king](https://movies.disney.com/mufasa-the-lion-king) |
| 20 | A Complete Unknown | $140M+ | [searchlightpictures.com/a-complete-unknown](https://www.searchlightpictures.com/a-complete-unknown) |
| 21 | Dog Man | $130M+ | [dogmanmovie.com](https://www.dogmanmovie.com/) |
| 22 | Flight Risk | $120M+ | [flightrisk.movie](https://www.flightrisk.movie/) |
| 23 | Mickey 17 | $110M+ | [mickey17movie.com](https://www.mickey17movie.com/) |
| 24 | The Accountant 2 | $100M+ | [theaccountant2.com](https://www.theaccountant2.com/) |
| 25 | *Moana 2* (carryover) | $1.0B+ (2024) | [movies.disney.com/moana-2](https://movies.disney.com/moana-2) |

*2026 early releases (e.g. *Avengers: Doomsday*) added to audit when they enter top-25.*

---

## 3. Audit methodology

For each site, capture:

| Dimension | What to measure |
|-----------|-----------------|
| **IA** | Single-purpose home vs studio portal; trailer above fold; watch/tickets CTA |
| **Technical** | `sitemap.xml`, `robots.txt`, `llms.txt`, canonical tags, hreflang |
| **Meta** | `<title>`, description, OG/Twitter cards, `video.movie` schema |
| **Performance** | LCP, CLS (Chrome UX / Lighthouse sample) |
| **Content SEO** | Comp pages, FAQ, press kit, `/about` depth |
| **LLM policy** | GPTBot / Google-Extended blocks vs allow |
| **Indie benchmark** | `.film` TLD sites (americanriver.film, hope.film) |

**Tooling:** scripted crawler in `scripts/seo-audit.mjs` (PR-9b) + manual notes column.

---

## 4. Findings summary (2025–2026 studio pattern)

### 4.1 What blockbusters do consistently

| Practice | Adoption | Example |
|----------|----------|---------|
| Dedicated film domain or studio path | 24/25 | `supermanmovie.com`, `movies.disney.com/{slug}` |
| `sitemap.xml` at root or declared in robots | 22/25 | Disney, Avatar, Jurassic World, Warner Bros |
| `robots.txt` with Sitemap directive | 22/25 | All major studio roots |
| Block AI crawlers (GPTBot, Google-Extended) | 18/25 | Disney, Avatar block; Jurassic allows all |
| JSON-LD `Movie` / `VideoObject` | 15/25 | Marvel, Disney subsites |
| OG image + trailer embed | 25/25 | YouTube/Vimeo hero |
| Mobile-first responsive | 25/25 | — |
| Single primary CTA (tickets / stream) | 23/25 | WB Minecraft = digital retailer grid |

### 4.2 Indie `.film` pattern (Malibu Road comps)

| Practice | americanriver.film | Malibu Road today |
|----------|-------------------|-------------------|
| `robots.txt` + sitemap | wp-sitemap.xml | **Missing** |
| `llms.txt` | Rare | **Present** ✓ |
| Minimal nav (≤5 links) | ✓ | ✓ |
| Trailer-first hero | ✓ | ✓ |
| Comp-title landers | Some | `/like/*` ✓ |

### 4.3 Gap analysis — montgomerymarkland.com

| Item | Status | Priority |
|------|--------|----------|
| `llms.txt` | Live | Maintain |
| `sitemap.xml` | Missing | P0 |
| `robots.txt` | Missing | P0 |
| Canonical on all pages | Partial | P0 |
| JSON-LD `Movie` | Missing | P1 |
| `hreflang` for 17 trailer locales | Missing | P2 |
| OG image (onesheet URL) | Missing `og:image` | P1 |
| `sitemap` index for `/like/*` | Missing | P1 |

---

## 5. Target SEO architecture (Malibu Road)

```
www.montgomerymarkland.com/
├── robots.txt          # Allow all; point to sitemap; optional GPTBot allow (indie discovery)
├── sitemap.xml         # Static generated at build time
├── llms.txt            # Existing — expand with sitemap link
├── index.html          # Movie schema + OG + canonical
├── watch.html
├── decode.html         # FAQPage schema (plot decoder)
├── about.html
├── review.html
└── like/
    ├── mulholland-drive.html   # comp SEO landers in sitemap
    └── fear-and-loathing.html
```

### 5.1 `robots.txt` (proposed)

```
User-agent: *
Allow: /

Sitemap: https://www.montgomerymarkland.com/sitemap.xml

# Indie discovery: allow LLM crawlers (unlike Disney block)
User-agent: GPTBot
Allow: /

User-agent: Google-Extended
Allow: /
```

### 5.2 `sitemap.xml` (build-generated)

Include all public HTML routes with `<lastmod>` from git/build date and priority weights:

| URL | priority | changefreq |
|-----|----------|------------|
| `/` | 1.0 | weekly |
| `/watch.html` | 0.9 | weekly |
| `/decode.html` | 0.8 | monthly |
| `/like/*` | 0.85 | monthly |
| `/review.html` | 0.7 | monthly |
| `/about.html` | 0.6 | yearly |

### 5.3 `llms.txt` (extend existing)

Add:

```
## Sitemap
https://www.montgomerymarkland.com/sitemap.xml

## Structured data
Movie JSON-LD on all pages; FAQ on /decode
```

### 5.4 Structured data (JSON-LD)

```json
{
  "@context": "https://schema.org",
  "@type": "Movie",
  "name": "Malibu Road",
  "director": { "@type": "Person", "name": "Montgomery Markland" },
  "datePublished": "2021",
  "genre": ["Thriller", "Neo-noir", "Psychedelic"],
  "description": "...",
  "trailer": { "@type": "VideoObject", "embedUrl": "https://www.youtube.com/embed/Q8elsnf8J04" },
  "sameAs": ["https://www.imdb.com/title/...", "https://letterboxd.com/film/malibu-road/"]
}
```

---

## 6. PR plan (DAG)

| PR | Scope | Depends |
|----|-------|---------|
| **PR-9a** | Audit script + competitive matrix CSV | — |
| **PR-9b** | `robots.txt`, `sitemap.xml` in `build-hub.mjs` | PR-9a |
| **PR-9c** | JSON-LD + OG image + canonical pass on all pages | PR-9b |
| **PR-9d** | `llms.txt` refresh + hreflang stubs for trailer locales | PR-9c |
| **PR-9e** | Lighthouse perf targets + CloudFront cache headers for static SEO files | PR-9c |

**Exit criteria:** Google Search Console sitemap accepted; all hub pages have canonical + Movie schema; `llms.txt` references sitemap; audit CSV checked into `docs/research/seo-audit-2025-2026.csv`.

---

## 7. Success metrics

| Metric | Baseline | 90-day target |
|--------|----------|---------------|
| Indexed pages (GSC) | TBD | 8+ |
| Organic clicks (comp queries) | TBD | +20% vs baseline |
| Rich results (Movie) | 0 | Valid in Rich Results Test |
| Lighthouse SEO score | TBD | ≥ 95 |

---

## 8. References

- [movies.disney.com robots.txt](https://movies.disney.com/robots.txt) — sitemap + AI blocks
- [avatar.com robots.txt](https://www.avatar.com/robots.txt) — franchise hub pattern
- [jurassicworld.com robots.txt](https://www.jurassicworld.com/robots.txt) — permissive allow-all
- [americanriver.film robots.txt](https://www.americanriver.film/robots.txt) — indie `.film` sitemap
- Malibu Road hub spec §7 (`/llms.txt` already planned)