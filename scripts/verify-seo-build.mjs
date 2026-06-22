import { readFileSync, existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const dist = join(root, "hub", "dist");
const catalogPath = join(root, "hub", "data", "fan-catalog.json");

const required = ["robots.txt", "sitemap.xml", "llms.txt", "index.html"];
for (const file of required) {
  if (!existsSync(join(dist, file))) {
    throw new Error(`Missing ${file} in hub/dist`);
  }
}

const robots = readFileSync(join(dist, "robots.txt"), "utf8");
if (!robots.includes("Sitemap:")) throw new Error("robots.txt missing Sitemap directive");

const sitemap = readFileSync(join(dist, "sitemap.xml"), "utf8");
if (!sitemap.includes("<urlset")) throw new Error("sitemap.xml invalid");

const index = readFileSync(join(dist, "index.html"), "utf8");
if (!index.includes("application/ld+json")) throw new Error("index.html missing JSON-LD");
if (!index.includes("og:image")) throw new Error("index.html missing og:image");
if (!index.includes('hreflang="fr"')) throw new Error("index.html missing hreflang");

const decode = readFileSync(join(dist, "decode.html"), "utf8");
if (!decode.includes("FAQPage")) throw new Error("decode.html missing FAQPage schema");

const llms = readFileSync(join(dist, "llms.txt"), "utf8");
if (!llms.includes("sitemap.xml")) throw new Error("llms.txt missing sitemap reference");

let seoPublishedCount = 0;
if (existsSync(catalogPath)) {
  const catalog = JSON.parse(readFileSync(catalogPath, "utf8"));
  const scenes = catalog?.assets?.scenes || [];
  seoPublishedCount = scenes.filter((scene) => {
    const ops = scene.ops || {};
    return ops.seo_published && !ops.needs_review && !scene.is_spoiler && ops.seo_slug;
  }).length;
}

const heroUrlMatches = [...sitemap.matchAll(/\/scene\/[^<]+\.html/g)];
const heroUrlCount = heroUrlMatches.length;

if (seoPublishedCount > 0 && heroUrlCount < 1) {
  throw new Error(
    `Catalog has ${seoPublishedCount} seo_published hero(es) but sitemap has 0 scene URLs`
  );
}

if (seoPublishedCount > 0) {
  for (const match of heroUrlMatches) {
    const rel = match[0].replace(/^\//, "");
    if (!existsSync(join(dist, rel))) {
      throw new Error(`Sitemap references missing lander: ${rel}`);
    }
    const html = readFileSync(join(dist, rel), "utf8");
    if (!html.includes("fan_scene_lander_visit")) {
      throw new Error(`${rel} missing fan_scene_lander_visit analytics`);
    }
    if (!html.includes("VideoObject")) {
      throw new Error(`${rel} missing VideoObject JSON-LD`);
    }
  }
}

console.log(
  `SEO build verification passed (${heroUrlCount} hero lander URL(s), catalog seo_published=${seoPublishedCount})`
);