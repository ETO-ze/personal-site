import { animate, createScope, stagger, svg } from "animejs";

const transformOrigin = "500px 500px";
type AnimationParameters = Parameters<typeof animate>[1];

function setTransformOrigin(element: Element | null): void {
  if (!(element instanceof SVGElement)) {
    return;
  }

  element.style.transformBox = "view-box";
  element.style.transformOrigin = transformOrigin;
}

function animateIfPresent(element: Element | null, parameters: AnimationParameters): void {
  if (element) {
    animate(element, parameters);
  }
}

export function installIdleMotion(root: SVGSVGElement, scrollDriven = false): void {
  createScope({
    root,
    mediaQueries: {
      reduceMotion: "(prefers-reduced-motion: reduce)"
    }
  }).add((scope) => {
    if (scope?.matches.reduceMotion) {
      root.dataset.motion = "reduced";
      return;
    }

    const select = <T extends Element>(selector: string): T | null => root.querySelector<T>(selector);
    const selectAll = <T extends Element>(selector: string): T[] => Array.from(root.querySelectorAll<T>(selector));
    const boundary = select<SVGGElement>("#boundary-layer");
    const index = select<SVGGElement>("#index-layer");
    const rain = select<SVGGElement>("#rain-vector-layer");
    const glass = select<SVGGElement>("#glass-chamber");
    const kernel = select<SVGGElement>("#kernel-layer");
    const outputPort = select<SVGGElement>("#port-output");
    const signalState = select<SVGCircleElement>("#kernel-state");
    const accentVector = select<SVGPathElement>("#rain-vector-053");
    const routes = selectAll<SVGPathElement>("#router-routes path");

    [boundary, index, rain, glass, kernel, outputPort].forEach(setTransformOrigin);
    root.dataset.motion = "active";

    if (!scrollDriven) {
      animateIfPresent(index, { rotate: 360, duration: 92_000, ease: "linear", loop: true });
      animateIfPresent(rain, { rotate: -360, duration: 128_000, ease: "linear", loop: true });
      animateIfPresent(boundary, { rotate: 360, duration: 220_000, ease: "linear", loop: true });
      animateIfPresent(kernel, { rotate: 360, duration: 24_000, ease: "linear", loop: true });
    }
    animateIfPresent(glass, { scale: [1, 1.018], duration: 4_800, ease: "inOutSine", alternate: true, loop: true });
    animateIfPresent(outputPort, { opacity: [0.62, 1], duration: 2_600, ease: "inOutSine", alternate: true, loop: true });
    animateIfPresent(signalState, { scale: [0.72, 1.22], duration: 1_600, ease: "inOutSine", alternate: true, loop: true });
    animateIfPresent(accentVector, { opacity: [0.28, 1], duration: 2_100, ease: "inOutSine", alternate: true, loop: true });

    if (routes.length) {
      animate(svg.createDrawable(routes), {
        draw: ["0 0", "0 1", "1 1"],
        duration: 2_900,
        delay: stagger(140),
        ease: "inOutQuad",
        loop: true,
        loopDelay: 3_800
      });
    }
  });
}
