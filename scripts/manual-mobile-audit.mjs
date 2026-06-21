import { chromium, devices } from "playwright";
import fs from "fs";
import path from "path";

const STUDIO_URL = "https://www.montgomerymarkland.com/studio.html";
const OUT = path.join("agent-tools", "mobile-audit");
const findings = [];

function note(level, msg) {
  findings.push({ level, msg });
  console.log(`[${level}] ${msg}`);
}

fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ ...devices["iPhone 12"] });
const page = await context.newPage();
const consoleErrors = [];
page.on("pageerror", (e) => consoleErrors.push(String(e)));
page.on("console", (m) => {
  if (m.type() === "error") consoleErrors.push(m.text());
});

await page.goto(STUDIO_URL, { waitUntil: "networkidle", timeout: 60000 });
await page.screenshot({ path: path.join(OUT, "01-quick.png"), fullPage: true });

const barVisible = await page.locator("#studio-action-bar").isVisible();
note(barVisible ? "PASS" : "FAIL", `Quick tab action bar visible: ${barVisible}`);

await page.click("#mode-custom");
await page.waitForTimeout(500);
await page.screenshot({ path: path.join(OUT, "02-advanced-source.png"), fullPage: true });

await page.click('.source-tab[data-type="scene"]');
await page.waitForFunction(
  () => document.querySelectorAll(".asset-card").length > 0,
  { timeout: 20000 }
);
await page.click("#studio-action-primary");
await page.waitForTimeout(600);
await page.screenshot({ path: path.join(OUT, "03-advanced-pick.png"), fullPage: true });

const hit = await page.evaluate(() => {
  const btn = document.getElementById("studio-action-primary");
  const r = btn.getBoundingClientRect();
  const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return {
    step: document.querySelector("#mobile-step-label")?.textContent?.trim(),
    topId: top?.id || top?.className,
    barZ: getComputedStyle(document.getElementById("studio-action-bar")).zIndex,
    bodyPad: getComputedStyle(document.body).paddingBottom,
  };
});
note(hit.topId === "studio-action-primary" ? "PASS" : "FAIL", `Pick step action bar on top: ${JSON.stringify(hit)}`);

await page.evaluate(() => document.querySelector(".asset-card")?.click());
await page.waitForTimeout(400);
await page.evaluate(() => document.getElementById("studio-action-primary")?.click());
await page.waitForTimeout(500);
await page.screenshot({ path: path.join(OUT, "04-advanced-trim.png"), fullPage: true });
note(
  (await page.locator("#mobile-step-label").textContent())?.includes("Trim") ? "PASS" : "FAIL",
  `Advanced trim step: ${(await page.locator("#mobile-step-label").textContent())?.trim()}`
);

await page.evaluate(() => document.getElementById("studio-action-primary")?.click());
await page.waitForTimeout(500);
await page.screenshot({ path: path.join(OUT, "05-advanced-output.png"), fullPage: true });

const grokTarget = await page.evaluate(() => {
  const f = document.getElementById("custom-grok-target-field");
  return f && !f.hidden && getComputedStyle(f).display !== "none";
});
note(grokTarget ? "PASS" : "FAIL", `Grok target field visible on output: ${grokTarget}`);

await page.selectOption("#custom-output-mode", "long_remix");
await page.waitForTimeout(300);
const grokExtend = await page.evaluate(() => {
  const f = document.getElementById("custom-grok-extend-field");
  return f && !f.hidden && getComputedStyle(f).display !== "none";
});
note(grokExtend ? "PASS" : "FAIL", `Grok extend field visible for extender: ${grokExtend}`);

await page.evaluate(() => document.getElementById("studio-action-primary")?.click());
await page.waitForTimeout(400);
await page.screenshot({ path: path.join(OUT, "06-advanced-create.png"), fullPage: true });
const summary = await page.locator("#mobile-create-summary-output").textContent();
note(/extender/i.test(summary || "") ? "PASS" : "FAIL", `Create summary: ${summary?.trim()}`);

await page.click("#mode-guided");
await page.waitForFunction(
  () => document.querySelectorAll(".guided-card[data-preset-id], .guided-bucket-card").length > 0,
  { timeout: 15000 }
);
await page.screenshot({ path: path.join(OUT, "07-guided-style.png"), fullPage: true });

let preset = page.locator(".guided-card[data-preset-id]").first();
if (!(await preset.count())) {
  await page.locator(".guided-bucket-card").first().click();
  await page.waitForTimeout(400);
  preset = page.locator(".guided-card[data-preset-id]").first();
}
await preset.click();
await page.evaluate(() => document.getElementById("studio-action-primary")?.click());
await page.waitForTimeout(400);
await page.screenshot({ path: path.join(OUT, "08-guided-scope.png"), fullPage: true });

const scope = page.locator('.guided-card[data-scope-id]:not([disabled])').first();
await scope.click();
await page.evaluate(() => document.getElementById("studio-action-primary")?.click());
await page.waitForFunction(
  () => {
    const btn = document.getElementById("studio-action-primary");
    return btn && !btn.disabled;
  },
  { timeout: 30000 }
);
await page.screenshot({ path: path.join(OUT, "09-guided-create.png"), fullPage: true });
note(
  !(await page.locator("#studio-action-primary").isDisabled()) ? "PASS" : "FAIL",
  "Guided create button enabled after prefetch"
);

if (consoleErrors.length === 0) note("PASS", "No console/page errors");
else note("FAIL", `Console errors (${consoleErrors.length}): ${consoleErrors.join(" | ")}`);

fs.writeFileSync(path.join(OUT, "findings.json"), JSON.stringify(findings, null, 2));
await browser.close();

const fails = findings.filter((f) => f.level === "FAIL").length;
console.log(`\nManual audit: ${findings.length - fails} passed, ${fails} failed`);
process.exitCode = fails ? 1 : 0;