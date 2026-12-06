import { mkdir, readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");
const projectRoot = path.resolve(frontendRoot, "..");
const schemasDir = path.join(projectRoot, "contracts", "schemas");
const outDir = path.join(frontendRoot, "src", "types", "generated");

function toPascalCase(name) {
  return name
    .replace(/\.schema\.json$/i, "")
    .split(/[^a-zA-Z0-9]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join("");
}

function exportedName(ts, fallback) {
  const iface = ts.match(/export interface (\w+)/);
  if (iface) return iface[1];
  const typeAlias = ts.match(/export type (\w+)\s*=/);
  if (typeAlias) return typeAlias[1];
  return fallback;
}

async function main() {
  await mkdir(outDir, { recursive: true });
  const files = (await readdir(schemasDir))
    .filter((name) => name.endsWith(".schema.json"))
    .sort();

  if (files.length === 0) {
    throw new Error(
      `Nenhum schema em ${schemasDir}. Rode: python scripts/export_schemas.py`,
    );
  }

  const indexLines = [];
  for (const file of files) {
    const schemaPath = path.join(schemasDir, file);
    const schema = JSON.parse(await readFile(schemaPath, "utf8"));
    const fallbackName = toPascalCase(file);
    const ts = await compile(schema, fallbackName, {
      bannerComment:
        "/* eslint-disable */\n/** Gerado por npm run gen:types — não editar. */",
      cwd: schemasDir,
      style: { singleQuote: false },
      unreachableDefinitions: true,
    });
    const outBase = file.replace(/\.schema\.json$/i, "");
    const outFile = `${outBase}.ts`;
    await writeFile(path.join(outDir, outFile), ts, "utf8");
    const typeName = exportedName(ts, fallbackName);
    indexLines.push(`export type { ${typeName} } from "./${outBase}";`);
  }

  await writeFile(
    path.join(outDir, "index.ts"),
    `${indexLines.join("\n")}\n`,
    "utf8",
  );
  console.log(`Generated ${files.length} TypeScript types in ${outDir}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
