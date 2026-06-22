#!/usr/bin/env node
/**
 * Shared helpers for character-ref offline scripts (PR-CR-2).
 */
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "../..");
const apiDir = join(root, "services/api");

export function repoRoot() {
  return root;
}

export function parseArgs(argv) {
  const args = { dryRun: true, execute: false };
  for (let i = 2; i < argv.length; i += 1) {
    const token = argv[i];
    if (token === "--execute") args.execute = true;
    else if (token === "--dry-run") args.dryRun = true;
    else if (token.startsWith("--")) {
      const key = token.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      const next = argv[i + 1];
      if (next && !next.startsWith("--")) {
        args[key] = next;
        i += 1;
      } else {
        args[key] = true;
      }
    }
  }
  if (args.execute) args.dryRun = false;
  return args;
}

export function runPythonModule(moduleName, pyArgs) {
  const cmd = ["-m", moduleName, ...pyArgs];
  const result = spawnSync("python", cmd, { cwd: apiDir, encoding: "utf8" });
  if (result.status !== 0) {
    const detail = (result.stderr || result.stdout || "").trim();
    throw new Error(detail || `python -m ${moduleName} failed`);
  }
  return (result.stdout || "").trim();
}