import { chromium, devices } from "playwright";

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
      return cards > 0 && !loading;
    },
    { timeout: 20000 }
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

async function clickActionPrimary(page) {
  await page.waitForFunction(
    () => {
      const btn = document.getElementById("studio-action-primary");
      if (!btn || btn.disabled) return false;
      const status = document.getElementById("studio-action-status")?.textContent || "";
      return !/loading/i.test(status);
    },
    { timeout: 15000 }
  );

  const btn = page.locator("#studio-action-primary");
  try {
    await btn.click({ timeout: 8000 });
  } catch {
    await page.evaluate(() => document.getElementById("studio-action-primary")?.click());
    await page.waitForTimeout(300);
  }
}

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ ...devices["iPhone 12"] });

try {
  await page.goto(STUDIO_URL, { waitUntil: "networkidle", timeout: 60000 });

  if (await page.locator("#remix-history-toggle").count()) {
    pass("history: remix toggle present");
  } else {
    fail("history: #remix-history-toggle missing");
  }

  const historyDom = await page.evaluate(() => ({
    drawer: Boolean(document.getElementById("remix-history-drawer")),
    list: Boolean(document.getElementById("remix-history-list")),
    endpoint: document.getElementById("remix-history-drawer")?.dataset.historyEndpoint || "",
  }));
  if (historyDom.drawer && historyDom.list) {
    pass("history: drawer and list elements present");
  } else {
    fail("history: drawer or list element missing");
  }

  if (historyDom.endpoint === "/fan/jobs/history") {
    pass(`history: fetch path wired (${historyDom.endpoint})`);
  } else {
    fail(`history: expected /fan/jobs/history (got "${historyDom.endpoint}")`);
  }

  await page.route("**/fan/jobs/history**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ jobs: [], next_cursor: null }),
    });
  });
  const historyFetch = page.waitForResponse(
    (resp) => resp.url().includes("/fan/jobs/history") && resp.status() === 200,
    { timeout: 15000 }
  );
  await page.click("#remix-history-toggle");
  await historyFetch;
  const drawerOpen = await page.evaluate(() =>
    document.getElementById("remix-history-drawer")?.classList.contains("open")
  );
  if (drawerOpen) pass("history: drawer opens and history fetch succeeds");
  else fail("history: drawer did not open on toggle");
  await page.click("#remix-history-close");
  await page.waitForTimeout(200);

  await page.click("#mode-custom");
  await page.waitForTimeout(400);
  await page.click('.source-tab[data-type="scene"]');
  await waitForSceneGallery(page);
  await clickActionPrimary(page);
  await page.waitForTimeout(400);

  const pickLabel = (await page.locator("#mobile-step-label").textContent()) || "";
  if (pickLabel.includes("Pick")) pass(`advanced: pick step (${pickLabel.trim()})`);
  else fail(`advanced: expected pick step (got "${pickLabel.trim()}")`);

  const cardCount = await page.locator(".asset-card").count();
  if (cardCount) {
    await page.evaluate(() => document.querySelector(".asset-card")?.click());
    await page.waitForTimeout(300);
    pass("advanced: selected first scene card");
  } else {
    fail("advanced: no scene cards in gallery");
  }

  await clickActionPrimary(page);
  await page.waitForTimeout(400);
  const trimLabel = (await page.locator("#mobile-step-label").textContent()) || "";
  if (trimLabel.includes("Trim")) pass(`advanced: trim step (${trimLabel.trim()})`);
  else fail(`advanced: expected trim step (got "${trimLabel.trim()}")`);

  const hasPreviewVideo = await page.evaluate(() => Boolean(document.getElementById("timeline-preview")));
  if (hasPreviewVideo) pass("advanced: trim preview video element on trim step");
  else fail("advanced: #timeline-preview missing on trim step");

  let previewReady = false;
  let previewNote = "";
  try {
    const state = await waitForTrimPreview(page);
    previewReady = true;
    previewNote = state.cached ? "cached" : "fresh";
  } catch {
    previewReady = false;
  }
  if (previewReady) {
    pass(`advanced: trim preview loaded on trim step (${previewNote})`);
  } else {
    fail("advanced: trim preview did not load on trim step");
  }

  const previewWrapVisible = await isVisible(page, "#timeline-preview-wrap");
  if (previewWrapVisible) pass("advanced: trim preview wrap visible on trim step");
  else fail("advanced: #timeline-preview-wrap not visible on trim step");

  await clickActionPrimary(page);
  await page.waitForTimeout(500);
  const outputLabel = (await page.locator("#mobile-step-label").textContent()) || "";
  if (outputLabel.includes("Style")) pass(`advanced: output step (${outputLabel.trim()})`);
  else fail(`advanced: expected output step (got "${outputLabel.trim()}")`);

  const shortRemixText =
    (await page.locator("#custom-output-mode option:checked").textContent()) || "";
  if (/short remix/i.test(shortRemixText)) {
    pass(`advanced: grok short remix label (${shortRemixText.trim()})`);
  } else {
    fail(`advanced: expected Grok short remix label (got "${shortRemixText.trim()}")`);
  }

  if (await isVisible(page, "#custom-grok-target-field")) {
    pass("advanced: output length field visible for short remix");
  } else {
    fail("advanced: output length field missing on short remix output step");
  }

  if (!(await isVisible(page, "#custom-grok-extend-field"))) {
    pass("advanced: extend field hidden for short remix");
  } else {
    fail("advanced: extend field should be hidden for short remix");
  }

  await page.selectOption("#custom-output-mode", "long_remix");
  await page.waitForTimeout(300);

  const extenderText =
    (await page.locator("#custom-output-mode option:checked").textContent()) || "";
  if (/extender/i.test(extenderText)) {
    pass(`advanced: grok extender label (${extenderText.trim()})`);
  } else {
    fail(`advanced: expected Grok extender label (got "${extenderText.trim()}")`);
  }

  if (await isVisible(page, "#custom-grok-extend-field")) {
    pass("advanced: add-after-reimagine field visible for extender");
  } else {
    fail("advanced: extend field missing on extender output step");
  }

  const promptHint = (await page.locator("#custom-text-hint").textContent()) || "";
  if (/auto-crafts a remix prompt/i.test(promptHint)) {
    pass("advanced: optional prompt hint mentions auto-craft");
  } else {
    fail(`advanced: prompt hint missing auto-craft copy (got "${promptHint.trim()}")`);
  }

  await clickActionPrimary(page);
  await page.waitForTimeout(400);

  if (await isVisible(page, "#mobile-create-summary")) {
    pass("advanced: mobile create summary visible");
  } else {
    fail("advanced: mobile create summary not visible on create step");
  }

  const summaryOutput =
    (await page.locator("#mobile-create-summary-output").textContent()) || "";
  if (/extender/i.test(summaryOutput)) {
    pass(`advanced: create summary shows extender (${summaryOutput.trim()})`);
  } else {
    fail(`advanced: create summary missing extender (got "${summaryOutput.trim()}")`);
  }

  await page.locator("#mode-guided").waitFor({ state: "visible", timeout: 15000 });
  await page.click("#mode-guided");
  await page.waitForTimeout(600);

  let guidedCardsReady = false;
  try {
    await page.waitForFunction(
      () => {
        const guidedPanel = document.getElementById("guided-panel");
        if (!guidedPanel || guidedPanel.hidden) return false;
        return (
          document.querySelectorAll(".guided-card[data-preset-id], .guided-bucket-card").length >
          0
        );
      },
      { timeout: 45000 }
    );
    guidedCardsReady = true;
  } catch (err) {
    fail(`guided: preset cards not rendered after mode switch (${err})`);
  }

  if (!guidedCardsReady) {
    throw new Error("guided-abort");
  }

  let preset = page.locator(".guided-card[data-preset-id]").first();
  if (!(await preset.count())) {
    const bucket = page.locator(".guided-bucket-card").first();
    if (await bucket.count()) {
      await bucket.click();
      await page.waitForFunction(
        () => document.querySelectorAll(".guided-card[data-preset-id]").length > 0,
        { timeout: 10000 }
      );
      preset = page.locator(".guided-card[data-preset-id]").first();
    }
  }
  if (await preset.count()) {
    await preset.click();
    pass("guided: selected first preset");
  } else {
    fail("guided: no preset cards");
  }

  await clickActionPrimary(page);
  await page.waitForTimeout(300);

  const scopeLabel = (await page.locator("#guided-step-label").textContent()) || "";
  if (scopeLabel.includes("scope")) pass(`guided: scope step (${scopeLabel.trim()})`);
  else fail(`guided: expected scope step (got "${scopeLabel.trim()}")`);

  const scopeChip =
    (await page.locator('.guided-card[data-scope-id="longer"]:not([disabled])').count())
      ? page.locator('.guided-card[data-scope-id="longer"]:not([disabled])')
      : page.locator(".guided-card[data-scope-id]:not([disabled])").first();
  if (await scopeChip.count()) {
    const scopeId = await scopeChip.getAttribute("data-scope-id");
    await scopeChip.click();
    pass(`guided: selected scope (${scopeId})`);
  } else {
    fail("guided: no enabled scope chips");
  }

  await clickActionPrimary(page);

  const createLabel = (await page.locator("#guided-step-label").textContent()) || "";
  if (createLabel.includes("Create")) pass(`guided: create step (${createLabel.trim()})`);
  else fail(`guided: expected create step (got "${createLabel.trim()}")`);

  const guidedHeader = await isVisible(page, "#guided-step-header");
  if (guidedHeader) pass("guided: step header visible on create");
  else fail("guided: step header hidden on create");

  let createReady = false;
  try {
    await page.waitForFunction(
      () => {
        const btn = document.getElementById("studio-action-primary");
        if (!btn || btn.disabled) return false;
        const status = document.getElementById("studio-action-status")?.textContent || "";
        return !/wait a moment|crafting|picking|weaving/i.test(status);
      },
      { timeout: 30000 }
    );
    createReady = true;
  } catch {
    createReady = false;
  }

  const actionStatus = (await page.locator("#studio-action-status").textContent()) || "";
  if (createReady) {
    pass(`guided: create step operational (${actionStatus.trim() || "ready"})`);
  } else {
    fail(`guided: create not ready after prefetch (status "${actionStatus.trim()}")`);
  }
} catch (err) {
  if (String(err?.message || err) !== "guided-abort") {
    fail(`unexpected: ${err}`);
  }
} finally {
  await browser.close();
}

console.log("Studio mobile deep test:");
for (const msg of passes) console.log(`  PASS  ${msg}`);
for (const msg of failures) console.log(`  FAIL  ${msg}`);
console.log(`\n${passes.length} passed, ${failures.length} failed`);
process.exitCode = failures.length ? 1 : 0;