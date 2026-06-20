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
    const modelBar = document.querySelector(".studio-model-bar");
    const outQuick = document.getElementById("output-mode");
    const outCustom = document.getElementById("custom-output-mode");
    const promptQuick = document.getElementById("quick-text-field");
    const promptCustom = document.getElementById("custom-text-field");
    const resQuick = document.getElementById("quick-gen-advanced");
    const resCustom = document.getElementById("custom-gen-advanced");
    const quickStyleField = document.getElementById("quick-style-field");
    const quickStyle = document.getElementById("quick-style");
    const customStyle = document.getElementById("custom-style");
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
      modelBarHidden: modelBar?.hidden,
      quickPanel: !document.getElementById("quick-panel")?.hidden,
      customPanel: !document.getElementById("custom-panel")?.hidden,
      quickOut: visibleOpts(outQuick),
      customOut: visibleOpts(outCustom),
      quickPromptHidden: promptQuick?.hidden,
      customPromptHidden: promptCustom?.hidden,
      quickResHidden: resQuick?.hidden,
      customResHidden: resCustom?.hidden,
      quickStyleHidden: quickStyleField?.hidden,
      quickStyleOpts: quickStyle
        ? Array.from(quickStyle.options).map((o) => o.value)
        : [],
      customStyleOpts: customStyle
        ? Array.from(customStyle.options).map((o) => o.value)
        : [],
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

// Quick scene lane — output modes stay Grok regardless of Advanced model picker
await page.click('input[name="quick-lane"][value="scene"]');
await page.waitForTimeout(500);
results.push(await state("quick-scene-grok"));

// Advanced tab exposes model bar; model changes affect Custom only
await page.click("#mode-custom");
await page.waitForTimeout(400);
results.push(await state("custom-model-bar-visible"));

await page.click('.source-tab[data-type="scene"]');
await page.waitForTimeout(15000);
results.push(await state("custom-movie-grok"));

await page.selectOption("#custom-output-mode", "animated");
await page.waitForTimeout(400);
results.push(await state("custom-scene-animated-styles"));

const modelIds = await page.evaluate(() =>
  Array.from(document.getElementById("studio-gen-model")?.options || []).map((o) => o.value)
);
if (modelIds.includes("runway")) {
  await page.selectOption("#studio-gen-model", "runway");
  await page.waitForTimeout(400);
  results.push(await state("custom-movie-runway"));
}

// Back to Quick — model bar hidden; Quick output still Grok
await page.click("#mode-quick");
await page.waitForTimeout(400);
results.push(await state("quick-after-custom-runway"));

// Check if create works on scene
let sceneClick = null;
await page.click("#mode-custom");
await page.waitForTimeout(300);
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
const quickScene = results.find((r) => r.label === "quick-scene-grok");
const quickAfter = results.find((r) => r.label === "quick-after-custom-runway");
const customBar = results.find((r) => r.label === "custom-model-bar-visible");
const grokAnimatedLabel = (opts) =>
  (opts || []).some((o) => o.v === "animated" && /grok/i.test(o.t));

const customAnimated = results.find((r) => r.label === "custom-scene-animated-styles");

const bad =
  pageErrors.length ||
  results.some((r) => r.modelCount === 0) ||
  !initial?.modelBarHidden ||
  !quickScene?.modelBarHidden ||
  !quickAfter?.modelBarHidden ||
  customBar?.modelBarHidden ||
  !grokAnimatedLabel(quickScene?.quickOut) ||
  !grokAnimatedLabel(quickAfter?.quickOut) ||
  quickScene?.quickStyleHidden ||
  !(quickScene?.quickStyleOpts || []).includes("psychedelic") ||
  !(customAnimated?.customStyleOpts || []).includes("psychedelic") ||
  (initial?.customStatus || "").includes("Gallery could not load") ||
  (initial?.customStatus || "").includes("Could not load assets") ||
  results.some((r) => r.label.startsWith("custom-movie") && r.sceneCount === 0) ||
  results.some((r) => r.label === "custom-movie-grok" && r.createDisabled) ||
  (sceneClick?.error && !sceneClick?.status);

process.exitCode = bad ? 1 : 0;