import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

export function renderGlassSvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({ role: "img", "aria-labelledby": "glass-title glass-description", fill: "none" });
  drawing.element("title").id("glass-title").words("DuskRain Rain Core Glass Chamber Layer");
  drawing.element("desc").id("glass-description").words("A restrained translucent central chamber with two precision rings and a subtle radial depth field.");

  const gradient = drawing.gradient("radial", (add) => {
    add.stop(0, COLORS.text, 0.11);
    add.stop(0.55, COLORS.graphite, 0.06);
    add.stop(1, COLORS.background, 0);
  }).id("glass-depth-gradient");

  const layer = drawing.group().id("glass-chamber");
  layer.circle(328).id("glass-field").center(500, 500).fill(gradient).stroke({ color: "none" });
  layer.circle(308).id("glass-outer-ring").center(500, 500).fill("none").stroke({ color: COLORS.line, width: STROKES.normal }).attr({ opacity: 0.72, "vector-effect": "non-scaling-stroke" });
  layer.circle(252).id("glass-inner-ring").center(500, 500).fill("none").stroke({ color: COLORS.steel, width: STROKES.micro }).attr({ opacity: 0.82, "vector-effect": "non-scaling-stroke" });
  layer.path("M 401 406 A 137 137 0 0 1 530 365").id("glass-highlight-a").fill("none").stroke({ color: COLORS.text, width: STROKES.micro }).attr({ opacity: 0.38, "stroke-linecap": "round", "vector-effect": "non-scaling-stroke" });
  layer.path("M 625 562 A 137 137 0 0 1 568 629").id("glass-highlight-b").fill("none").stroke({ color: COLORS.muted, width: STROKES.micro }).attr({ opacity: 0.35, "stroke-linecap": "round", "vector-effect": "non-scaling-stroke" });

  return drawing.svg();
}
