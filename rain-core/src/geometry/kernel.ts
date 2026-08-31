import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

function setStroke(element: ReturnType<ReturnType<typeof createSvgDocument>["path"]>, color: string, width: number): void {
  element.fill("none").stroke({ color, width }).attr({ "stroke-linecap": "round", "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke" });
}

export function renderKernelSvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({ role: "img", "aria-labelledby": "kernel-title kernel-description", fill: "none" });
  drawing.element("title").id("kernel-title").words("DuskRain Rain Core Kernel Layer");
  drawing.element("desc").id("kernel-description").words("A calm, compact kernel with state mark, four precision ticks, and K slash 01 annotation.");

  const layer = drawing.group().id("kernel-layer");
  layer.circle(116).id("kernel-ring").center(500, 500).fill(COLORS.backgroundRaised).stroke({ color: COLORS.text, width: STROKES.important }).attr({ "vector-effect": "non-scaling-stroke" });
  layer.circle(90).id("kernel-inner-ring").center(500, 500).fill("none").stroke({ color: COLORS.steel, width: STROKES.micro }).attr({ "vector-effect": "non-scaling-stroke" });

  const logo = layer.group().id("kernel-logo");
  const mark = logo.path("M 478 478 L 500 456 L 522 478 M 478 522 L 500 544 L 522 522 M 466 500 L 486 480 M 534 500 L 514 520").id("kernel-mark");
  setStroke(mark, COLORS.text, 1.8);
  logo.circle(8).id("kernel-state").center(500, 500).fill(COLORS.accent);

  const ticks = layer.group().id("kernel-ticks");
  ["M 500 434 L 500 447", "M 566 500 L 553 500", "M 500 566 L 500 553", "M 434 500 L 447 500"].forEach((value, index) => {
    const tick = ticks.path(value).id(`kernel-tick-${String(index + 1).padStart(2, "0")}`);
    setStroke(tick, COLORS.muted, STROKES.normal);
  });

  layer.text("K/01").id("kernel-label").font({ family: "ui-monospace, SFMono-Regular, Consolas, monospace", size: 10, weight: 500 }).fill(COLORS.muted).move(523, 534).attr({ "letter-spacing": "0.8px" });
  return drawing.svg();
}
