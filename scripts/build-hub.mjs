import {
  cpSync,
  mkdirSync,
  readFileSync,
  writeFileSync,
  rmSync,
  readdirSync,
  statSync,
  existsSync,
} from "node:fs";
import { join, dirname, relative } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, "..");
const hubSrc = join(root, "hub");
const hubDist = join(root, "hub", "dist");

const apiBase =
  process.env.MALIBUROAD_API_URL || "https://api.montgomerymarkland.com";
const canonicalUrl = (
  process.env.MALIBUROAD_CANONICAL_URL || "https://www.montgomerymarkland.com"
).replace(/\/$/, "");
const buildDate = new Date().toISOString().slice(0, 10);

const seo = JSON.parse(readFileSync(join(hubSrc, "data", "seo.json"), "utf8"));
const trailers = JSON.parse(readFileSync(join(hubSrc, "data", "trailers.json"), "utf8"));

function escapeXml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function truncate(text, max = 160) {
  const value = String(text || "").trim();
  if (value.length <= max) return value;
  return `${value.slice(0, max - 1).trim()}…`;
}

function seoPublishedHeroes(catalog) {
  const scenes = catalog?.assets?.scenes || [];
  return scenes.filter((scene) => {
    const ops = scene.ops || {};
    return ops.seo_published && !ops.needs_review && !scene.is_spoiler && ops.seo_slug;
  });
}

function sceneVideoJsonLd({ pageUrl, title, description, thumbUrl }) {
  return {
    "@context": "https://schema.org",
    "@type": "VideoObject",
    name: title,
    description,
    url: pageUrl,
    thumbnailUrl: thumbUrl,
    uploadDate: buildDate,
    publisher: {
      "@type": "Organization",
      name: seo.movie.name,
    },
  };
}

function buildSceneLanderSeoBlock({ pageUrl, title, description, ogImage }) {
  const jsonLd = `  <script type="application/ld+json">${JSON.stringify(
    sceneVideoJsonLd({ pageUrl, title, description, thumbUrl: ogImage })
  )}</script>`;
  return `  <meta name="robots" content="index, follow">
  <link rel="canonical" href="${pageUrl}">
  <meta property="og:title" content="${escapeXml(title)}">
  <meta property="og:description" content="${escapeXml(description)}">
  <meta property="og:type" content="video.other">
  <meta property="og:url" content="${pageUrl}">
  <meta property="og:image" content="${ogImage}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="${seo.twitterSite}">
  <meta name="twitter:title" content="${escapeXml(title)}">
  <meta name="twitter:description" content="${escapeXml(description)}">
  <meta name="twitter:image" content="${ogImage}">
${jsonLd}`;
}

function renderSceneLander(template, scene, { thumbRelPath }) {
  const slug = scene.ops.seo_slug;
  const title = scene.title || slug;
  const description =
    (scene.metadata && scene.metadata.marketing_blurb) ||
    truncate(title, 160);
  const thumbUrl = thumbRelPath
    ? `${canonicalUrl}${thumbRelPath}`
    : seo.ogImage;
  const pageUrl = `${canonicalUrl}/scene/${slug}.html`;
  let html = template
    .replace(/\{\{scene_id\}\}/g, escapeHtml(scene.id))
    .replace(/\{\{slug\}\}/g, escapeHtml(slug))
    .replace(/\{\{title\}\}/g, escapeHtml(title))
    .replace(/\{\{description\}\}/g, escapeHtml(description));
  const seoBlock = buildSceneLanderSeoBlock({
    pageUrl,
    title,
    description,
    ogImage: thumbUrl,
  });
  return html.replace("</head>", `${seoBlock}\n</head>`);
}

function buildSceneLanders(catalog) {
  const templatePath = join(hubSrc, "templates", "scene-lander.html");
  if (!existsSync(templatePath)) {
    return [];
  }
  const template = readFileSync(templatePath, "utf8");
  const heroes = seoPublishedHeroes(catalog);
  const sceneDist = join(hubDist, "scene");
  const thumbDist = join(sceneDist, "thumbs");
  const cacheDir = join(hubSrc, ".build-cache", "scene-thumbs");
  mkdirSync(thumbDist, { recursive: true });

  const pages = [];
  for (const scene of heroes) {
    const slug = scene.ops.seo_slug;
    let thumbRelPath = null;
    const cachedThumb = join(cacheDir, `${scene.id}.webp`);
    if (existsSync(cachedThumb)) {
      const destThumb = join(thumbDist, `${scene.id}.webp`);
      cpSync(cachedThumb, destThumb);
      thumbRelPath = `/scene/thumbs/${scene.id}.webp`;
    }
    const html = renderSceneLander(template, scene, { thumbRelPath });
    const destHtml = join(sceneDist, `${slug}.html`);
    mkdirSync(dirname(destHtml), { recursive: true });
    writeFileSync(destHtml, html);
    pages.push({
      path: `/scene/${slug}.html`,
      priority: "0.75",
      changefreq: "monthly",
      lastmod: buildDate,
    });
  }
  return pages;
}

function movieJsonLd(pageUrl) {
  const m = seo.movie;
  return {
    "@context": "https://schema.org",
    "@type": "Movie",
    name: m.name,
    description: m.description,
    datePublished: m.datePublished,
    duration: m.duration,
    contentRating: m.contentRating,
    genre: m.genre,
    url: pageUrl,
    image: seo.ogImage,
    director: { "@type": "Person", name: m.director },
    trailer: {
      "@type": "VideoObject",
      name: `${m.name} Official Trailer`,
      embedUrl: m.trailerEmbedUrl,
      thumbnailUrl: seo.ogImage,
    },
    sameAs: m.sameAs,
  };
}

function faqJsonLd() {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: [
      {
        "@type": "Question",
        name: "Is Malibu Road confusing on first watch?",
        acceptedAnswer: {
          "@type": "Answer",
          text: "Many viewers find it confusing but rewatchable — the film uses looped timelines and MK-Ultra subtext that rewards a second viewing.",
        },
      },
      {
        "@type": "Question",
        name: "Where can I watch Malibu Road?",
        acceptedAnswer: {
          "@type": "Answer",
          text: "Malibu Road is free on Tubi and available to rent on Amazon Prime Video in the US.",
        },
      },
    ],
  };
}

function hreflangTags() {
  const langs = trailers.trailers.map((t) => t.lang);
  const unique = ["en", ...langs.filter((l) => l !== "en")].slice(0, 6);
  return unique
    .map(
      (lang) =>
        `  <link rel="alternate" hreflang="${lang}" href="${canonicalUrl}/?lang=${lang}">`
    )
    .join("\n");
}

function buildSeoBlock(page, pageUrl, title, description) {
  const ogType = page.ogType || "website";
  const schemas = [];
  if (page.schema === "faq") {
    schemas.push(faqJsonLd());
  } else {
    schemas.push(movieJsonLd(pageUrl));
  }

  const jsonLd = schemas
    .map((s) => `  <script type="application/ld+json">${JSON.stringify(s)}</script>`)
    .join("\n");

  const hreflang = page.file === "index.html" ? `${hreflangTags()}\n` : "";

  return `${hreflang}  <meta name="robots" content="index, follow">
  <link rel="canonical" href="${pageUrl}">
  <meta property="og:title" content="${escapeXml(title.replace(/&amp;/g, "&"))}">
  <meta property="og:description" content="${escapeXml(description)}">
  <meta property="og:type" content="${ogType}">
  <meta property="og:url" content="${pageUrl}">
  <meta property="og:image" content="${seo.ogImage}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="${seo.twitterSite}">
  <meta name="twitter:title" content="${escapeXml(title.replace(/&amp;/g, "&"))}">
  <meta name="twitter:description" content="${escapeXml(description)}">
  <meta name="twitter:image" content="${seo.ogImage}">
${jsonLd}`;
}

function extractMeta(html, name) {
  const match = html.match(new RegExp(`<meta name="${name}" content="([^"]*)"`));
  return match ? match[1] : "";
}

function extractTitle(html) {
  const match = html.match(/<title>([^<]*)<\/title>/);
  return match ? match[1] : "Malibu Road";
}

function injectSeo(html, page) {
  const pageUrl = `${canonicalUrl}${page.path === "/" ? "/" : page.path}`;
  const title = extractTitle(html);
  const description = extractMeta(html, "description") || seo.movie.description;

  let out = html;
  out = out.replace(/<link rel="canonical"[^>]*>\n?/g, "");
  out = out.replace(/<meta property="og:[^"]+"[^>]*>\n?/g, "");
  out = out.replace(/<meta name="twitter:[^"]+"[^>]*>\n?/g, "");
  out = out.replace(/<meta name="robots"[^>]*>\n?/g, "");
  out = out.replace(/<link rel="alternate" hreflang="[^"]+"[^>]*>\n?/g, "");
  out = out.replace(/<script type="application\/ld\+json">[\s\S]*?<\/script>\n?/g, "");

  const block = buildSeoBlock(page, pageUrl, title, description);
  return out.replace("</head>", `${block}\n</head>`);
}

function generateSitemap(pages) {
  const urls = pages
    .map((page) => {
      const loc = `${canonicalUrl}${page.path === "/" ? "/" : page.path}`;
      const lastmod = page.lastmod || buildDate;
      return `  <url>
    <loc>${escapeXml(loc)}</loc>
    <lastmod>${lastmod}</lastmod>
    <changefreq>${page.changefreq}</changefreq>
    <priority>${page.priority}</priority>
  </url>`;
    })
    .join("\n");

  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls}
</urlset>
`;
}

function collectHtmlFiles(dir, base = dir) {
  const files = [];
  for (const entry of readdirSync(dir)) {
    if (entry === "dist") continue;
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) {
      files.push(...collectHtmlFiles(full, base));
    } else if (entry.endsWith(".html")) {
      files.push(relative(base, full).replace(/\\/g, "/"));
    }
  }
  return files;
}

rmSync(hubDist, { recursive: true, force: true });
mkdirSync(hubDist, { recursive: true });

for (const item of ["css", "js", "data", "platforms.json"]) {
  cpSync(join(hubSrc, item), join(hubDist, item), { recursive: true });
}

const pageMap = new Map(seo.pages.map((p) => [p.file, p]));
const htmlFiles = collectHtmlFiles(hubSrc).filter((f) => !f.startsWith("dist/"));

for (const file of htmlFiles) {
  const srcPath = join(hubSrc, file);
  const destPath = join(hubDist, file);
  mkdirSync(dirname(destPath), { recursive: true });
  let html = readFileSync(srcPath, "utf8");
  const page = pageMap.get(file);
  if (page) {
    html = injectSeo(html, page);
  }
  writeFileSync(destPath, html);
}

const llms = readFileSync(join(hubSrc, "llms.txt"), "utf8");
const llmsExtra = llms.includes("## Sitemap")
  ? llms
  : `${llms.trim()}

## Sitemap

${canonicalUrl}/sitemap.xml

## Structured data

Movie JSON-LD on public pages; FAQPage schema on /decode.html
`;
writeFileSync(join(hubDist, "llms.txt"), llmsExtra);
writeFileSync(join(hubSrc, "llms.txt"), llmsExtra);

const robots = readFileSync(join(hubSrc, "robots.txt"), "utf8").replace(
  "__SITEMAP_URL__",
  `${canonicalUrl}/sitemap.xml`
);
writeFileSync(join(hubDist, "robots.txt"), robots);

let fanCatalog = null;
const fanCatalogPath = join(hubSrc, "data", "fan-catalog.json");
if (existsSync(fanCatalogPath)) {
  fanCatalog = JSON.parse(readFileSync(fanCatalogPath, "utf8"));
}
const heroPages = fanCatalog ? buildSceneLanders(fanCatalog) : [];
const sitemapPages = [
  ...seo.pages.map((page) => ({
    path: page.path === "/" ? "/" : page.path,
    priority: page.priority,
    changefreq: page.changefreq,
    lastmod: buildDate,
  })),
  ...heroPages,
];
writeFileSync(join(hubDist, "sitemap.xml"), generateSitemap(sitemapPages));

const configPath = join(hubDist, "js", "config.js");
const config = readFileSync(configPath, "utf8");
const injected = config
  .replace(/apiBase:\s*"[^"]*"/, `apiBase: "${apiBase}"`)
  .replace(/canonicalUrl:\s*"[^"]*"/, `canonicalUrl: "${canonicalUrl}"`);
writeFileSync(configPath, injected);

console.log(`Hub built → hub/dist`);
console.log(`  canonical: ${canonicalUrl}`);
console.log(`  api:       ${apiBase}`);
console.log(`  sitemap:   ${sitemapPages.length} URLs (${heroPages.length} hero landers)`);
console.log(`  seo:       robots.txt, llms.txt, JSON-LD injected`);