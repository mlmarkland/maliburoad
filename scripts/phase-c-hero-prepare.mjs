#!/usr/bin/env node
/**
 * Phase C ENG prepare — draft marketing blurbs, ensure seo_slug, optional SEO publish for reviewed heroes.
 *
 * Does NOT auto-clear needs_review (Principal/director HITL).
 * Does NOT invent spoilers.
 *
 *   node scripts/phase-c-hero-prepare.mjs              # dry-run
 *   node scripts/phase-c-hero-prepare.mjs --apply      # write catalog
 *   node scripts/phase-c-hero-prepare.mjs --apply --seo-publish-reviewed
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const paths = [
  path.join(root, "services/api/data/fan-catalog.json"),
  path.join(root, "hub/data/fan-catalog.json"),
];

const apply = process.argv.includes("--apply");
const seoPublish = process.argv.includes("--seo-publish-reviewed");

function slugify(title, assetId) {
  const base = String(title || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
  return base || String(assetId || "scene").toLowerCase();
}

function draftBlurb(scene) {
  const meta = scene.metadata || {};
  const existing = (meta.marketing_blurb || "").trim();
  if (existing) return { blurb: existing, source: "existing" };

  const title = (scene.title || "").trim();
  const decode = (meta.decode_blurb || "").trim();
  const moods = (meta.mood_tags || []).slice(0, 3).join(", ");
  const locs = (meta.locations || []).slice(0, 2).join(" · ");
  const chars = (meta.characters || []).slice(0, 2).join(" & ");
  const era =
    (scene.browse && scene.browse.era_label) ||
    (title.match(/^(1960|1972|Present Day)/) || [])[0] ||
    "";

  // Prefer rewriting stub decode into a short public teaser
  if (decode && !/placeholder until director/i.test(decode) && !/fan browse placeholder/i.test(decode)) {
    const one = decode.split(/[.!?]/)[0].trim();
    if (one.length >= 24 && one.length <= 160) {
      return { blurb: one.endsWith(".") ? one : `${one}.`, source: "decode" };
    }
  }

  const parts = [];
  if (era) parts.push(era);
  if (moods) parts.push(moods);
  if (locs) parts.push(locs);
  const flavor = parts.length
    ? parts.join(" · ")
    : "a heat-shimmer moment from Malibu Road";
  const who = chars ? ` ${chars}.` : "";
  const teaser = `${title || "Malibu Road"} — ${flavor}.${who}`.replace(/\s+/g, " ").trim();
  return { blurb: teaser.slice(0, 220), source: "draft_title" };
}

function isTimecodeTitle(title) {
  return /\d{2}:\d{2}:\d{2}/.test(title || "") || /·\s*(Prelude|Noir|Climax)\s*—/i.test(title || "");
}

function prepare(catalog) {
  const scenes = catalog?.assets?.scenes || [];
  const stats = {
    heroes: 0,
    blurbs_added: 0,
    slugs_added: 0,
    seo_published: 0,
    reviewed: 0,
    skipped_seo_timecode_title: 0,
  };
  const changes = [];

  for (const scene of scenes) {
    const ops = scene.ops || (scene.ops = {});
    if (!ops.hero_scene) continue;
    stats.heroes += 1;
    const meta = scene.metadata || (scene.metadata = {});
    const reviewed = ops.needs_review === false;
    if (reviewed) stats.reviewed += 1;

    if (!ops.seo_slug) {
      ops.seo_slug = slugify(scene.title, scene.id);
      stats.slugs_added += 1;
      changes.push({ id: scene.id, op: "seo_slug", value: ops.seo_slug });
    }

    const { blurb, source } = draftBlurb(scene);
    if (!meta.marketing_blurb) {
      meta.marketing_blurb = blurb;
      meta.enrichment_source = meta.enrichment_source || `phase_c_${source}`;
      stats.blurbs_added += 1;
      changes.push({ id: scene.id, op: "marketing_blurb", source, preview: blurb.slice(0, 80) });
    }

    if (
      seoPublish &&
      reviewed &&
      !scene.is_spoiler &&
      ops.seo_slug &&
      meta.marketing_blurb &&
      !ops.seo_published
    ) {
      // Reviewed + blurb + slug → SEO lander. Timecode titles are OK for pipe;
      // Principal can retitle in Ops before GSC push for quality.
      if (isTimecodeTitle(scene.title)) {
        stats.skipped_seo_timecode_title += 0; // counted only for reporting
        stats.timecode_title_seo = (stats.timecode_title_seo || 0) + 1;
      }
      ops.seo_published = true;
      stats.seo_published += 1;
      changes.push({
        id: scene.id,
        op: "seo_published",
        slug: ops.seo_slug,
        timecode_title: isTimecodeTitle(scene.title),
      });
    }
  }

  const be = catalog.browse_enrichment || (catalog.browse_enrichment = {});
  be.hero_reviewed = stats.reviewed;
  be.phase_c_prepared_at = new Date().toISOString();
  be.note = seoPublish
    ? "Phase C prepare: draft blurbs + SEO publish on reviewed heroes"
    : "Phase C prepare: draft blurbs + slugs (SEO not published)";

  catalog.updatedAt = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  return { stats, changes };
}

function main() {
  const primary = paths[0];
  if (!fs.existsSync(primary)) {
    console.error("missing", primary);
    process.exit(1);
  }
  const catalog = JSON.parse(fs.readFileSync(primary, "utf8"));
  const { stats, changes } = prepare(catalog);

  console.log(JSON.stringify({ apply, seoPublish, stats, changeCount: changes.length, sample: changes.slice(0, 12) }, null, 2));

  if (!apply) {
    console.log("\nDry-run only. Re-run with --apply to write catalogs.");
    process.exit(0);
  }

  const payload = JSON.stringify(catalog, null, 2) + "\n";
  for (const p of paths) {
    const dir = path.dirname(p);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(p, payload, "utf8");
    console.log("wrote", p);
  }

  // Phase C pointer
  const outDir = path.join(root, "infra/green");
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(
    path.join(outDir, "LATEST-PHASE-C-PREPARE.json"),
    JSON.stringify({ updatedAt: catalog.updatedAt, stats, sample: changes.slice(0, 20) }, null, 2)
  );
}

main();
