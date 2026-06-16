/**
 * PR-10d live smoke: POST short_video job and verify MP4 output (not PNG stub).
 */
const API = process.env.MALIBUROAD_API_URL || "https://api.montgomerymarkland.com";

const payload = {
  workflow: "quick",
  source_type: "scene",
  asset_id: "scene-002",
  template_id: "scene_clip",
  style_id: "raw",
  aspect: "9:16",
  output_mode: "short_video",
  audio_mode: "retain_if_supported",
};

const createRes = await fetch(`${API}/fan/jobs`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});
const created = await createRes.json();
if (!createRes.ok) {
  console.error("Create failed", createRes.status, created);
  process.exit(1);
}

let job = created;
const deadline = Date.now() + 180_000;
while (
  job.status !== "complete" &&
  job.status !== "failed" &&
  Date.now() < deadline
) {
  await new Promise((r) => setTimeout(r, 3000));
  const pollRes = await fetch(`${API}/fan/jobs/${job.fan_job_id}`);
  job = await pollRes.json();
}

const result = {
  fan_job_id: job.fan_job_id,
  status: job.status,
  output_type: job.output_type,
  message: job.message,
  outputs: job.outputs,
  preview_is_video: /\.mp4/i.test(job.preview_url || "") || job.output_type === "video",
};

console.log(JSON.stringify(result, null, 2));

const ok =
  job.status === "complete" &&
  job.output_type === "video" &&
  (job.outputs?.[0] || "").endsWith(".mp4") &&
  !/preview unavailable|FFmpeg mezzanine extract unavailable/i.test(job.message || "");

process.exit(ok ? 0 : 1);