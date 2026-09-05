import { formatNumber, pointText } from "../geometry-utils.js";
import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

export const RAIN_VECTOR_COUNT = 96;
export const RAIN_RHYTHM_GROUP_COUNT = 6;
export const RAIN_VECTORS_PER_GROUP = RAIN_VECTOR_COUNT / RAIN_RHYTHM_GROUP_COUNT;
export const RAIN_GAP = {
  group: 3,
  afterVector: 7,
  offset: 17
} as const;

type RhythmGroup = Readonly<{
  x: number;
  y: number;
  phase: number;
  laneAngle: number;
  vectorAngle: number;
}>;

const rhythmGroups: readonly RhythmGroup[] = [
  { x: 242, y: 283, phase: 0.3, laneAngle: 19, vectorAngle: 109 },
  { x: 423, y: 241, phase: 1.1, laneAngle: 17, vectorAngle: 107 },
  { x: 608, y: 289, phase: 2.2, laneAngle: 23, vectorAngle: 113 },
  { x: 687, y: 466, phase: 3.4, laneAngle: 20, vectorAngle: 110 },
  { x: 463, y: 673, phase: 4.1, laneAngle: 16, vectorAngle: 106 },
  { x: 273, y: 612, phase: 5.3, laneAngle: 22, vectorAngle: 112 }
];

function unitVector(angleDegrees: number): Readonly<{ x: number; y: number }> {
  const radians = (angleDegrees * Math.PI) / 180;
  return { x: Math.cos(radians), y: Math.sin(radians) };
}

function vectorPath(group: RhythmGroup, groupIndex: number, localIndex: number): string {
  const lane = localIndex - (RAIN_VECTORS_PER_GROUP - 1) / 2;
  const laneUnit = unitVector(group.laneAngle);
  const direction = unitVector(group.vectorAngle);
  const gapOffset = groupIndex + 1 === RAIN_GAP.group && localIndex >= RAIN_GAP.afterVector ? RAIN_GAP.offset : 0;
  const localWave = Math.sin((localIndex + 1) * 0.86 + group.phase) * 4.5;
  const drift = Math.cos((localIndex + 1) * 0.43 + group.phase) * 5;
  const length = 15 + ((localIndex * 7 + groupIndex * 3) % 13) + Math.sin((localIndex + 1) * 0.67 + group.phase) * 3;
  const x = group.x + lane * 10.5 * laneUnit.x + (drift + gapOffset) * direction.x;
  const y = group.y + lane * 10.5 * laneUnit.y + (drift + gapOffset) * direction.y;
  const endX = x + (length + localWave) * direction.x;
  const endY = y + (length + localWave) * direction.y;

  return `M ${formatNumber(x)} ${formatNumber(y)} L ${formatNumber(endX)} ${formatNumber(endY)}`;
}

function setStroke(element: ReturnType<ReturnType<typeof createSvgDocument>["path"]>, color: string, width: number): void {
  element
    .fill("none")
    .stroke({ color, width })
    .attr({
      "stroke-linecap": "round",
      "vector-effect": "non-scaling-stroke"
    });
}

export function renderRainVectorSvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({
    role: "img",
    "aria-labelledby": "rain-title rain-description",
    fill: "none"
  });

  drawing.element("title").id("rain-title").words("DuskRain Rain Core Rain Vector Layer");
  drawing
    .element("desc")
    .id("rain-description")
    .words("Ninety-six deterministic oblique rain vectors in six broken rhythm groups, with a configurable R slash 07 gap.");

  const layer = drawing.group().id("rain-vector-layer");
  const annotation = layer.group().id("rain-vector-annotation");

  rhythmGroups.forEach((group, groupIndex) => {
    const rhythm = layer.group().id(`rain-rhythm-${String(groupIndex + 1).padStart(2, "0")}`);

    for (let localIndex = 0; localIndex < RAIN_VECTORS_PER_GROUP; localIndex += 1) {
      const vectorIndex = groupIndex * RAIN_VECTORS_PER_GROUP + localIndex + 1;
      const path = rhythm.path(vectorPath(group, groupIndex, localIndex)).id(`rain-vector-${String(vectorIndex).padStart(3, "0")}`);
      const emphasized = (localIndex + groupIndex * 2) % 5 === 0;
      const accent = vectorIndex === 53;
      setStroke(path, accent ? COLORS.accent : emphasized ? COLORS.muted : COLORS.steel, emphasized || accent ? STROKES.normal : STROKES.micro);
      path.attr({ opacity: accent ? 1 : emphasized ? 0.94 : 0.72 });
    }
  });

  const gapLabelPoint = { x: 579, y: 253 };
  annotation
    .text("R/07")
    .id("rain-gap-label")
    .font({ family: "ui-monospace, SFMono-Regular, Consolas, monospace", size: 11, weight: 500 })
    .fill(COLORS.text)
    .move(gapLabelPoint.x, gapLabelPoint.y)
    .attr({ "letter-spacing": "1px" });

  const gapLeader = annotation.path(`M ${pointText({ x: 572, y: 268 })} L ${pointText({ x: 594, y: 276 })}`).id("rain-gap-leader");
  setStroke(gapLeader, COLORS.line, STROKES.micro);

  return drawing.svg();
}
