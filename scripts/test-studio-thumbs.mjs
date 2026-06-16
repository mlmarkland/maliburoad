import { chromium } from "playwright";

const url = process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();

await page.goto(url, { waitUntil: "networkidle", timeout: 90000 });
await page.waitForFunction(() => window.__studioReady === true, { timeout: 90000 });

async function thumbStats(tab) {
  await page.click("#mode-custom");
  await page.click(`.source-tab[data-type="${tab}"]`);
  await page.waitForTimeout(tab === "scene" ? 12000 : 2500);

  return page.evaluate(() => {
    const imgs = Array.from(document.querySelectorAll("#asset-gallery .asset-thumb"));
    const withSrc = imgs.filter((img) => img.src && img.naturalWidth > 0);
    const placeholder = imgs.filter((img) => img.classList.contains("asset-thumb--placeholder"));
    return {
      cards: imgs.length,
      loaded: withSrc.length,
      placeholder: placeholder.length,
      empty: document.querySelector("#asset-gallery .gallery-empty")?.textContent || null,
    };
  });
}

const results = {
  still: await thumbStats("still"),
  onesheet: await thumbStats("onesheet"),
  scene: await thumbStats("scene"),
};

// Hard refresh then open Advanced only after studio ready
await page.reload({ waitUntil: "networkidle", timeout: 90000 });
await page.waitForFunction(() => window.__studioReady === true, { timeout: 90000 });
const hardRefreshStill = await thumbStats("still");

console.log(JSON.stringify({ results, hardRefreshStill }, null, 2));
await browser.close();

const ok = (s) => s.cards > 0 && s.loaded > 0 && !s.empty;
const bad = !ok(results.still) || !ok(results.onesheet) || !ok(results.scene) || !ok(hardRefreshStill);

process.exitCode = bad ? 1 : 0;