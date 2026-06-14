import { cpSync, mkdirSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, "..");
const hubSrc = join(root, "hub");
const hubDist = join(root, "hub", "dist");

const apiBase = process.env.MALIBUROAD_API_URL || "http://localhost:8000";
const canonicalUrl = process.env.MALIBUROAD_CANONICAL_URL || "https://montgomerymarkland.com";

rmSync(hubDist, { recursive: true, force: true });
mkdirSync(hubDist, { recursive: true });

for (const item of ["css", "js", "data", "like", "platforms.json", "llms.txt"]) {
  const src = join(hubSrc, item);
  const dest = join(hubDist, item);
  cpSync(src, dest, { recursive: true });
}

for (const page of ["index.html", "watch.html", "about.html", "decode.html", "review.html"]) {
  cpSync(join(hubSrc, page), join(hubDist, page));
}

const configPath = join(hubDist, "js", "config.js");
const config = readFileSync(configPath, "utf8");
const injected = config
  .replace(/apiBase:\s*"[^"]*"/, `apiBase: "${apiBase}"`)
  .replace(/canonicalUrl:\s*"[^"]*"/, `canonicalUrl: "${canonicalUrl}"`);
writeFileSync(configPath, injected);

console.log(`Hub built → hub/dist`);
console.log(`  canonical: ${canonicalUrl}`);
console.log(`  api:       ${apiBase}`);