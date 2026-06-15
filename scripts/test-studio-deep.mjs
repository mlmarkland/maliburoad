import { chromium } from "playwright";

const url = process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();

const pageErrors = [];
page.on("pageerror", (err) => pageErrors.push(String(err)));

await page.goto(url, { waitUntil: "networkidle", timeout: 60000 });
await page.waitForTimeout(2500);

async function state(label) {
  return page.evaluate((label) => {
    const model = document.getElementById("studio-gen-model");
    const outQuick = document.getElementById("output-mode");
    const outCustom = document.getElementById("custom-output-mode");
    const promptQuick = document.getElementById("quick-text-field");
    const promptCustom = document.getElementById("custom-text-field");
    const resQuick = document.getElementById("quick-gen-advanced");
    const resCustom = document.getElementById("custom-gen-advanced");
    const visibleOpts = (sel) =>
      sel
        ? Array.from(sel.options)
            .filter((o) => !o.hidden && !o.disabled)
            .map((o) => ({ v: o.value, t: o.textContent }))
        : [];
    return {
      label,
      model: model?.value,
      modelCount: model?.options?.length || 0,
      quickPanel: !document.getElementById("quick-panel")?.hidden,
      customPanel: !document.getElementById("custom-panel")?.hidden,
      quickOut: visibleOpts(outQuick),
      customOut: visibleOpts(outCustom),
      quickPromptHidden: promptQuick?.hidden,
      customPromptHidden: promptCustom?.hidden,
      quickResHidden: resQuick?.hidden,
      customResHidden: resCustom?.hidden,
      sceneCount: document.querySelectorAll(".asset-card").length,
      createDisabled: document.getElementById("custom-create-btn")?.disabled,
      quickSceneOpts: document.getElementById("quick-scene")?.options?.length || 0,
      customStatus: document.getElementById("custom-status")?.textContent || "",
      failureHidden: document.getElementById("studio-failure-toast")?.hidden,
    };
  }, label);
}

const results = [];
results.push(await state("initial-quick"));

// Switch models on quick scene lane
await page.click('input[name="quick-lane"][value="scene"]');
await page.waitForTimeout(500);
results.push(await state("quick-scene-grok"));

const modelIds = await page.evaluate(() =>
  Array.from(document.getElementById("studio-gen-model")?.options || []).map((o) => o.value)
);
for (const model of ["runway", "kling", "pika", "luma"].filter((id) => modelIds.includes(id))) {
  await page.selectOption("#studio-gen-model", model);
  await page.waitForTimeout(400);
  results.push(await state(`quick-scene-${model}`));
}

// Custom Movie tab
await page.click("#mode-custom");
await page.click('.source-tab[data-type="scene"]');
await page.waitForTimeout(15000);
results.push(await state("custom-movie-grok"));

if (modelIds.includes("runway")) {
  await page.selectOption("#studio-gen-model", "runway");
  await page.waitForTimeout(400);
  results.push(await state("custom-movie-runway"));
}

// Check if create works on scene
let sceneClick = null;
try {
  await page.click("#custom-create-btn", { timeout: 3000 });
  await page.waitForTimeout(300);
  sceneClick = await page.evaluate(() => ({
    status: document.getElementById("custom-status")?.textContent || "",
    disabled: document.getElementById("custom-create-btn")?.disabled,
  }));
} catch (e) {
  sceneClick = { error: String(e) };
}

console.log(JSON.stringify({ url, results, sceneClick, pageErrors }, null, 2));
await browser.close();

const initial = results.find((r) => r.label === "initial-quick");
const bad =
  pageErrors.length ||
  results.some((r) => r.modelCount === 0) ||
  (initial?.customStatus || "").includes("Gallery could not load") ||
  (initial?.customStatus || "").includes("Could not load assets") ||
  results.some((r) => r.label.startsWith("custom-movie") && r.sceneCount === 0) ||
  (sceneClick?.error && !sceneClick?.status);

process.exitCode = bad ? 1 : 0;