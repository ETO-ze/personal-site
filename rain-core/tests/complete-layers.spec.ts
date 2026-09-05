import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { renderGlassSvg } from "../src/geometry/glass.js";
import { renderKernelSvg } from "../src/geometry/kernel.js";
import { renderPortsSvg } from "../src/geometry/ports.js";
import { renderRouterSvg } from "../src/geometry/router.js";
import { renderStructuralFrameSvg } from "../src/geometry/structural-frame.js";
import { renderRainCoreAssemblySvg } from "../src/assemble.js";

const hash = (value: string) => createHash("sha256").update(value).digest("hex");
const layers = [
  { name: "Router", render: renderRouterSvg, ids: ["router-layer", "route-a", "route-d", "router-node-07", "router-micro-node-11"] },
  { name: "Structural Frame", render: renderStructuralFrameSvg, ids: ["structural-frame-layer", "frame-a", "frame-b", "frame-c", "bridge-elements"] },
  { name: "Glass Chamber", render: renderGlassSvg, ids: ["glass-chamber", "glass-depth-gradient", "glass-outer-ring", "glass-inner-ring"] },
  { name: "Kernel", render: renderKernelSvg, ids: ["kernel-layer", "kernel-ring", "kernel-logo", "kernel-state", "kernel-label"] },
  { name: "Ports", render: renderPortsSvg, ids: ["ports-layer", "port-identity", "port-profile", "port-output", "port-signal"] }
] as const;

for (const layer of layers) {
  const first = layer.render();
  assert.equal(hash(first), hash(layer.render()), `${layer.name} must be deterministic.`);
  assert.match(first, /viewBox="0 0 1000 1000"/);
  assert.doesNotMatch(first, /<(?:image|foreignObject)\b|data:/i);
  const ids = Array.from(first.matchAll(/\sid="([^"]+)"/g), ([, id]) => id);
  assert.equal(ids.length, new Set(ids).size, `${layer.name} IDs must be unique.`);
  layer.ids.forEach((id) => assert.ok(ids.includes(id), `${layer.name} is missing ${id}.`));
  console.log(`${layer.name} deterministic hash: ${hash(first)}`);
}

const master = renderRainCoreAssemblySvg();
assert.equal(hash(master), hash(renderRainCoreAssemblySvg()), "The full assembly must be deterministic.");
assert.match(master, /viewBox="0 0 1000 1000"/);
const masterIds = Array.from(master.matchAll(/\sid="([^"]+)"/g), ([, id]) => id);
assert.equal(masterIds.length, new Set(masterIds).size, "Master assembly IDs must be globally unique.");
console.log(`Rain Core assembly deterministic hash: ${hash(master)}`);
