import { arcPath, pointText, polarPoint, radialLinePath } from "../geometry-utils.js";
import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

const mainArcs = [
  { id: "boundary-a", start: 141, end: 202, width: STROKES.important },
  { id: "boundary-b", start: 216, end: 266, width: STROKES.normal },
  { id: "boundary-c", start: 281, end: 304, width: STROKES.important },
  { id: "boundary-d", start: 339, end: 382, width: STROKES.important },
  { id: "boundary-e", start: 47, end: 119, width: STROKES.normal }
] as const;

const contourArcs = [
  { id: "boundary-contour-01", radius: 389, start: 148, end: 192 },
  { id: "boundary-contour-02", radius: 377, start: 221, end: 253 },
  { id: "boundary-contour-03", radius: 391, start: 56, end: 103 }
] as const;

const markers = [
  { id: "boundary-marker-01", angle: 175, inner: 384, outer: 402 },
  { id: "boundary-marker-02", angle: 241, inner: 389, outer: 405 },
  { id: "boundary-marker-03", angle: 72, inner: 386, outer: 402 },
  { id: "boundary-marker-04", angle: 110, inner: 391, outer: 405 }
] as const;

function setStroke(element: ReturnType<ReturnType<typeof createSvgDocument>["path"]>, color: string, width: number): void {
  element
    .fill("none")
    .stroke({ color, width })
    .attr({
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "vector-effect": "non-scaling-stroke"
    });
}

export function renderBoundarySvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({
    role: "img",
    "aria-labelledby": "boundary-title boundary-description",
    fill: "none"
  });

  drawing.element("title").id("boundary-title").words("DuskRain Rain Core Boundary Layer");
  drawing
    .element("desc")
    .id("boundary-description")
    .words("A restrained mechanical boundary with five broken arcs and an upper-right access gate.");

  const layer = drawing.group().id("boundary-layer");
  const contours = layer.group().id("boundary-contours");
  const frame = layer.group().id("boundary-frame");
  const gate = layer.group().id("boundary-gate");
  const annotations = layer.group().id("boundary-annotations");

  contourArcs.forEach((contour) => {
    const path = contours.path(arcPath(contour.radius, contour.start, contour.end)).id(contour.id);
    setStroke(path, COLORS.steel, STROKES.micro);
    path.attr({ opacity: 0.78 });
  });

  mainArcs.forEach((arc) => {
    const path = frame.path(arcPath(405, arc.start, arc.end)).id(arc.id);
    setStroke(path, COLORS.line, arc.width);
  });

  markers.forEach((marker) => {
    const path = annotations.path(radialLinePath(marker.inner, marker.outer, marker.angle)).id(marker.id);
    setStroke(path, COLORS.muted, STROKES.micro);
  });

  const gateStart = polarPoint(405, 309);
  const gateInnerStart = polarPoint(382, 309);
  const gateInnerEnd = polarPoint(367, 321);
  const gateOuterEnd = polarPoint(382, 333);
  const gateEnd = polarPoint(405, 333);
  const gatePath = `M ${pointText(gateStart)} L ${pointText(gateInnerStart)} L ${pointText(gateInnerEnd)} L ${pointText(gateOuterEnd)} L ${pointText(gateEnd)}`;
  const gateOutline = gate.path(gatePath).id("boundary-gate-outline");
  setStroke(gateOutline, COLORS.text, STROKES.important);

  const gateBraceA = gate.path(radialLinePath(377, 402, 312)).id("boundary-gate-brace-a");
  const gateBraceB = gate.path(radialLinePath(377, 402, 330)).id("boundary-gate-brace-b");
  setStroke(gateBraceA, COLORS.steel, STROKES.normal);
  setStroke(gateBraceB, COLORS.steel, STROKES.normal);

  const gateLock = gate.path(radialLinePath(356, 370, 321)).id("boundary-gate-lock");
  setStroke(gateLock, COLORS.accent, STROKES.important);

  const labelAnchor = polarPoint(355, 130);
  const labelLeaderStart = polarPoint(386, 130);
  const labelLeaderEnd = polarPoint(365, 130);
  const labelLeader = annotations
    .path(`M ${pointText(labelLeaderStart)} L ${pointText(labelLeaderEnd)}`)
    .id("boundary-label-leader");
  setStroke(labelLeader, COLORS.muted, STROKES.micro);

  annotations
    .text("BND/01")
    .id("boundary-label")
    .font({ family: "ui-monospace, SFMono-Regular, Consolas, monospace", size: 13, weight: 500 })
    .fill(COLORS.text)
    .move(labelAnchor.x - 8, labelAnchor.y - 8)
    .attr({ "letter-spacing": "1.2px" });

  return drawing.svg();
}
