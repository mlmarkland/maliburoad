#!/usr/bin/env node
/**
 * Unified character-ref CLI — link scenes, mine anchors, generate synthetics.
 * Usage:
 *   node scripts/character-ref.mjs link --character alex-mercer --auto-discover --dry-run
 *   node scripts/character-ref.mjs mine --character alex-mercer --dry-run
 *   node scripts/character-ref.mjs synth --character alex-mercer --tier B --dry-run
 *   node scripts/character-ref.mjs bootstrap --dry-run
 */
import { parseArgs, runPythonModule } from "./lib/character-ref-common.mjs";

const SUBCOMMANDS = {
  link: {
    module: "app.ops.character_ref_link",
    requireCharacter: true,
    buildArgs(args) {
      const pyArgs = ["--character", args.character];
      if (args.scenes) pyArgs.push("--scenes", args.scenes);
      if (args.autoDiscover) pyArgs.push("--auto-discover");
      if (args.execute) pyArgs.push("--execute");
      else pyArgs.push("--dry-run");
      return pyArgs;
    },
  },
  mine: {
    module: "app.ops.character_ref_mining",
    requireCharacter: true,
    buildArgs(args) {
      const pyArgs = ["--character", args.character];
      if (args.samples) pyArgs.push("--samples", String(args.samples));
      if (args.tier) pyArgs.push("--tier", String(args.tier));
      if (args.execute) pyArgs.push("--execute");
      else pyArgs.push("--dry-run");
      return pyArgs;
    },
  },
  synth: {
    module: "app.ops.character_ref_synth",
    requireCharacter: true,
    buildArgs(args) {
      const pyArgs = ["--character", args.character, "--tier", args.tier || "B"];
      if (args.execute) pyArgs.push("--execute");
      else pyArgs.push("--dry-run");
      return pyArgs;
    },
  },
  bootstrap: {
    module: "app.ops.character_ref_bootstrap",
    requireCharacter: false,
    buildArgs(args) {
      if (args.execute) return ["--execute"];
      return ["--dry-run"];
    },
  },
};

const subcommand = process.argv[2];
if (!subcommand || subcommand.startsWith("-") || !SUBCOMMANDS[subcommand]) {
  console.error("Usage: node scripts/character-ref.mjs <link|mine|synth|bootstrap> [options]");
  process.exit(1);
}

const handler = SUBCOMMANDS[subcommand];
const args = parseArgs(["node", "character-ref.mjs", ...process.argv.slice(3)]);

if (handler.requireCharacter && !args.character) {
  console.error("Missing --character <id>");
  process.exit(1);
}

try {
  const out = runPythonModule(handler.module, handler.buildArgs(args));
  console.log(out);
} catch (err) {
  console.error(err.message || err);
  process.exit(1);
}