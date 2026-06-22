import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, "..");

const hubBase = process.env.MALIBUROAD_HUB_URL || "https://www.montgomerymarkland.com";
const apiBase = process.env.MALIBUROAD_API_URL || "https://api.montgomerymarkland.com";

const hubPages = [
  "/",
  "/watch.html",
  "/decode.html",
  "/studio.html",
  "/about.html",
  "/review.html",
];

const hubAssets = [
  "/js/config.js",
  "/js/studio.js",
  "/js/share-sheet.js",
  "/css/studio.css",
  "/data/fan-catalog.json",
  "/data/fan-templates.json",
  "/data/fan-scenes.json",
];

const apiPaths = [
  "/fan/catalog",
  "/fan/catalog?lite=1",
  "/fan/templates",
  "/fan/presets",
  "/fan/assets?type=still",
  "/fan/assets?type=onesheet",
  "/fan/assets?type=scene",
  "/fan/scenes",
  "/fan/assets/malibu-road-filmhub-4x3/thumb",
];

function fail(message) {
  console.error(`FAIL ${message}`);
  process.exitCode = 1;
}

async function checkUrl(url, { label, expectJson = false, mustInclude = [] } = {}) {
  const started = Date.now();
  const response = await fetch(url);
  const elapsed = Date.now() - started;
  const tag = label || url;

  if (!response.ok) {
    fail(`${tag} → HTTP ${response.status}`);
    return null;
  }

  if (expectJson) {
    try {
      const data = await response.json();
      for (const key of mustInclude) {
        if (!(key in data)) {
          fail(`${tag} → JSON missing key "${key}"`);
        }
      }
      console.log(`OK  ${response.status} ${elapsed}ms ${tag}`);
      return data;
    } catch (error) {
      fail(`${tag} → invalid JSON (${error.message})`);
      return null;
    }
  }

  const text = await response.text();
  for (const needle of mustInclude) {
    if (!text.includes(needle)) {
      fail(`${tag} → missing "${needle}"`);
    }
  }
  console.log(`OK  ${response.status} ${elapsed}ms ${tag}`);
  return text;
}

console.log(`Hub base: ${hubBase}`);
console.log(`API base: ${apiBase}`);
console.log("");

for (const path of hubPages) {
  await checkUrl(`${hubBase}${path}`, { label: `hub ${path}`, mustInclude: ["<html"] });
}

for (const path of hubAssets) {
  const expectJson = path.endsWith(".json");
  await checkUrl(`${hubBase}${path}`, {
    label: `asset ${path}`,
    expectJson,
    mustInclude: expectJson ? [] : [],
  });
}

await checkUrl(`${hubBase}/js/config.js`, {
  label: "studio config apiBase",
  mustInclude: ['apiBase: "https://api.montgomerymarkland.com"'],
});

await checkUrl(`${hubBase}/decode.html`, {
  label: "decode unlock → guided funnel CTA",
  mustInclude: [
    "decoder-studio-link",
    "Pick a remix style",
    "decoder=unlocked",
    "tab=guided",
  ],
});

await checkUrl(`${hubBase}/studio.html`, {
  label: "studio quick/guided/advanced markup",
  mustInclude: [
    "quick-panel",
    "guided-panel",
    "guided-preset-grid",
    "mode-guided",
    "custom-template",
    "gallery-prev",
    'id="mode-quick"',
    'data-studio-mode="quick"',
    'class="studio-model-bar" hidden',
    "decoder-toast",
    "Spoiler scenes unlocked — try Guided Remix",
  ],
});

await checkUrl(`${hubBase}/js/share-sheet.js`, {
  label: "share sheet download button",
  mustInclude: [
    "downloadPreview",
    "fan_download_click",
    "fan_studio_watch_click",
    "Watch on Tubi",
    "apiDownloadUrl",
    "share-btn--primary",
    "share-btn--watch",
  ],
});

const catalog = await checkUrl(`${apiBase}/fan/catalog`, {
  label: "api /fan/catalog",
  expectJson: true,
  mustInclude: ["assets"],
});
if (catalog?.assets) {
  const counts = {
    stills: catalog.assets.stills?.length ?? 0,
    onesheets: catalog.assets.onesheets?.length ?? 0,
    scenes: catalog.assets.scenes?.length ?? 0,
  };
  console.log(`     catalog assets: ${JSON.stringify(counts)}`);
  if (!counts.stills || !counts.scenes) {
    fail("catalog missing stills or scenes");
  }
}

for (const path of apiPaths.slice(1)) {
  await checkUrl(`${apiBase}${path}`, {
    label: `api ${path}`,
    expectJson: true,
  });
}

const localCatalog = join(root, "hub", "data", "fan-catalog.json");
try {
  const parsed = JSON.parse(readFileSync(localCatalog, "utf8"));
  if (!parsed.assets?.stills?.length || !parsed.assets?.scenes?.length) {
    fail("local hub/data/fan-catalog.json missing assets");
  } else {
    console.log(
      `OK  local fan-catalog.json stills=${parsed.assets.stills.length} scenes=${parsed.assets.scenes.length}`
    );
  }
} catch (error) {
  fail(`local fan-catalog.json → ${error.message}`);
}

if (process.exitCode) {
  console.log("\nHub path tests failed.");
  process.exit(process.exitCode);
}
console.log("\nAll hub path tests passed.");