#!/usr/bin/env node
/**
 * Offline mining: linked scenes → ranked anchor candidates per taxonomy slot.
 * Usage:
 *   node scripts/character-ref-mine.mjs --character alex-mercer --dry-run
 *   node scripts/character-ref-mine.mjs --character alex-mercer --execute
 */
import { parseArgs, runPythonModule } from "./lib/character-ref-common.mjs";

const args = parseArgs(process.argv);
if (!args.character) {
  console.error("Missing --character <id>");
  process.exit(1);
}

const pyArgs = ["--character", args.character];
if (args.samples) pyArgs.push("--samples", String(args.samples));
if (args.tier) pyArgs.push("--tier", String(args.tier));
if (args.execute) pyArgs.push("--execute");
else pyArgs.push("--dry-run");

try {
  const out = runPythonModule("app.ops.character_ref_mining", pyArgs);
  console.log(out);
} catch (err) {
  console.error(err.message || err);
  process.exit(1);
}