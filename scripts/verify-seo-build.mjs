import { readFileSync, existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const dist = join(dirname(fileURLToPath(import.meta.url)), "..", "hub", "dist");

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

console.log("SEO build verification passed");