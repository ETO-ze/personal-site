import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import {
  RAIN_GAP,
  RAIN_RHYTHM_GROUP_COUNT,
  RAIN_VECTOR_COUNT,
  RAIN_VECTORS_PER_GROUP,
  renderRainVectorSvg
} from "../src/geometry/rain-vector.js";

const first = renderRainVectorSvg();
const second = renderRainVectorSvg();
const hash = (value: string) => createHash("sha256").update(value).digest("hex");

assert.equal(hash(first), hash(second), "Rain vectors must be deterministic.");
assert.equal(RAIN_VECTOR_COUNT, 96);
assert.equal(RAIN_RHYTHM_GROUP_COUNT, 6);
assert.equal(RAIN_VECTORS_PER_GROUP, 16);
assert.equal(RAIN_GAP.afterVector, 7, "R/07 gap must remain configurable.");
assert.match(first, /viewBox="0 0 1000 1000"/);
assert.doesNotMatch(first, /<(?:image|foreignObject)\b|data:/i);

const ids = Array.from(first.matchAll(/\sid="([^"]+)"/g), ([, id]) => id);
assert.equal(ids.length, new Set(ids).size, "SVG IDs must be unique.");
assert.equal(ids.filter((id) => /^rain-vector-\d{3}$/.test(id)).length, RAIN_VECTOR_COUNT);
assert.equal(ids.filter((id) => /^rain-rhythm-\d{2}$/.test(id)).length, RAIN_RHYTHM_GROUP_COUNT);

for (const id of ["rain-vector-layer", "rain-rhythm-01", "rain-rhythm-06", "rain-vector-001", "rain-vector-096", "rain-gap-label"]) {
  assert.ok(ids.includes(id), `Missing required semantic ID: ${id}`);
}

console.log(`Rain Vector deterministic hash: ${hash(first)}`);
