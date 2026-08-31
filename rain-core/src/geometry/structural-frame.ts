import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

function setStroke(element: ReturnType<ReturnType<typeof createSvgDocument>["path"]>, color: string, width: number): void {
  element.fill("none").stroke({ color, width }).attr({ "stroke-linecap": "round", "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke" });
}

type SvgGroup = ReturnType<ReturnType<typeof createSvgDocument>["group"]>;

function arm(drawing: SvgGroup, id: string, primary: string, brace: string): void {
  const group = drawing.group().id(id);
  const main = group.path(primary).id(`${id}-main`);
  const support = group.path(brace).id(`${id}-brace`);
  setStroke(main, COLORS.line, 2.4);
  setStroke(support, COLORS.steel, STROKES.important);
}

export function renderStructuralFrameSvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({ role: "img", "aria-labelledby": "frame-title frame-description", fill: "none" });
  drawing.element("title").id("frame-title").words("DuskRain Rain Core Structural Frame Layer");
  drawing.element("desc").id("frame-description").words("Three asymmetric load-bearing arms and angular bridge elements around the core chamber.");

  const layer = drawing.group().id("structural-frame-layer");
  arm(layer, "frame-a", "M 457 390 L 406 275 L 444 238 L 503 374", "M 421 282 L 463 309 L 482 369");
  arm(layer, "frame-b", "M 616 472 L 750 433 L 773 480 L 635 513", "M 719 448 L 676 490 L 635 499");
  arm(layer, "frame-c", "M 437 602 L 347 716 L 387 755 L 478 629", "M 369 721 L 419 703 L 461 639");

  const bridges = layer.group().id("bridge-elements");
  [
    "M 430 421 L 461 451 L 448 478",
    "M 552 420 L 583 449 L 570 476",
    "M 540 566 L 564 594 L 535 617",
    "M 456 559 L 430 585 L 456 614"
  ].forEach((value, index) => {
    const bridge = bridges.path(value).id(`bridge-${String(index + 1).padStart(2, "0")}`);
    setStroke(bridge, COLORS.steel, STROKES.normal);
  });

  return drawing.svg();
}
