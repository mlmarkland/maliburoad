/**
 * Studio QA harness — model bar flash, mode switches, console errors.
 */
import { chromium } from "playwright";

const url = process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();

const pageErrors = [];
const consoleErrors = [];
page.on("pageerror", (err) => pageErrors.push(String(err)));
page.on("console", (msg) => {
  if (msg.type() === "error") consoleErrors.push(msg.text());
});

async function modelBarState() {
  return page.evaluate(() => {
    const bar = document.querySelector(".studio-model-bar");
    const quick = document.getElementById("quick-panel");
    const custom = document.getElementById("custom-panel");
    const style = bar ? getComputedStyle(bar) : null;
    return {
      barHiddenAttr: bar?.hidden,
      barAriaHidden: bar?.getAttribute("aria-hidden"),
      barDisplay: style?.display,
      barVisible: bar && style?.display !== "none" && !bar.hidden,
      quickHidden: quick?.hidden,
      customHidden: custom?.hidden,
      studioReady: window.__studioReady === true,
    };
  });
}

const findings = [];

// --- 1. Model bar on first paint / early load ---
await page.goto(url, { waitUntil: "commit", timeout: 60000 });
const atCommit = await modelBarState();
findings.push({ check: "model-bar-at-commit", ...atCommit });

await page.waitForLoadState("domcontentloaded");
const atDom = await modelBarState();
findings.push({ check: "model-bar-at-domcontentloaded", ...atDom });

// Poll every 100ms for 3s to catch flash window
for (let i = 0; i < 30; i++) {
  const s = await modelBarState();
  if (s.barVisible) {
    findings.push({ check: `model-bar-visible-during-init-${i * 100}ms`, ...s });
    break;
  }
  await page.waitForTimeout(100);
}

await page.waitForLoadState("networkidle");
await page.waitForTimeout(500);
const afterIdle = await modelBarState();
findings.push({ check: "model-bar-after-networkidle", ...afterIdle });

// --- 2. Mode round-trip ---
await page.click("#mode-custom");
await page.waitForTimeout(300);
const onAdvanced = await modelBarState();
findings.push({ check: "model-bar-on-advanced", ...onAdvanced });

await page.click("#mode-quick");
await page.waitForTimeout(300);
const backQuick = await modelBarState();
findings.push({ check: "model-bar-back-quick", ...backQuick });

// --- 3. Quick lanes + output modes ---
await page.click('input[name="quick-lane"][value="scene"]');
await page.waitForTimeout(300);
const sceneLane = await page.evaluate(() => ({
  outputMode: document.getElementById("output-mode")?.value,
  quickResHidden: document.getElementById("quick-gen-advanced")?.hidden,
  animatedLabel: Array.from(document.getElementById("output-mode")?.options || [])
    .find((o) => o.value === "animated")?.textContent,
}));
findings.push({ check: "quick-scene-lane", ...sceneLane });

// --- 4. Advanced movie browse loads ---
await page.click("#mode-custom");
await page.click('.source-tab[data-type="scene"]');
await page.waitForTimeout(12000);
const browse = await page.evaluate(() => ({
  matrixVisible: !document.getElementById("movie-browse-matrix")?.hidden,
  cards: document.querySelectorAll(".asset-card").length,
  customStatus: document.getElementById("custom-status")?.textContent || "",
}));
findings.push({ check: "advanced-movie-browse", ...browse });

// --- 5. Share sheet markup present ---
const shareOk = await page.evaluate(() => !!document.querySelector("[data-share-sheet]") || !!window.MalibuShareSheet);
findings.push({ check: "share-sheet-global", present: shareOk });

// --- 6. Hard reload simulation ---
await page.reload({ waitUntil: "domcontentloaded" });
const reloadDom = await modelBarState();
findings.push({ check: "model-bar-after-hard-reload-dom", ...reloadDom });
for (let i = 0; i < 20; i++) {
  const s = await modelBarState();
  if (s.barVisible) {
    findings.push({ check: `model-bar-visible-after-reload-${i * 100}ms`, ...s });
    break;
  }
  await page.waitForTimeout(100);
}
await page.waitForLoadState("networkidle");
const reloadIdle = await modelBarState();
findings.push({ check: "model-bar-after-hard-reload-idle", ...reloadIdle });

const failures = [];

const isLocal = /^https?:\/\/(localhost|127\.0\.0\.1)/i.test(url);
const ignorableConsole = (text) =>
  isLocal &&
  (/CORS policy/i.test(text) ||
    /Failed to load resource/i.test(text) ||
    /net::ERR_FAILED/i.test(text));

const filteredConsole = consoleErrors.filter((line) => !ignorableConsole(line));

if (pageErrors.length) failures.push({ type: "pageErrors", items: pageErrors });
if (filteredConsole.length) failures.push({ type: "consoleErrors", items: filteredConsole });

const flashDuringInit = findings.filter(
  (f) =>
    (f.check.startsWith("model-bar-visible-during-init") ||
      f.check.startsWith("model-bar-visible-after-reload")) &&
    f.barVisible
);
if (flashDuringInit.length) failures.push({ type: "modelBarFlashDuringInit", samples: flashDuringInit });

if (atDom.barVisible) failures.push({ type: "modelBarVisibleAtDomContentLoaded", state: atDom });
if (reloadDom.barVisible) failures.push({ type: "modelBarVisibleAfterReloadDom", state: reloadDom });

if (!afterIdle.barHiddenAttr || afterIdle.barVisible) {
  failures.push({ type: "modelBarNotHiddenAfterInit", state: afterIdle });
}
if (onAdvanced.barHiddenAttr || !onAdvanced.barVisible) {
  failures.push({ type: "modelBarHiddenOnAdvanced", state: onAdvanced });
}
if (!backQuick.barHiddenAttr || backQuick.barVisible) {
  failures.push({ type: "modelBarVisibleOnQuickAfterRoundTrip", state: backQuick });
}
if (!sceneLane.animatedLabel?.toLowerCase().includes("grok")) {
  failures.push({ type: "quickSceneNotGrok", sceneLane });
}
if (browse.cards === 0) failures.push({ type: "movieBrowseEmpty", browse });

// Thumbnail smoke on Advanced tabs after ready
await page.waitForFunction(() => window.__studioReady === true, { timeout: 90000 });
await page.click("#mode-custom");
await page.waitForTimeout(800);
const stillThumbs = await page.evaluate(() => {
  const imgs = [...document.querySelectorAll("#asset-gallery .asset-thumb")];
  return {
    cards: imgs.length,
    loaded: imgs.filter((img) => img.src && img.naturalWidth > 0).length,
    empty: document.querySelector("#asset-gallery .gallery-empty")?.textContent || null,
  };
});
if (!stillThumbs.cards || !stillThumbs.loaded || stillThumbs.empty) {
  failures.push({ type: "stillThumbsMissing", stillThumbs });
}

console.log(JSON.stringify({ url, findings, failures, stillThumbs }, null, 2));
await browser.close();
process.exitCode = failures.length ? 1 : 0;