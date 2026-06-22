#!/usr/bin/env node
/**
 * Tier B synthetic batch from approved Tier A anchors (Grok img2img).
 * Default dry-run — pass --execute for live Grok (OPS approval required).
 * Usage:
 *   node scripts/character-ref-synth.mjs --character alex-mercer --tier B --dry-run
 */
import { parseArgs, runPythonModule } from "./lib/character-ref-common.mjs";

const args = parseArgs(process.argv);
if (!args.character) {
  console.error("Missing --character <id>");
  process.exit(1);
}

const pyArgs = ["--character", args.character, "--tier", args.tier || "B"];
if (args.execute) pyArgs.push("--execute");
else pyArgs.push("--dry-run");

try {
  const out = runPythonModule("app.ops.character_ref_synth", pyArgs);
  console.log(out);
} catch (err) {
  console.error(err.message || err);
  process.exit(1);
}