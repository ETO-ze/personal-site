import { mkdir, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname } from "node:path";
import { renderBoundarySvg } from "./geometry/boundary.js";

const outputs = [
  fileURLToPath(new URL("../dist/svg/01-boundary.svg", import.meta.url)),
  fileURLToPath(new URL("../public/assets/svg/01-boundary.svg", import.meta.url))
];

const markup = `${renderBoundarySvg()}\n`;

await Promise.all(
  outputs.map(async (output) => {
    await mkdir(dirname(output), { recursive: true });
    await writeFile(output, markup, "utf8");
  })
);

console.log(`Generated ${outputs.length} deterministic Boundary SVG outputs.`);
