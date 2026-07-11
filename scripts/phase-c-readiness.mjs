#!/usr/bin/env node
/**
 * Phase C readiness — hero curation + SEO + conversion gates (ENG surface).
 * Usage: node scripts/phase-c-readiness.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const catalogPath = path.join(root, "services/api/data/fan-catalog.json");

const TARGETS = {
  heroReviewed: 24, // of 32
  seoPublished: 16,
  blurbCoverage: 24,
};

function loadCatalog() {
  const raw = JSON.parse(fs.readFileSync(catalogPath, "utf8"));
  const scenes = raw?.assets?.scenes || [];
  const heroes = scenes.filter((s) => s?.ops?.hero_scene || s?.hero_scene);
  return { raw, scenes, heroes };
}

function main() {
  const { raw, scenes, heroes } = loadCatalog();
  const reviewed = heroes.filter((h) => h?.ops?.needs_review === false);
  const seo = heroes.filter(
    (h) =>
      h?.ops?.seo_published === true &&
      h?.ops?.needs_review === false &&
      !h?.is_spoiler &&
      h?.ops?.seo_slug
  );
  const blurbs = heroes.filter((h) => h?.metadata?.marketing_blurb);
  const needsReview = heroes.filter((h) => h?.ops?.needs_review !== false);
  const readyForSeo = reviewed.filter(
    (h) =>
      !h?.is_spoiler &&
      h?.ops?.seo_slug &&
      !h?.ops?.seo_published &&
      h?.metadata?.marketing_blurb
  );

  const be = raw.browse_enrichment || {};
  const report = {
    updatedAt: new Date().toISOString(),
    phase: "C",
    catalog: catalogPath,
    totals: {
      scenes: scenes.length,
      heroes: heroes.length,
      hero_target: be.hero_target ?? 32,
      reviewed: reviewed.length,
      seo_published: seo.length,
      with_marketing_blurb: blurbs.length,
      needs_review: needsReview.length,
      ready_for_seo_publish: readyForSeo.length,
      acts_mode: raw?.assets?.film?.acts_mode || "unknown",
    },
    targets: TARGETS,
    gaps: {
      reviewed_remaining: Math.max(0, TARGETS.heroReviewed - reviewed.length),
      seo_remaining: Math.max(0, TARGETS.seoPublished - seo.length),
      blurb_remaining: Math.max(0, TARGETS.blurbCoverage - blurbs.length),
    },
    next_eng: [
      "Ops › Hero scenes: review until ≥24 needs_review=false (HITL Montgomery)",
      "Add marketing_blurb + Publish to SEO on reviewed non-spoilers",
      "pwsh scripts/deploy-hub-green.ps1 (fetch thumbs → build → verify:seo)",
      "GSC: submit sitemap.xml per docs/gsc-handoff.md",
      "Conversion: scorecard funnel fields + PlaceWorkflow PR-1b-f",
    ],
    sample_needs_review: needsReview.slice(0, 8).map((h) => ({
      id: h.id,
      title: h.title || h?.metadata?.title,
      seo_slug: h?.ops?.seo_slug,
      has_blurb: Boolean(h?.metadata?.marketing_blurb),
    })),
    sample_ready_for_seo: readyForSeo.slice(0, 8).map((h) => ({
      id: h.id,
      title: h.title || h?.metadata?.title,
      seo_slug: h?.ops?.seo_slug,
    })),
  };

  const outDir = path.join(root, "infra/green");
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, "LATEST-PHASE-C.json");
  fs.writeFileSync(outFile, JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  console.log(`\nWrote ${outFile}`);
  const okReviewed = reviewed.length >= TARGETS.heroReviewed;
  const okSeo = seo.length >= TARGETS.seoPublished;
  process.exitCode = okReviewed && okSeo ? 0 : 2;
}

main();
