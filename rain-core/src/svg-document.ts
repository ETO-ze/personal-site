import { SVG, registerWindow } from "@svgdotjs/svg.js";
import { createSVGWindow } from "svgdom";

const SVG_NAMESPACE = "http://www.w3.org/2000/svg";
const XMLNS_NAMESPACE = "http://www.w3.org/2000/xmlns/";

/**
 * Creates a serializable 1000 × 1000 SVG.js drawing for deterministic geometry.
 * svgdom requires the default namespace to be registered through the XMLNS
 * namespace before its XML serializer can emit SVG.js' generated root element.
 */
export function createSvgDocument() {
  const window = createSVGWindow();
  const document = window.document;

  registerWindow(window, document);

  const drawing = SVG(document.documentElement as unknown as SVGSVGElement).viewbox(0, 0, 1000, 1000);
  drawing.node.removeAttribute("xmlns");
  drawing.node.setAttributeNS(XMLNS_NAMESPACE, "xmlns", SVG_NAMESPACE);

  return drawing;
}
