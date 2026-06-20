import { chromium } from "playwright";

const url = process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();

const thumbRequests = [];
const thumbResponses = [];
page.on("request", (req) => {
  if (req.url().includes("/fan/assets") && req.url().includes("thumb")) {
    thumbRequests.push({ url: req.url().slice(0, 120), method: req.method() });
  }
});
page.on("response", async (res) => {
  if (res.url().includes("/fan/assets") && res.url().includes("thumb")) {
    let body = null;
    try {
      body = await res.json();
    } catch {
      body = await res.text().catch(() => "");
    }
    thumbResponses.push({ status: res.status(), thumbs: body?.thumbs?.length, errors: body?.errors?.length });
  }
});

await page.goto(url, { waitUntil: "networkidle", timeout: 90000 });
await page.waitForFunction(() => window.__studioReady === true, { timeout: 90000 });
await page.click("#mode-custom");
await page.click('.source-tab[data-type="scene"]');
await page.waitForTimeout(15000);

const stats = await page.evaluate(() => {
  const imgs = Array.from(document.querySelectorAll("#asset-gallery .asset-thumb"));
  return {
    cards: imgs.length,
    withSrc: imgs.filter((i) => i.src).length,
    loaded: imgs.filter((i) => i.naturalWidth > 0).length,
    placeholder: imgs.filter((i) => i.classList.contains("asset-thumb--placeholder")).length,
    sampleSrc: imgs.find((i) => i.src)?.src?.slice(0, 80) || null,
    countLabel: document.getElementById("movie-browse-count")?.textContent,
  };
});

console.log(JSON.stringify({ stats, thumbRequests: thumbRequests.length, thumbResponses }, null, 2));
await browser.close();
process.exitCode = stats.loaded > 0 ? 0 : 1;