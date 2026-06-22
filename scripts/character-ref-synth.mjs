#!/usr/bin/env node
/** @deprecated Use `node scripts/character-ref.mjs synth` */
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const script = join(dirname(fileURLToPath(import.meta.url)), "character-ref.mjs");
const result = spawnSync(process.execPath, [script, "synth", ...process.argv.slice(2)], {
  stdio: "inherit",
});
process.exit(result.status ?? 1);