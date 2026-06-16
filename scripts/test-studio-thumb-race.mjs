/**
 * Reproduce Advanced-during-loadData race (slow catalog API).
 * Simulates eager clicks at domcontentloaded, then user retries after ready.
 */
import { chromium } from "playwright";

const url =
  process.argv[2] || process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();

const catalogDelayMs = Number(process.env.CATALOG_DELAY_MS || 4000);
await page.route("**/fan/catalog**", async (route) => {
  await new Promise((r) => setTimeout(r, catalogDelayMs));
  await route.continue();
});

await page.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 });

// Eager user clicks before catalog finishes loading
await page.click("#mode-custom").catch(() => {});
await page.click('.source-tab[data-type="still"]').catch(() => {});

const midRace = await page.evaluate(() => ({
  studioReady: window.__studioReady === true,
  customHidden: document.getElementById("custom-panel")?.hidden,
  empty: document.querySelector("#asset-gallery .gallery-empty")?.textContent || null,
}));

await page.waitForFunction(() => window.__studioReady === true, { timeout: 90000 });

// User opens Advanced again after the page settles (hard-refresh workflow)
if (midRace.customHidden) {
  await page.click("#mode-custom");
}
await page.click('.source-tab[data-type="still"]');
await page.waitForTimeout(4000);

const state = await page.evaluate(() => {
  const imgs = [...document.querySelectorAll("#asset-gallery .asset-thumb")];
  return {
    studioReady: window.__studioReady === true,
    catalogSource: window.__studioCatalogSource,
    customHidden: document.getElementById("custom-panel")?.hidden,
    cards: imgs.length,
    loaded: imgs.filter((img) => img.src && img.naturalWidth > 0).length,
    placeholder: imgs.filter((img) => img.classList.contains("asset-thumb--placeholder")).length,
    empty: document.querySelector("#asset-gallery .gallery-empty")?.textContent || null,
  };
});

console.log(JSON.stringify({ url, catalogDelayMs, midRace, state }, null, 2));
await browser.close();

const bad = state.cards === 0 || state.loaded === 0 || state.empty;
process.exitCode = bad ? 1 : 0;