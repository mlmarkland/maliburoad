import { chromium, devices } from "playwright";

const STUDIO_URL =
  process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";

const passes = [];
const failures = [];
const pageErrors = [];

function pass(msg) {
  passes.push(msg);
}

function fail(msg) {
  failures.push(msg);
}

async function isElementVisible(page, selector) {
  return page.evaluate((sel) => {
    const el = document.querySelector(sel);
    if (!el) return false;
    if (el.hidden) return false;
    const style = getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden";
  }, selector);
}

const browser = await chromium.launch({ headless: true });
const iPhone = devices["iPhone 12"];
const context = await browser.newContext({ ...iPhone });
const page = await context.newPage();

page.on("pageerror", (err) => pageErrors.push(String(err)));

try {
  await page.goto(STUDIO_URL, { waitUntil: "networkidle", timeout: 60000 });
  pass(`loaded ${STUDIO_URL}`);

  await page
    .waitForFunction(
      () => {
        const el = document.getElementById("studio-rate-limit");
        return el && !el.hidden && (document.getElementById("studio-rate-label")?.textContent || "").includes("left");
      },
      { timeout: 20000 }
    )
    .catch(() => {});

  const grokMarkup = await page.evaluate(() => !!document.getElementById("studio-grok-progress"));
  if (grokMarkup) {
    pass("grok progress markup present");
  } else {
    fail("grok progress markup missing");
  }

  const grokPlanApi = await page.evaluate(async () => {
    const cfg = window.MALIBUROAD_CONFIG || {};
    const API = cfg.apiBase || "https://api.montgomerymarkland.com";
    const res = await fetch(`${API}/fan/jobs/plan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        workflow: "custom",
        source_type: "scene",
        asset_id: "scene-002",
        template_id: "scene_clip",
        style_id: "raw",
        aspect: "2.39:1",
        output_mode: "long_remix",
        gen_adapter: "grok_imagine",
        gen_extend_sec: 10,
      }),
    });
    if (!res.ok) return { ok: false, status: res.status };
    const data = await res.json();
    return { ok: true, summary: data?.grok_progress?.summary || "" };
  });
  if (grokPlanApi.ok && /Grok step/i.test(grokPlanApi.summary || "")) {
    pass(`grok plan API: ${grokPlanApi.summary}`);
  } else {
    fail(`grok plan API failed: ${JSON.stringify(grokPlanApi)}`);
  }

  if (await isElementVisible(page, "#studio-rate-limit")) {
    const rateLabel = (await page.locator("#studio-rate-label").textContent())?.trim() || "";
    if (/left this hour/i.test(rateLabel)) {
      pass(`rate limit meter visible: ${rateLabel}`);
    } else {
      fail(`rate limit meter label unexpected: ${rateLabel}`);
    }
  } else {
    fail("rate limit meter not visible after studio load");
  }

  if (await page.locator("[data-nav-toggle]").isVisible()) {
    pass("nav toggle visible at mobile viewport");
  } else {
    fail("nav toggle not visible at mobile viewport");
  }

  const quickPanelHidden = await page.evaluate(
    () => document.getElementById("quick-panel")?.hidden ?? true
  );
  if (!quickPanelHidden && (await isElementVisible(page, "#studio-action-bar"))) {
    pass("quick mode: #studio-action-bar visible on Quick tab");
  } else {
    fail("quick mode: #studio-action-bar not visible on Quick tab");
  }

  await page.click("#mode-guided");
  await page.waitForTimeout(400);

  let guidedPresetCount = await page.locator(".guided-card[data-preset-id]").count();
  if (guidedPresetCount < 3) {
    const bucket = page.locator(".guided-bucket-card").first();
    if (await bucket.count()) {
      await bucket.click();
      await page.waitForTimeout(300);
      guidedPresetCount = await page.locator(".guided-card[data-preset-id]").count();
    }
  }
  if (guidedPresetCount >= 3) {
    pass(`guided mode: preset cards rendered (${guidedPresetCount})`);
  } else {
    fail(`guided mode: expected preset cards (got ${guidedPresetCount})`);
  }

  if (await isElementVisible(page, "#studio-action-bar")) {
    pass("guided mode: mobile action bar visible");
  } else {
    fail("guided mode: mobile action bar not visible");
  }

  if (await isElementVisible(page, "#guided-step-header")) {
    pass("guided mode: #guided-step-header visible");
  } else {
    fail("guided mode: #guided-step-header not visible");
  }

  const guidedStepLabel = await page
    .locator("#guided-step-label")
    .textContent()
    .catch(() => "");
  if ((guidedStepLabel || "").includes("Pick style")) {
    pass(`guided mode: step label contains Pick style (${guidedStepLabel?.trim()})`);
  } else {
    fail(`guided mode: step label missing Pick style (got "${guidedStepLabel?.trim()}")`);
  }

  await page.click("#mode-custom");
  await page.waitForTimeout(400);

  if (await isElementVisible(page, "#mobile-step-header")) {
    pass("advanced mode: #mobile-step-header visible");
  } else {
    fail("advanced mode: #mobile-step-header not visible");
  }

  const stepLabel = await page
    .locator("#mobile-step-label")
    .textContent()
    .catch(() => "");
  if ((stepLabel || "").includes("Source")) {
    pass(`advanced mode: step label contains Source (${stepLabel?.trim()})`);
  } else {
    fail(`advanced mode: step label missing Source (got "${stepLabel?.trim()}")`);
  }

  await page.click('.source-tab[data-type="scene"]');
  let movieBrowseOk = false;
  try {
    await page.waitForFunction(
      () => {
        const chapters = document.getElementById("movie-browse-chapters");
        const chaptersVisible =
          chapters && !chapters.hidden && getComputedStyle(chapters).display !== "none";
        const rowCount = document.querySelectorAll(".chapter-row").length;
        return chaptersVisible || rowCount >= 1;
      },
      { timeout: 15000 }
    );
    movieBrowseOk = true;
  } catch {
    movieBrowseOk = false;
  }

  if (movieBrowseOk) {
    const rowCount = await page.locator(".chapter-row").count();
    pass(`movie tab: chapters ready (${rowCount} chapter rows)`);
  } else {
    fail("movie tab: #movie-browse-chapters not visible and no .chapter-row after 15s");
  }

  const funnelUrl = new URL(STUDIO_URL);
  funnelUrl.search = "decoder=unlocked&tab=guided";
  await page.evaluate(() => {
    localStorage.setItem("maliburoad_decoder", "1");
    localStorage.removeItem("maliburoad_decoder_toast");
  });
  await page.goto(funnelUrl.toString(), { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForFunction(() => window.__studioReady === true, { timeout: 90000 });

  const guidedFunnelActive = await page.evaluate(() => {
    const panel = document.getElementById("guided-panel");
    const tab = document.getElementById("mode-guided");
    return Boolean(panel && !panel.hidden && tab?.classList.contains("active"));
  });
  if (guidedFunnelActive) {
    pass("decoder funnel: Guided tab active on ?decoder=unlocked&tab=guided");
  } else {
    fail("decoder funnel: Guided tab not active after decoder=unlocked landing");
  }

  const decoderToastCopy = await page.evaluate(() => {
    const toast = document.getElementById("decoder-toast");
    if (!toast || toast.hidden) return "";
    return toast.querySelector(".decoder-toast-copy")?.textContent?.trim() || "";
  });
  if (/try Guided Remix/i.test(decoderToastCopy)) {
    pass(`decoder funnel: toast copy (${decoderToastCopy})`);
  } else {
    fail(`decoder funnel: expected Guided Remix toast (got "${decoderToastCopy}")`);
  }

  if (pageErrors.length === 0) {
    pass("no page errors");
  } else {
    fail(`page errors (${pageErrors.length}): ${pageErrors.join(" | ")}`);
  }
} catch (err) {
  fail(`unexpected error: ${err}`);
} finally {
  await browser.close();
}

console.log("Studio mobile test results:");
for (const msg of passes) console.log(`  PASS  ${msg}`);
for (const msg of failures) console.log(`  FAIL  ${msg}`);
console.log(`\n${passes.length} passed, ${failures.length} failed`);

process.exitCode = failures.length ? 1 : 0;