import { createTimeline } from "animejs";

type ScrollStatus = (progress: number) => void;

function setTransformOrigin(element: Element | null): void {
  if (element instanceof SVGElement) {
    element.style.transformBox = "view-box";
    element.style.transformOrigin = "500px 500px";
  }
}

export function installScrollStory(root: SVGSVGElement, target: HTMLElement, onProgress: ScrollStatus): void {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }

  const select = <T extends Element>(selector: string): T => {
    const element = root.querySelector<T>(selector);
    if (!element) {
      throw new Error(`Scroll story is missing ${selector}.`);
    }
    return element;
  };
  const boundary = select<SVGGElement>("#boundary-layer");
  const index = select<SVGGElement>("#index-layer");
  const rain = select<SVGGElement>("#rain-vector-layer");
  const router = select<SVGGElement>("#router-layer");
  const frame = select<SVGGElement>("#structural-frame-layer");
  const glass = select<SVGGElement>("#glass-chamber");
  const kernel = select<SVGGElement>("#kernel-layer");
  const ports = select<SVGGElement>("#ports-layer");

  [boundary, index, rain, router, frame, glass, kernel, ports].forEach(setTransformOrigin);

  const timeline = createTimeline({ autoplay: false })
    .add(index, { rotate: 5, duration: 700, ease: "linear" }, 0)
    .add(rain, { rotate: -7, scale: 1.025, duration: 700, ease: "linear" }, 0)
    .add(router, { rotate: 3, x: 8, y: -5, duration: 700, ease: "linear" }, 0)
    .add(kernel, { rotate: -4, scale: 1.05, duration: 700, ease: "linear" }, 0)
    .add(boundary, { x: -16, y: -9, scale: 0.97, duration: 900, ease: "inOutSine" })
    .add(index, { x: -8, y: -4, scale: 0.985, duration: 900, ease: "inOutSine" }, "<<")
    .add(rain, { x: 12, y: 8, scale: 1.06, duration: 900, ease: "inOutSine" }, "<<")
    .add(router, { x: 19, y: 11, scale: 1.1, duration: 900, ease: "inOutSine" }, "<<")
    .add(frame, { x: 3, y: 2, scale: 1.04, duration: 900, ease: "inOutSine" }, "<<")
    .add(glass, { x: -8, y: -10, scale: 0.93, duration: 900, ease: "inOutSine" }, "<<")
    .add(kernel, { x: -15, y: -17, scale: 0.82, duration: 900, ease: "inOutSine" }, "<<")
    .add(ports, { x: 22, y: 12, scale: 1.06, duration: 900, ease: "inOutSine" }, "<<");

  const update = (): void => {
    const start = window.scrollY + target.getBoundingClientRect().top - window.innerHeight * 0.35;
    const range = Math.max(1, target.offsetHeight + window.innerHeight * 0.3);
    const progress = Math.min(1, Math.max(0, (window.scrollY - start) / range));
    timeline.seek(timeline.duration * progress);
    onProgress(progress);
  };

  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update, { passive: true });
  update();
}
