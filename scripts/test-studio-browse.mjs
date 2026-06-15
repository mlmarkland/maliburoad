import { chromium } from "playwright";

const url = process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();

await page.goto(url, { waitUntil: "networkidle", timeout: 60000 });
await page.click("#mode-custom");
await page.click('.source-tab[data-type="scene"]');
await page.waitForFunction(
  () => (document.getElementById("movie-browse-count")?.textContent || "").includes("of 886"),
  { timeout: 30000 }
);

const cell = await page.$('.movie-browse-matrix__cell[data-act="2"][data-segment="2"]');
if (cell) await cell.click();
await page.waitForFunction(
  () => document.querySelectorAll("#asset-gallery .asset-card").length > 20,
  { timeout: 30000 }
);

const result = await page.evaluate(() => ({
  label: document.getElementById("movie-browse-label")?.textContent || "",
  cards: document.querySelectorAll("#asset-gallery .asset-card").length,
  navHidden: document.getElementById("gallery-nav")?.hidden,
  matrixVisible: getComputedStyle(document.getElementById("movie-browse-matrix")).display !== "none",
}));

console.log(JSON.stringify(result, null, 2));
await browser.close();

const ok =
  result.cards > 0 &&
  result.navHidden &&
  (result.label.includes("1972") || result.label.includes("A2.2"));
process.exitCode = ok ? 0 : 1;