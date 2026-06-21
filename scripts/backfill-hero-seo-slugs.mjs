#!/usr/bin/env node
/**
 * Generate ops.seo_slug for hero scenes missing one (local catalog JSON only).
 * Does not set seo_published. Run before PR-3 lander build when heroes are reviewed.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(__dirname, "..");

function slugify(title, assetId) {
  const base = (title || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
  return base || assetId;
}

function main() {
  const catalogPath = process.argv[2] || path.join(root, "services/api/data/fan-catalog.json");
  const raw = fs.readFileSync(catalogPath, "utf8");
  const catalog = JSON.parse(raw);
  const scenes = catalog.assets?.scenes || [];
  let updated = 0;
  for (const scene of scenes) {
    const ops = scene.ops || {};
    if (!ops.hero_scene || ops.seo_slug) continue;
    ops.seo_slug = slugify(scene.title, scene.id);
    scene.ops = ops;
    updated += 1;
  }
  if (!updated) {
    console.log("No hero scenes needed slug backfill.");
    return;
  }
  catalog.updatedAt = new Date().toISOString();
  fs.writeFileSync(catalogPath, `${JSON.stringify(catalog, null, 2)}\n`);
  console.log(`Backfilled seo_slug on ${updated} hero scene(s) in ${catalogPath}`);
}

main();