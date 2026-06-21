import { chromium } from "playwright";

const STUDIO_URL =
  process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";

const passes = [];
const failures = [];

function pass(msg) {
  passes.push(msg);
}

function fail(msg) {
  failures.push(msg);
}

async function isVisible(page, selector) {
  return page.evaluate((sel) => {
    const el = document.querySelector(sel);
    if (!el || el.hidden) return false;
    const style = getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden";
  }, selector);
}

async function waitForSceneGallery(page) {
  await page.waitForFunction(
    () => {
      const cards = document.querySelectorAll(".asset-card").length;
      const status = document.getElementById("studio-action-status")?.textContent || "";
      const customStatus = document.getElementById("custom-status")?.textContent || "";
      const loading = /loading/i.test(status) || /loading/i.test(customStatus);
      if (document.querySelector(".gallery-empty")) return false;
      return cards > 0 && !loading;
    },
    { timeout: 20000 }
  );
  await page
    .waitForFunction(
      () => {
        const cards = document.querySelectorAll(".asset-card").length;
        const panel = document.getElementById("timeline-panel");
        return cards >= 9 || Boolean(panel && !panel.hidden);
      },
      { timeout: 20000 }
    )
    .catch(() => {});
}

async function waitForTimelinePanel(page) {
  await page.waitForFunction(
    () => {
      const panel = document.getElementById("timeline-panel");
      return Boolean(panel && !panel.hidden);
    },
    { timeout: 15000 }
  );
}

async function waitForTrimPreview(page) {
  const readyNow = await page.evaluate(() => {
    const wrap = document.getElementById("timeline-preview-wrap");
    const video = document.getElementById("timeline-preview");
    if (!video) return false;
    if (wrap?.classList.contains("timeline-preview-wrap--error")) return false;
    return Boolean(video.getAttribute("src") || video.currentSrc);
  });

  let clipMeta = { cached: readyNow };
  if (!readyNow) {
    const response = await page.waitForResponse(
      (resp) => resp.url().includes("/preview-clip") && resp.status() === 200,
      { timeout: 45000 }
    );
    clipMeta = await response.json();
  }

  await page.waitForFunction(
    () => {
      const wrap = document.getElementById("timeline-preview-wrap");
      const video = document.getElementById("timeline-preview");
      if (!wrap || wrap.hidden || !video) return false;
      if (wrap.classList.contains("timeline-preview-wrap--error")) return false;
      return Boolean(video.getAttribute("src") || video.currentSrc);
    },
    { timeout: 15000 }
  );

  if (!clipMeta?.url && !readyNow) {
    throw new Error("preview-clip response missing url");
  }
  return clipMeta;
}

async function state(page, label) {
  return page.evaluate((label) => {
    const model = document.getElementById("studio-gen-model");
    const modelBar = document.querySelector(".studio-model-bar");
    const outQuick = document.getElementById("output-mode");
    const outCustom = document.getElementById("custom-output-mode");
    const promptQuick = document.getElementById("quick-text-field");
    const promptCustom = document.getElementById("custom-text-field");
    const resQuick = document.getElementById("quick-gen-advanced");
    const resCustom = document.getElementById("custom-gen-advanced");
    const stylePackField = document.getElementById("style-pack")?.closest(".studio-field");
    const stylePack = document.getElementById("style-pack");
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
      stylePackHidden: stylePackField?.hidden,
      stylePackOpts: stylePack
        ? Array.from(stylePack.options).map((o) => o.value)
        : [],
      customStyleOpts: customStyle
        ? Array.from(customStyle.options).map((o) => o.value)
        : [],
      sceneCount: document.querySelectorAll(".asset-card").length,
      createDisabled: document.getElementById("custom-create-btn")?.disabled,
      quickSceneOpts: document.getElementById("quick-scene")?.options?.length || 0,
      customStatus: document.getElementById("custom-status")?.textContent || "",
      failureHidden: document.getElementById("studio-failure-toast")?.hidden,
      timelinePanelHidden: document.getElementById("timeline-panel")?.hidden,
      timelinePreviewSrc:
        document.getElementById("timeline-preview")?.getAttribute("src") || "",
      timelinePreviewError: document
        .getElementById("timeline-preview-wrap")
        ?.classList.contains("timeline-preview-wrap--error"),
    };
  }, label);
}

const grokAnimatedLabel = (opts) =>
  (opts || []).some((o) => o.v === "animated" && /grok/i.test(o.t));

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });

const pageErrors = [];
page.on("pageerror", (err) => pageErrors.push(String(err)));

const results = [];
let sceneClick = null;

try {
  await page.goto(STUDIO_URL, { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForTimeout(2500);

  results.push(await state(page, "initial-quick"));

  await page.click('input[name="quick-lane"][value="scene"]');
  await page.waitForTimeout(500);
  results.push(await state(page, "quick-scene-grok"));

  await page.click("#mode-custom");
  await page.waitForTimeout(400);
  results.push(await state(page, "custom-model-bar-visible"));

  await page.click('.source-tab[data-type="scene"]');
  await waitForSceneGallery(page);
  await waitForTimelinePanel(page).catch(() => {});
  results.push(await state(page, "custom-movie-grok"));

  await page.selectOption("#custom-output-mode", "animated");
  await page.waitForTimeout(400);
  results.push(await state(page, "custom-scene-animated-styles"));

  const modelIds = await page.evaluate(() =>
    Array.from(document.getElementById("studio-gen-model")?.options || []).map((o) => o.value)
  );
  if (modelIds.includes("runway")) {
    await page.selectOption("#studio-gen-model", "runway");
    await page.waitForTimeout(400);
    results.push(await state(page, "custom-movie-runway"));
  }

  await page.click("#mode-quick");
  await page.waitForTimeout(400);
  results.push(await state(page, "quick-after-custom-runway"));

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

  // Desktop trim preview — scene card + timeline + preview-clip
  await page.click('.source-tab[data-type="scene"]');
  await waitForSceneGallery(page);
  try {
    await waitForTimelinePanel(page);
    pass("desktop: timeline panel visible after scene select");
  } catch {
    fail("desktop: #timeline-panel not visible after scene select");
  }

  const sceneCount = await page.locator(".asset-card").count();
  if (sceneCount > 0) pass(`desktop: scene gallery loaded (${sceneCount} cards)`);
  else fail("desktop: scene gallery empty");

  const hasPreviewVideo = await page.evaluate(() =>
    Boolean(document.getElementById("timeline-preview"))
  );
  if (hasPreviewVideo) pass("desktop: #timeline-preview element present");
  else fail("desktop: #timeline-preview missing");

  let previewReady = false;
  let previewNote = "";
  try {
    const clip = await waitForTrimPreview(page);
    previewReady = true;
    previewNote = clip.cached ? "cached" : "fresh";
  } catch (e) {
    previewNote = String(e);
  }
  if (previewReady) {
    pass(`desktop: trim preview loaded (${previewNote})`);
  } else {
    fail(`desktop: trim preview did not load (${previewNote})`);
  }

  const previewWrapVisible = await isVisible(page, "#timeline-preview-wrap");
  if (previewWrapVisible) pass("desktop: #timeline-preview-wrap visible");
  else fail("desktop: #timeline-preview-wrap not visible");

  const previewError = await page.evaluate(() =>
    document
      .getElementById("timeline-preview-wrap")
      ?.classList.contains("timeline-preview-wrap--error")
  );
  if (!previewError) pass("desktop: trim preview wrap not in error state");
  else fail("desktop: trim preview wrap shows error state");

  results.push(await state(page, "desktop-trim-preview"));
} finally {
  console.log(
    JSON.stringify(
      {
        url: STUDIO_URL,
        results,
        sceneClick,
        passes,
        failures,
        pageErrors,
      },
      null,
      2
    )
  );
  await browser.close();
}

const initial = results.find((r) => r.label === "initial-quick");
const quickScene = results.find((r) => r.label === "quick-scene-grok");
const quickAfter = results.find((r) => r.label === "quick-after-custom-runway");
const customBar = results.find((r) => r.label === "custom-model-bar-visible");
const customAnimated = results.find((r) => r.label === "custom-scene-animated-styles");
const trimState = results.find((r) => r.label === "desktop-trim-preview");

const legacyBad =
  pageErrors.length ||
  results.some((r) => r.modelCount === 0) ||
  !initial?.modelBarHidden ||
  !quickScene?.modelBarHidden ||
  !quickAfter?.modelBarHidden ||
  customBar?.modelBarHidden ||
  !grokAnimatedLabel(quickScene?.quickOut) ||
  !grokAnimatedLabel(quickAfter?.quickOut) ||
  quickScene?.stylePackHidden ||
  !(quickScene?.stylePackOpts || []).includes("pack-psychedelic") ||
  !(customAnimated?.customStyleOpts || []).some((s) =>
    ["raw", "captioned", "psychedelic", "neo_noir", "meme"].includes(s)
  ) ||
  (initial?.customStatus || "").includes("Gallery could not load") ||
  (initial?.customStatus || "").includes("Could not load assets") ||
  (trimState?.sceneCount || 0) === 0 ||
  trimState?.createDisabled ||
  (sceneClick?.error && !sceneClick?.status) ||
  trimState?.timelinePreviewError ||
  (trimState && !trimState.timelinePreviewSrc);

if (legacyBad) {
  if (pageErrors.length) fail(`page errors: ${pageErrors.join("; ")}`);
  if (results.some((r) => r.modelCount === 0)) fail("model picker empty");
  if (!initial?.modelBarHidden) fail("initial: model bar should be hidden in Quick");
  if (!quickScene?.modelBarHidden) fail("quick scene: model bar should be hidden");
  if (!quickAfter?.modelBarHidden) fail("quick after custom: model bar should be hidden");
  if (customBar?.modelBarHidden) fail("custom: model bar should be visible");
  if (!grokAnimatedLabel(quickScene?.quickOut)) fail("quick scene: missing Grok animated label");
  if (!grokAnimatedLabel(quickAfter?.quickOut)) fail("quick after: missing Grok animated label");
  if (quickScene?.stylePackHidden) fail("quick scene: style pack field hidden");
  if (!(quickScene?.stylePackOpts || []).includes("pack-psychedelic")) {
    fail("quick scene: style pack missing pack-psychedelic");
  }
  const styleOpts = customAnimated?.customStyleOpts || [];
  const hasSceneOrImageStyles = styleOpts.some((s) =>
    ["raw", "captioned", "psychedelic", "neo_noir", "meme"].includes(s)
  );
  if (!hasSceneOrImageStyles) {
    fail(`custom animated: style options empty or unexpected (got ${JSON.stringify(styleOpts)})`);
  }
  if (trimState?.timelinePreviewError) fail("trim preview ended in error state");
  if (trimState && !trimState.timelinePreviewSrc) fail("trim preview video has no src");
  if (trimState?.createDisabled) fail("desktop: create button disabled after scene select");
}

if (trimState?.customStyleOpts?.some((s) => ["raw", "captioned"].includes(s))) {
  pass("desktop: scene clip styles (raw/captioned) after gallery settle");
}

console.log(`\nDesktop deep: ${passes.length} pass, ${failures.length} fail`);
for (const p of passes) console.log(`  ✓ ${p}`);
for (const f of failures) console.log(`  ✗ ${f}`);

process.exitCode = failures.length || legacyBad ? 1 : 0;