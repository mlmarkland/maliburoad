import { readFileSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const catalogPath = join(root, "services/api/data/fan-catalog.json");
const outPath = join(root, "services/api/data/fan-catalog.enriched.json");

const py = spawnSync(
  "python",
  [
    "-c",
    `import json, sys
from pathlib import Path
from app.fan.browse import enrich_catalog_browse
inp = Path(sys.argv[1])
out = Path(sys.argv[2])
catalog = json.loads(inp.read_text(encoding="utf-8"))
out.write_text(json.dumps(enrich_catalog_browse(catalog), indent=2) + "\\n", encoding="utf-8")
print("ok")`,
    catalogPath,
    outPath,
  ],
  { cwd: join(root, "services/api"), encoding: "utf8" }
);
if (py.status !== 0 || !py.stdout?.includes("ok")) {
  throw new Error(py.stderr || py.stdout || "enrich failed");
}
const enriched = readFileSync(outPath, "utf8");
writeFileSync(catalogPath, enriched);
writeFileSync(join(root, "hub/data/fan-catalog.json"), enriched);
console.log("Enriched fan-catalog.json with acts + browse fields");