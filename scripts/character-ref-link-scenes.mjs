#!/usr/bin/env node
/**
 * Link source scenes to a character + write pipeline manifest stub.
 * Usage:
 *   node scripts/character-ref-link-scenes.mjs --character alex-mercer --scenes scene-042,scene-118 --dry-run
 *   node scripts/character-ref-link-scenes.mjs --character alex-mercer --auto-discover --execute
 */
import { parseArgs, runPythonModule } from "./lib/character-ref-common.mjs";

const args = parseArgs(process.argv);
if (!args.character) {
  console.error("Missing --character <id>");
  process.exit(1);
}

const pyArgs = ["--character", args.character];
if (args.scenes) pyArgs.push("--scenes", args.scenes);
if (args.autoDiscover) pyArgs.push("--auto-discover");
if (args.execute) pyArgs.push("--execute");
else pyArgs.push("--dry-run");

try {
  const out = runPythonModule("app.ops.character_ref_link", pyArgs);
  console.log(out);
} catch (err) {
  console.error(err.message || err);
  process.exit(1);
}