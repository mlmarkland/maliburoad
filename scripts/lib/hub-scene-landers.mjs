import {
  cpSync,
  mkdirSync,
  readFileSync,
  writeFileSync,
  existsSync,
} from "node:fs";
import { join, dirname } from "node:path";

export function seoPublishedHeroes(catalog) {
  const scenes = catalog?.assets?.scenes || [];
  return scenes.filter((scene) => {
    const ops = scene.ops || {};
    return ops.seo_published && !ops.needs_review && !scene.is_spoiler && ops.seo_slug;
  });
}

export function sceneVideoJsonLd({ pageUrl, title, description, thumbUrl, buildDate, seo }) {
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

export function buildSceneLanderSeoBlock({ pageUrl, title, description, ogImage, buildDate, seo }) {
  const jsonLd = `  <script type="application/ld+json">${JSON.stringify(
    sceneVideoJsonLd({ pageUrl, title, description, thumbUrl: ogImage, buildDate, seo })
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

export function renderSceneLander(template, scene, { thumbRelPath, canonicalUrl, seo, buildDate }) {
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
    buildDate,
    seo,
  });
  return html.replace("</head>", `${seoBlock}\n</head>`);
}

export function buildSceneLanders(catalog, { hubSrc, hubDist, canonicalUrl, seo, buildDate }) {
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
    const html = renderSceneLander(template, scene, { thumbRelPath, canonicalUrl, seo, buildDate });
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