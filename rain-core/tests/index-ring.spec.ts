import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { INDEX_OMITTED_POSITIONS, INDEX_TOTAL_POSITIONS, renderIndexRingSvg } from "../src/geometry/index-ring.js";

const first = renderIndexRingSvg();
const second = renderIndexRingSvg();
const hash = (value: string) => createHash("sha256").update(value).digest("hex");

assert.equal(hash(first), hash(second), "Index Ring geometry must be deterministic.");
assert.equal(INDEX_OMITTED_POSITIONS.size, 28, "The omission map must remain within the 17–22% design range.");
assert.match(first, /viewBox="0 0 1000 1000"/);
assert.doesNotMatch(first, /<(?:image|foreignObject)\b|data:/i);

const ids = Array.from(first.matchAll(/\sid="([^"]+)"/g), ([, id]) => id);
assert.equal(ids.length, new Set(ids).size, "SVG IDs must be unique.");
assert.equal(ids.filter((id) => /^index-(?:tick|major)-\d{3}$/.test(id)).length, INDEX_TOTAL_POSITIONS - INDEX_OMITTED_POSITIONS.size);
assert.equal(ids.filter((id) => /^index-major-\d{3}$/.test(id)).length, 12);

for (const id of ["index-major-021", "index-major-044", "index-major-072", "index-label-a021", "index-label-a172"]) {
  assert.ok(ids.includes(id), `Missing required semantic ID: ${id}`);
}

console.log(`Index Ring deterministic hash: ${hash(first)}`);
