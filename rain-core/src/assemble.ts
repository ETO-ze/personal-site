import { renderBoundarySvg } from "./geometry/boundary.js";
import { renderGlassSvg } from "./geometry/glass.js";
import { renderIndexRingSvg } from "./geometry/index-ring.js";
import { renderKernelSvg } from "./geometry/kernel.js";
import { renderPortsSvg } from "./geometry/ports.js";
import { renderRainVectorSvg } from "./geometry/rain-vector.js";
import { renderRouterSvg } from "./geometry/router.js";
import { renderStructuralFrameSvg } from "./geometry/structural-frame.js";

function svgInner(markup: string): string {
  return markup.replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "");
}

export function renderRainCoreAssemblySvg(): string {
  const layers = [
    renderBoundarySvg(),
    renderIndexRingSvg(),
    renderRainVectorSvg(),
    renderRouterSvg(),
    renderStructuralFrameSvg(),
    renderGlassSvg(),
    renderKernelSvg(),
    renderPortsSvg()
  ];

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" role="img" aria-labelledby="rain-core-full-title rain-core-full-description" fill="none"><title id="rain-core-full-title">DuskRain Rain Core Full Static Assembly</title><desc id="rain-core-full-description">The complete static assembly of the DuskRain Rain Core, layered from boundary to ports.</desc>${layers.map(svgInner).join("")}</svg>`;
}
