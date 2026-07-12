import { cpSync, mkdirSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, "..");
const opsSrc = join(root, "ops");
const opsDist = join(root, "ops", "dist");

const apiBase =
  process.env.MALIBUROAD_API_URL || "https://api.montgomerymarkland.com";
const opsUrl = process.env.MALIBUROAD_OPS_URL || "https://ops.montgomerymarkland.com";

rmSync(opsDist, { recursive: true, force: true });
mkdirSync(opsDist, { recursive: true });

for (const item of ["css", "js", "robots.txt"]) {
  cpSync(join(opsSrc, item), join(opsDist, item), { recursive: true });
}
for (const page of [
  "index.html",
  "hitl.html",
  "catalog.html",
  "film-intel.html",
  "avn.html",
]) {
  cpSync(join(opsSrc, page), join(opsDist, page));
}

const configPath = join(opsDist, "js", "config.js");
const config = readFileSync(configPath, "utf8");
const injected = config
  .replace(/apiBase:\s*"[^"]*"/, `apiBase: "${apiBase}"`)
  .replace(/canonicalUrl:\s*"[^"]*"/, `canonicalUrl: "${opsUrl}"`);
writeFileSync(configPath, injected);

console.log(`Ops built → ops/dist`);
console.log(`  ops url: ${opsUrl}`);
console.log(`  api:     ${apiBase}`);