/**
 * Pre-fetch hero scene thumbs from S3 for build-time scene landers.
 * Best-effort: skips when AWS creds absent (local dev uses seo.json ogImage fallback).
 */
import { mkdirSync, existsSync, readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, "..");
const catalogPath = join(root, "hub", "data", "fan-catalog.json");
const cacheDir = join(root, "hub", ".build-cache", "scene-thumbs");

const greenAccount = process.env.MALIBUROAD_GREEN_ACCOUNT || "371397508650";
const bucket =
  process.env.MALIBUROAD_CREATIVE_BUCKET ||
  `maliburoad-creatives-source-${greenAccount}`;
const region = process.env.AWS_DEFAULT_REGION || "us-east-1";

function seoHeroes(catalog) {
  const scenes = catalog?.assets?.scenes || [];
  return scenes.filter((scene) => {
    const ops = scene.ops || {};
    return ops.seo_published && !ops.needs_review && !scene.is_spoiler && ops.seo_slug;
  });
}

function awsCp(s3Uri, destPath) {
  const result = spawnSync(
    "aws",
    ["s3", "cp", s3Uri, destPath, "--region", region, "--only-show-errors"],
    { encoding: "utf8", shell: process.platform === "win32" }
  );
  return result.status === 0;
}

function hasAwsCreds() {
  return Boolean(
    process.env.AWS_ACCESS_KEY_ID ||
      process.env.AWS_PROFILE ||
      process.env.AWS_SESSION_TOKEN
  );
}

function main() {
  if (!existsSync(catalogPath)) {
    console.warn("fetch-hero-thumbs: no hub/data/fan-catalog.json — skip");
    return;
  }

  const catalog = JSON.parse(readFileSync(catalogPath, "utf8"));
  const heroes = seoHeroes(catalog);
  if (!heroes.length) {
    console.log("fetch-hero-thumbs: no seo_published heroes — skip");
    return;
  }

  if (!hasAwsCreds()) {
    console.warn("fetch-hero-thumbs: no AWS credentials — landers use ogImage fallback");
    return;
  }

  mkdirSync(cacheDir, { recursive: true });
  let fetched = 0;

  for (const scene of heroes) {
    const key = scene.thumb_key;
    if (!key) continue;
    const dest = join(cacheDir, `${scene.id}.webp`);
    const s3Uri = `s3://${bucket}/${key}`;
    if (awsCp(s3Uri, dest)) {
      fetched += 1;
    } else {
      console.warn(`fetch-hero-thumbs: failed ${scene.id} (${key})`);
    }
  }

  console.log(
    `fetch-hero-thumbs: cached ${fetched}/${heroes.length} thumb(s) → hub/.build-cache/scene-thumbs/`
  );
}

main();