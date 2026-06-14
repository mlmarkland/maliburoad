import { readFileSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, "..");

const urlsFile =
  process.argv.find((a) => a.startsWith("--urls="))?.split("=")[1] ||
  join(root, "docs", "research", "top25-film-urls.txt");
const outCsv =
  process.argv.find((a) => a.startsWith("--out="))?.split("=")[1] ||
  join(root, "docs", "research", "seo-audit-2025-2026.csv");

const urls = readFileSync(urlsFile, "utf8")
  .split("\n")
  .map((l) => l.trim())
  .filter(Boolean);

function csvEscape(value) {
  const s = String(value ?? "");
  return s.includes(",") || s.includes('"') ? `"${s.replace(/"/g, '""')}"` : s;
}

async function auditUrl(url) {
  const row = {
    url,
    title: "",
    has_robots: false,
    has_sitemap: false,
    has_llms: false,
    canonical: "",
    og_image: false,
    json_ld_movie: false,
    gptbot_policy: "unknown",
    notes: "",
  };

  try {
    const origin = new URL(url).origin;
    const [pageRes, robotsRes] = await Promise.all([
      fetch(url, { redirect: "follow", signal: AbortSignal.timeout(15000) }),
      fetch(`${origin}/robots.txt`, { signal: AbortSignal.timeout(10000) }).catch(() => null),
    ]);

    if (robotsRes?.ok) {
      const robots = await robotsRes.text();
      row.has_robots = true;
      row.has_sitemap = /sitemap/i.test(robots);
      if (/GPTBot[\s\S]*?Disallow:\s*\//im.test(robots)) row.gptbot_policy = "block";
      else if (/GPTBot/i.test(robots)) row.gptbot_policy = "allow";
    }

    const llmsRes = await fetch(`${origin}/llms.txt`, { signal: AbortSignal.timeout(8000) }).catch(
      () => null
    );
    row.has_llms = llmsRes?.ok || false;

    if (!pageRes.ok) {
      row.notes = `HTTP ${pageRes.status}`;
      return row;
    }

    const html = await pageRes.text();
    row.title = (html.match(/<title>([^<]*)<\/title>/i) || [])[1] || "";
    row.canonical = (html.match(/<link[^>]+rel=["']canonical["'][^>]+href=["']([^"']+)["']/i) || [])[1] || "";
    row.og_image = /og:image/i.test(html);
    row.json_ld_movie = /"@type"\s*:\s*"Movie"/i.test(html) || /schema\.org\/Movie/i.test(html);
  } catch (err) {
    row.notes = err.message;
  }

  return row;
}

const header = [
  "url",
  "title",
  "has_robots",
  "has_sitemap",
  "has_llms",
  "canonical",
  "og_image",
  "json_ld_movie",
  "gptbot_policy",
  "notes",
];

const rows = [];
for (const url of urls) {
  process.stdout.write(`Auditing ${url}...\n`);
  rows.push(await auditUrl(url));
}

const csv = [
  header.join(","),
  ...rows.map((r) => header.map((h) => csvEscape(r[h])).join(",")),
].join("\n");

writeFileSync(outCsv, csv, "utf8");
console.log(`Wrote ${rows.length} rows → ${outCsv}`);