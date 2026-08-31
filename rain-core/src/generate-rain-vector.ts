import { mkdir, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { renderRainVectorSvg } from "./geometry/rain-vector.js";

const outputs = [
  fileURLToPath(new URL("../dist/svg/03-rain-vector.svg", import.meta.url)),
  fileURLToPath(new URL("../public/assets/svg/03-rain-vector.svg", import.meta.url))
];

const markup = `${renderRainVectorSvg()}\n`;

await Promise.all(
  outputs.map(async (output) => {
    await mkdir(dirname(output), { recursive: true });
    await writeFile(output, markup, "utf8");
  })
);

console.log(`Generated ${outputs.length} deterministic Rain Vector SVG outputs.`);
