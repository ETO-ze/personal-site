import { createSvgDocument } from "./svg-document.js";

const drawing = createSvgDocument();
drawing.path("M 90 500 A 410 410 0 0 1 170 260").id("toolchain-smoke-arc").fill("none");

const markup = drawing.svg();
if (!markup.includes('viewBox="0 0 1000 1000"') || !markup.includes('id="toolchain-smoke-arc"')) {
  throw new Error("SVG toolchain did not create a valid serializable document.");
}

console.log("Rain Core SVG toolchain verified.");
