import { polarPoint, radialLinePath } from "../geometry-utils.js";
import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

export const INDEX_TOTAL_POSITIONS = 144;
export const INDEX_RADIUS = 354;

/** A fixed 19.4% omission map; major indexes deliberately remain intact. */
export const INDEX_OMITTED_POSITIONS = new Set([
  2, 3, 8, 17, 18, 19, 29, 30, 31, 32, 33, 34, 35, 42, 43, 53, 59, 65, 66, 67, 68, 69, 79, 80, 110, 111, 112, 113
]);

const addressLabels = new Map<number, string>([
  [0, "A021"],
  [24, "A044"],
  [48, "A072"],
  [84, "A108"],
  [108, "A144"],
  [132, "A172"]
]);

function setStroke(element: ReturnType<ReturnType<typeof createSvgDocument>["path"]>, color: string, width: number): void {
  element
    .fill("none")
    .stroke({ color, width })
    .attr({
      "stroke-linecap": "round",
      "vector-effect": "non-scaling-stroke"
    });
}

function tickId(position: number, major: boolean): string {
  const address = addressLabels.get(position);
  if (major && address) {
    return `index-major-${address.slice(1)}`;
  }

  return `${major ? "index-major" : "index-tick"}-${String(position + 1).padStart(3, "0")}`;
}

export function renderIndexRingSvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({
    role: "img",
    "aria-labelledby": "index-title index-description",
    fill: "none"
  });

  drawing.element("title").id("index-title").words("DuskRain Rain Core Index Ring");
  drawing
    .element("desc")
    .id("index-description")
    .words("A restrained system address ring with 144 implied positions and deterministic omissions.");

  const layer = drawing.group().id("index-layer");
  const ticks = layer.group().id("index-tick-field");
  const labels = layer.group().id("index-address-labels");

  for (let position = 0; position < INDEX_TOTAL_POSITIONS; position += 1) {
    if (INDEX_OMITTED_POSITIONS.has(position)) {
      continue;
    }

    const angle = -135 + position * 2.5;
    const major = position % 12 === 0;
    const tertiary = !major && position % 3 === 0;
    const innerRadius = major ? 329 : tertiary ? 342 : 348;
    const path = ticks.path(radialLinePath(innerRadius, INDEX_RADIUS, angle)).id(tickId(position, major));
    const color = major ? COLORS.line : tertiary ? COLORS.muted : COLORS.steel;
    const width = major ? STROKES.important : tertiary ? STROKES.normal : STROKES.micro;

    setStroke(path, color, width);

    if (position === 48) {
      path.attr({ stroke: COLORS.accent });
    }

    const address = addressLabels.get(position);
    if (!address) {
      continue;
    }

    const labelPoint = polarPoint(309, angle);
    labels
      .text(address)
      .id(`index-label-${address.toLowerCase()}`)
      .font({ family: "ui-monospace, SFMono-Regular, Consolas, monospace", size: 12, weight: 500 })
      .fill(position === 48 ? COLORS.accent : COLORS.text)
      .center(labelPoint.x, labelPoint.y)
      .attr({ "letter-spacing": "1px" });
  }

  return drawing.svg();
}
