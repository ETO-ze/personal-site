import { mkdir, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname } from "node:path";
import { renderIndexRingSvg } from "./geometry/index-ring.js";

const outputs = [
  fileURLToPath(new URL("../dist/svg/02-index-ring.svg", import.meta.url)),
  fileURLToPath(new URL("../public/assets/svg/02-index-ring.svg", import.meta.url))
];

const markup = `${renderIndexRingSvg()}\n`;

await Promise.all(
  outputs.map(async (output) => {
    await mkdir(dirname(output), { recursive: true });
    await writeFile(output, markup, "utf8");
  })
);

console.log(`Generated ${outputs.length} deterministic Index Ring SVG outputs.`);
