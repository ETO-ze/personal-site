import { mkdir, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { renderGlassSvg } from "./geometry/glass.js";
import { renderKernelSvg } from "./geometry/kernel.js";
import { renderPortsSvg } from "./geometry/ports.js";
import { renderRouterSvg } from "./geometry/router.js";
import { renderStructuralFrameSvg } from "./geometry/structural-frame.js";
import { renderRainCoreAssemblySvg } from "./assemble.js";

type Layer = Readonly<{ file: string; markup: string }>;

const layers: readonly Layer[] = [
  { file: "04-router.svg", markup: renderRouterSvg() },
  { file: "05-structural-frame.svg", markup: renderStructuralFrameSvg() },
  { file: "06-glass-chamber.svg", markup: renderGlassSvg() },
  { file: "07-kernel.svg", markup: renderKernelSvg() },
  { file: "08-ports.svg", markup: renderPortsSvg() }
];

const masterMarkup = `${renderRainCoreAssemblySvg()}\n`;

const outputRoot = fileURLToPath(new URL("../dist/svg/", import.meta.url));
const publicRoot = fileURLToPath(new URL("../public/assets/svg/", import.meta.url));

await Promise.all(
  [...layers, { file: "rain-core-full.svg", markup: masterMarkup }].flatMap((layer) => [
    [outputRoot, layer],
    [publicRoot, layer]
  ] as const).map(async ([root, layer]) => {
    const output = `${root}${layer.file}`;
    await mkdir(dirname(output), { recursive: true });
    await writeFile(output, `${layer.markup}\n`, "utf8");
  })
);

console.log(`Generated ${layers.length} independent SVG layers and the static master assembly.`);
