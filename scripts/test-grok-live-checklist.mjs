/**
 * Grok Advanced v1 live checklist — rollout step 4 from
 * docs/superpowers/specs/2026-06-20-studio-advanced-grok-v1-design.md
 *
 * Checks: adapter configured, Studio UI matrix, job enqueue for 7 sourced workflows.
 * Set GROK_LIVE_SUBMIT=0 to skip live POST /fan/jobs (capabilities + UI only).
 */
import { chromium } from "playwright";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const API = process.env.MALIBUROAD_API_URL || "https://api.montgomerymarkland.com";
const STUDIO_URL = process.env.STUDIO_URL || "https://www.montgomerymarkland.com/studio.html";
const SUBMIT = process.env.GROK_LIVE_SUBMIT !== "0";

const STILL_ID = "313f4e9a-6e2d-44d6-a1e3-7b547d2223d2";
const ONESHEET_ID = "malibu-road-filmhub-4x3";
const SCENE_ID = "scene-002";
const SCENE_TRIM = { start_tc: "00:00:06.000", end_tc: "00:00:11.000" };

const WORKFLOWS = [
  {
    id: 1,
    name: "Still · Grok static image",
    payload: {
      workflow: "custom",
      source_type: "still",
      asset_id: STILL_ID,
      template_id: "poster_style",
      style_id: "neo_noir",
      aspect: "1:1",
      output_mode: "static",
      gen_adapter: "grok_imagine",
    },
    expectStatus: ["queued", "queued_external", "running", "complete"],
    grok: true,
  },
  {
    id: 2,
    name: "Still · Grok animated photo",
    payload: {
      workflow: "custom",
      source_type: "still",
      asset_id: STILL_ID,
      template_id: "poster_style",
      style_id: "neo_noir",
      aspect: "9:16",
      output_mode: "animated",
      gen_adapter: "grok_imagine",
      gen_resolution: "480p",
    },
    expectStatus: ["queued", "queued_external", "running"],
    grok: true,
  },
  {
    id: 3,
    name: "One-sheet · Grok static image",
    payload: {
      workflow: "custom",
      source_type: "onesheet",
      asset_id: ONESHEET_ID,
      template_id: "poster_style",
      style_id: "psychedelic",
      aspect: "1:1",
      output_mode: "static",
      gen_adapter: "grok_imagine",
    },
    expectStatus: ["queued", "queued_external", "running"],
    grok: true,
  },
  {
    id: 4,
    name: "One-sheet · Grok animated photo",
    payload: {
      workflow: "custom",
      source_type: "onesheet",
      asset_id: ONESHEET_ID,
      template_id: "poster_style",
      style_id: "psychedelic",
      aspect: "9:16",
      output_mode: "animated",
      gen_adapter: "grok_imagine",
      gen_resolution: "480p",
    },
    expectStatus: ["queued", "queued_external", "running"],
    grok: true,
  },
  {
    id: 5,
    name: "Scene · Mezzanine clip",
    payload: {
      workflow: "custom",
      source_type: "scene",
      asset_id: SCENE_ID,
      template_id: "scene_clip",
      style_id: "raw",
      aspect: "2.39:1",
      output_mode: "short_video",
      ...SCENE_TRIM,
    },
    expectStatus: ["queued", "running", "complete"],
    grok: false,
    pollComplete: true,
  },
  {
    id: 6,
    name: "Scene · Grok short remix",
    payload: {
      workflow: "custom",
      source_type: "scene",
      asset_id: SCENE_ID,
      template_id: "scene_clip",
      style_id: "raw",
      aspect: "9:16",
      output_mode: "animated",
      gen_adapter: "grok_imagine",
      gen_resolution: "480p",
      gen_target_sec: 6,
      ...SCENE_TRIM,
    },
    expectStatus: ["queued", "queued_external", "running"],
    grok: true,
  },
  {
    id: 7,
    name: "Scene · Grok extender",
    payload: {
      workflow: "custom",
      source_type: "scene",
      asset_id: SCENE_ID,
      template_id: "scene_clip",
      style_id: "raw",
      aspect: "9:16",
      output_mode: "long_remix",
      gen_adapter: "grok_imagine",
      gen_extend_sec: 5,
      ...SCENE_TRIM,
    },
    expectStatus: ["queued", "queued_external", "running"],
    grok: true,
  },
];

const passes = [];
const failures = [];

function pass(msg) {
  passes.push(msg);
}

function fail(msg) {
  failures.push(msg);
}

async function checkCapabilities() {
  const res = await fetch(`${API}/fan/gen/capabilities`);
  if (!res.ok) {
    fail(`capabilities HTTP ${res.status}`);
    return null;
  }
  const data = await res.json();
  const grok = (data.adapters || []).find((a) => a.id === "grok_imagine");
  if (!grok) {
    fail("grok_imagine missing from /fan/gen/capabilities");
    return null;
  }
  if (!grok.configured) {
    fail("grok_imagine not configured on prod");
  } else {
    pass("grok_imagine configured on prod");
  }
  for (const mode of ["animated", "long_remix"]) {
    if (!(grok.output_modes || []).includes(mode)) {
      fail(`grok output_modes missing ${mode}`);
    }
  }
  if ((grok.output_modes || []).includes("animated") && (grok.output_modes || []).includes("long_remix")) {
    pass("grok capabilities include animated + long_remix");
  }
  return grok;
}

async function submitWorkflow(wf) {
  const res = await fetch(`${API}/fan/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(wf.payload),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    fail(`#${wf.id} ${wf.name}: POST ${res.status} — ${body.detail || JSON.stringify(body)}`);
    return null;
  }
  const status = body.status;
  if (!wf.expectStatus.includes(status)) {
    fail(`#${wf.id} ${wf.name}: unexpected status ${status}`);
    return null;
  }
  pass(`#${wf.id} ${wf.name}: enqueued (${status}) job=${body.fan_job_id}`);
  return body;
}

async function pollJob(jobId, { timeoutMs = 120000, expectComplete = false } = {}) {
  const start = Date.now();
  let last = null;
  while (Date.now() - start < timeoutMs) {
    const res = await fetch(`${API}/fan/jobs/${encodeURIComponent(jobId)}`);
    if (!res.ok) return { error: `GET ${res.status}` };
    last = await res.json();
    if (expectComplete && last.status === "complete") return last;
    if (!expectComplete && ["queued_external", "running", "complete", "failed"].includes(last.status)) {
      return last;
    }
    await new Promise((r) => setTimeout(r, 3000));
  }
  return { ...last, timedOut: true };
}

async function checkWorkflows() {
  if (!SUBMIT) {
    pass("job submit skipped (GROK_LIVE_SUBMIT=0)");
    return;
  }
  for (const wf of WORKFLOWS) {
    const created = await submitWorkflow(wf);
    if (!created?.fan_job_id) continue;

    if (wf.pollComplete) {
      const final = await pollJob(created.fan_job_id, { timeoutMs: 180000, expectComplete: true });
      if (final.status === "complete" && final.preview_url) {
        pass(`#${wf.id} ${wf.name}: completed with preview`);
      } else if (final.timedOut) {
        fail(`#${wf.id} ${wf.name}: poll timed out (last=${final.status})`);
      } else {
        fail(`#${wf.id} ${wf.name}: ended ${final.status} — ${final.message || ""}`);
      }
      continue;
    }

    if (wf.grok) {
      const polled = await pollJob(created.fan_job_id, { timeoutMs: 45000, expectComplete: false });
      if (polled.status === "queued_external") {
        pass(`#${wf.id} ${wf.name}: live dispatch (queued_external)`);
      } else if (polled.status === "complete") {
        pass(`#${wf.id} ${wf.name}: completed (fast path)`);
      } else if (polled.status === "running") {
        pass(`#${wf.id} ${wf.name}: processing (running)`);
      } else if (polled.timedOut && polled.status === "queued") {
        fail(`#${wf.id} ${wf.name}: stuck queued — lambda may not have picked up job`);
      } else if (polled.status === "failed") {
        fail(`#${wf.id} ${wf.name}: failed — ${polled.message || "unknown"}`);
      } else {
        fail(`#${wf.id} ${wf.name}: unexpected poll state ${polled.status}`);
      }
    }
  }
}

async function checkStudioUi() {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(String(err)));

  try {
    await page.goto(STUDIO_URL, { waitUntil: "networkidle", timeout: 60000 });
    await page.click("#mode-custom");
    await page.waitForTimeout(500);

    async function visibleOutputLabels(sourceType) {
      await page.click(`.source-tab[data-type="${sourceType}"]`);
      await page.waitForTimeout(sourceType === "scene" ? 12000 : 800);
      return page.evaluate(() => {
        const sel = document.getElementById("custom-output-mode");
        const model = document.getElementById("studio-gen-model");
        return {
          model: model?.value,
          options: Array.from(sel?.options || [])
            .filter((o) => !o.hidden && !o.disabled)
            .map((o) => ({ value: o.value, label: o.textContent?.trim() })),
        };
      });
    }

    const still = await visibleOutputLabels("still");
    if (still.options.some((o) => o.value === "static")) pass("UI still: static mode visible");
    else fail("UI still: static mode missing");
    if (still.options.some((o) => o.value === "animated")) pass("UI still: animated mode visible");
    else fail("UI still: animated mode missing");

    const onesheet = await visibleOutputLabels("onesheet");
    if (onesheet.options.some((o) => o.value === "static")) pass("UI onesheet: static mode visible");
    else fail("UI onesheet: static mode missing");
    if (onesheet.options.some((o) => o.value === "animated")) pass("UI onesheet: animated mode visible");
    else fail("UI onesheet: animated mode missing");

    const scene = await visibleOutputLabels("scene");
    const sceneValues = scene.options.map((o) => o.value);
    for (const mode of ["short_video", "animated", "long_remix"]) {
      if (sceneValues.includes(mode)) pass(`UI scene: ${mode} visible`);
      else fail(`UI scene: ${mode} missing`);
    }
    const remixLabel = scene.options.find((o) => o.value === "long_remix")?.label || "";
    if (/grok/i.test(remixLabel)) pass("UI scene: long_remix Grok label");
    else fail(`UI scene: long_remix label missing Grok (${remixLabel})`);

    if (pageErrors.length) fail(`Studio page errors: ${pageErrors.join("; ")}`);
    else pass("Studio UI loaded without page errors");
  } finally {
    await browser.close();
  }
}

function runPytest() {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const result = spawnSync(
    "python",
    ["-m", "pytest", "tests/test_grok_imagine_duration.py", "tests/test_gen_live.py", "-q", "--tb=no"],
    { cwd: path.join(root, "services", "api"), encoding: "utf8" }
  );
  if (result.status === 0) pass("pytest grok dispatch matrix passed");
  else fail(`pytest failed (exit ${result.status})`);
}

console.log(`Grok live checklist — API ${API} · Studio ${STUDIO_URL} · submit=${SUBMIT}`);
await checkCapabilities();
await checkStudioUi();
runPytest();
await checkWorkflows();

console.log("\n--- PASS ---");
passes.forEach((p) => console.log(`  ✓ ${p}`));
if (failures.length) {
  console.log("\n--- FAIL ---");
  failures.forEach((f) => console.log(`  ✗ ${f}`));
  process.exitCode = 1;
} else {
  console.log(`\n${passes.length}/${passes.length} checks passed`);
}