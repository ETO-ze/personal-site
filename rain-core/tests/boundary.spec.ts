import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { renderBoundarySvg } from "../src/geometry/boundary.js";

const first = renderBoundarySvg();
const second = renderBoundarySvg();
const hash = (value: string) => createHash("sha256").update(value).digest("hex");

assert.equal(hash(first), hash(second), "Boundary geometry must be deterministic.");
assert.match(first, /viewBox="0 0 1000 1000"/);
assert.doesNotMatch(first, /<(?:image|foreignObject)\b|data:/i);

const ids = Array.from(first.matchAll(/\sid="([^"]+)"/g), ([, id]) => id);
assert.equal(ids.length, new Set(ids).size, "SVG IDs must be unique.");

for (const id of [
  "boundary-layer",
  "boundary-a",
  "boundary-b",
  "boundary-c",
  "boundary-d",
  "boundary-e",
  "boundary-gate",
  "boundary-gate-outline",
  "boundary-gate-lock",
  "boundary-label"
]) {
  assert.ok(ids.includes(id), `Missing required semantic ID: ${id}`);
}

console.log(`Boundary deterministic hash: ${hash(first)}`);
