import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

const ports = [
  { id: "port-identity", label: "IDENTITY", x: 276, y: 332, d: "M 242 332 L 265 332 L 276 321 L 293 321", labelX: 213, labelY: 304 },
  { id: "port-profile", label: "PROFILE", x: 724, y: 346, d: "M 758 346 L 735 346 L 724 357 L 707 357", labelX: 735, labelY: 318 },
  { id: "port-output", label: "OUTPUT", x: 710, y: 668, d: "M 744 668 L 721 668 L 710 657 L 693 657", labelX: 720, labelY: 693 },
  { id: "port-signal", label: "SIGNAL", x: 290, y: 655, d: "M 256 655 L 279 655 L 290 666 L 307 666", labelX: 230, labelY: 681 }
] as const;

function setStroke(element: ReturnType<ReturnType<typeof createSvgDocument>["path"]>, color: string, width: number): void {
  element.fill("none").stroke({ color, width }).attr({ "stroke-linecap": "round", "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke" });
}

export function renderPortsSvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({ role: "img", "aria-labelledby": "ports-title ports-description", fill: "none" });
  drawing.element("title").id("ports-title").words("DuskRain Rain Core Ports Layer");
  drawing.element("desc").id("ports-description").words("Four independent local interface ports for identity, profile, output, and signal.");
  const layer = drawing.group().id("ports-layer");

  ports.forEach((port, index) => {
    const group = layer.group().id(port.id);
    const bracket = group.path(port.d).id(`${port.id}-bracket`);
    setStroke(bracket, index === 2 ? COLORS.line : COLORS.steel, STROKES.normal);
    group.circle(index === 2 ? 8 : 6).id(`${port.id}-point`).center(port.x, port.y).fill(index === 2 ? COLORS.accent : COLORS.backgroundRaised).stroke({ color: index === 2 ? COLORS.accent : COLORS.text, width: STROKES.micro });
    group.text(port.label).id(`${port.id}-label`).font({ family: "ui-monospace, SFMono-Regular, Consolas, monospace", size: 10, weight: 500 }).fill(COLORS.muted).move(port.labelX, port.labelY).attr({ "letter-spacing": "0.9px" });
  });

  return drawing.svg();
}
