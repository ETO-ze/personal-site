import { COLORS, STROKES } from "../tokens.js";
import { createSvgDocument } from "../svg-document.js";

const routes = [
  { id: "route-a", path: "M 186 386 C 255 335 316 361 383 403 S 460 449 500 482" },
  { id: "route-b", path: "M 807 372 C 729 348 671 383 613 427 S 544 466 510 496" },
  { id: "route-c", path: "M 696 733 C 643 683 613 631 579 582 S 532 521 508 505" },
  { id: "route-d", path: "M 286 718 C 338 675 374 625 414 576 S 469 519 492 505" }
] as const;

const primaryNodes = [
  { x: 318, y: 362 }, { x: 426, y: 426 }, { x: 676, y: 387 }, { x: 593, y: 443 }, { x: 641, y: 677 }, { x: 574, y: 579 }, { x: 374, y: 626 }
] as const;

const microNodes = [
  { x: 245, y: 355 }, { x: 278, y: 350 }, { x: 358, y: 390 }, { x: 737, y: 355 }, { x: 644, y: 405 }, { x: 724, y: 705 },
  { x: 612, y: 631 }, { x: 548, y: 545 }, { x: 318, y: 688 }, { x: 401, y: 591 }, { x: 454, y: 540 }
] as const;

function setStroke(element: ReturnType<ReturnType<typeof createSvgDocument>["path"]>, color: string, width: number): void {
  element.fill("none").stroke({ color, width }).attr({ "stroke-linecap": "round", "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke" });
}

export function renderRouterSvg(): string {
  const drawing = createSvgDocument();
  drawing.attr({ role: "img", "aria-labelledby": "router-title router-description", fill: "none" });
  drawing.element("title").id("router-title").words("DuskRain Rain Core Router Layer");
  drawing.element("desc").id("router-description").words("Four deliberate motion-ready routes with seven primary nodes and eleven micro nodes.");

  const layer = drawing.group().id("router-layer");
  const routeField = layer.group().id("router-routes");
  const nodes = layer.group().id("router-nodes");

  routes.forEach((route, index) => {
    const path = routeField.path(route.path).id(route.id);
    setStroke(path, index === 1 ? COLORS.line : COLORS.steel, index === 1 ? STROKES.important : STROKES.normal);
    path.attr({ opacity: 0.9 });
  });

  primaryNodes.forEach((node, index) => {
    const circle = nodes.circle(index === 1 ? 9 : 7).id(`router-node-${String(index + 1).padStart(2, "0")}`).center(node.x, node.y);
    circle.fill(index === 1 ? COLORS.accent : COLORS.backgroundRaised).stroke({ color: index === 1 ? COLORS.accent : COLORS.text, width: STROKES.normal });
  });

  microNodes.forEach((node, index) => {
    nodes.circle(3.4).id(`router-micro-node-${String(index + 1).padStart(2, "0")}`).center(node.x, node.y).fill(COLORS.muted).attr({ opacity: 0.8 });
  });

  return drawing.svg();
}
