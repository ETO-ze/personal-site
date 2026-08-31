import { installIdleMotion } from "../src/animation/idle-motion.js";
import { installScrollStory } from "../src/animation/scroll-story.js";

const canvas = document.querySelector<HTMLElement>(".boundary-canvas");
const stage = document.querySelector<HTMLElement>(".boundary-stage");
const backgroundControls = Array.from(document.querySelectorAll<HTMLButtonElement>("[data-background]"));
const scaleControls = Array.from(document.querySelectorAll<HTMLButtonElement>("[data-scale]"));
const studyName = document.querySelector<HTMLElement>("[data-study-name]");
const studyNumber = document.querySelector<HTMLElement>("[data-study-number]");
const studyCopy = document.querySelector<HTMLElement>("[data-study-copy]");
const layerStatus = document.querySelector<HTMLElement>("[data-layer-status]");
const layerSpec = document.querySelector<HTMLElement>("[data-layer-spec]");
const layerLinks = Array.from(document.querySelectorAll<HTMLAnchorElement>("[data-layer-link]"));
const motionShell = document.querySelector<HTMLElement>("[data-motion-shell]");
const scrollStory = document.querySelector<HTMLElement>("[data-scroll-story]");

const layers = {
  boundary: {
    asset: "01-boundary.svg",
    name: "Boundary Study",
    number: "01",
    copy: "独立 SVG 结构审查：断续边界、局部轮廓与上右侧访问 Gate。",
    status: "LAYER / 01 — BOUNDARY",
    spec: "R≈405 · 5 BROKEN ARCS · GATE / 320°"
  },
  index: {
    asset: "02-index-ring.svg",
    name: "Index Ring Study",
    number: "02",
    copy: "144 个隐含位置与可复现缺口构成内部地址索引，而非时间刻度。",
    status: "LAYER / 02 — INDEX RING",
    spec: "R≈354 · 144 IMPLIED POSITIONS · 19.4% OMITTED"
  },
  rain: {
    asset: "03-rain-vector.svg",
    name: "Rain Vector Study",
    number: "03",
    copy: "96 条可复现的斜向雨矢量分成 6 组节律，R/07 缺口作为可配置的结构停顿。",
    status: "LAYER / 03 — RAIN VECTOR",
    spec: "96 VECTORS · 6 RHYTHMS · R/07 CONFIGURABLE GAP"
  },
  router: {
    asset: "04-router.svg",
    name: "Router Study",
    number: "04",
    copy: "4 条可用于后续 Motion Path 的主路由，配合 7 个主节点与 11 个微节点建立内部流向。",
    status: "LAYER / 04 — ROUTER",
    spec: "4 MOTION-READY ROUTES · 7 PRIMARY NODES · 11 MICRO NODES"
  },
  structure: {
    asset: "05-structural-frame.svg",
    name: "Structural Frame Study",
    number: "05",
    copy: "非完全对称的三臂承力结构与短桥，给核心一个可辨识的器物逻辑。",
    status: "LAYER / 05 — STRUCTURAL FRAME",
    spec: "3 ASYMMETRIC ARMS · LOCAL BRIDGES · LOAD-BEARING LOGIC"
  },
  glass: {
    asset: "06-glass-chamber.svg",
    name: "Glass Chamber Study",
    number: "06",
    copy: "双精度圆环、微弱径向深度与极轻反射，保持中心安静而非 CGI 化。",
    status: "LAYER / 06 — GLASS CHAMBER",
    spec: "2 RINGS · SUBTLE RADIAL DEPTH · SVG/CSS ONLY"
  },
  kernel: {
    asset: "07-kernel.svg",
    name: "Kernel Study",
    number: "07",
    copy: "小而精确的核心状态标记，以四个短刻度和 K/01 注记稳定中心。",
    status: "LAYER / 07 — KERNEL",
    spec: "COMPACT STATE CORE · 4 TICKS · K/01"
  },
  ports: {
    asset: "08-ports.svg",
    name: "Ports Study",
    number: "08",
    copy: "Identity、Profile、Output 与 Signal 四个接口保持独立，只建立本地支架。",
    status: "LAYER / 08 — PORTS",
    spec: "4 INDEPENDENT INTERFACES · LOCAL BRACKETS · NO LONG LINKS"
  },
  full: {
    asset: "rain-core-full.svg",
    name: "Rain Core Assembly",
    number: "FULL",
    copy: "八层独立 SVG 按外至内顺序组合的完整静态 Rain Core，用于先行审查整体密度与器物感。",
    status: "FULL / STATIC RAIN CORE ASSEMBLY",
    spec: "8 LAYERS · STATIC ONLY · ANIME.JS NEXT"
  }
} as const;

type LayerName = keyof typeof layers;
const requestedLayer = new URLSearchParams(window.location.search).get("layer");
const activeLayer: LayerName = requestedLayer && requestedLayer in layers ? (requestedLayer as LayerName) : "boundary";
const layer = layers[activeLayer];

if (!canvas || !stage || !studyName || !studyNumber || !studyCopy || !layerStatus || !layerSpec) {
  throw new Error("Rain Core preview shell is incomplete.");
}

studyName.textContent = layer.name;
studyNumber.textContent = layer.number;
studyCopy.textContent = layer.copy;
layerStatus.textContent = layer.status;
layerSpec.textContent = layer.spec;
document.title = `Rain Core / ${layer.name}`;
layerLinks.forEach((link) => {
  if (link.dataset.layerLink === activeLayer) {
    link.setAttribute("aria-current", "page");
  } else {
    link.removeAttribute("aria-current");
  }
});

function setPressed(controls: HTMLButtonElement[], activeControl: HTMLButtonElement): void {
  controls.forEach((control) => control.setAttribute("aria-pressed", String(control === activeControl)));
}

backgroundControls.forEach((control) => {
  control.addEventListener("click", () => {
    stage.dataset.background = control.dataset.background;
    setPressed(backgroundControls, control);
  });
});

scaleControls.forEach((control) => {
  control.addEventListener("click", () => {
    canvas.dataset.scale = control.dataset.scale;
    setPressed(scaleControls, control);
  });
});

const layerUrl = `${import.meta.env.BASE_URL}assets/svg/${layer.asset}`;
canvas.dataset.layer = activeLayer;
const response = await fetch(layerUrl);
if (!response.ok) {
  throw new Error(`${layer.name} SVG could not be loaded (${response.status}).`);
}

canvas.innerHTML = await response.text();
const boundarySvg = canvas.querySelector("svg");
if (!boundarySvg) {
  throw new Error(`${layer.name} SVG payload is invalid.`);
}

boundarySvg.id = `${activeLayer}-svg`;
boundarySvg.setAttribute("focusable", "false");
canvas.setAttribute("aria-busy", "false");

if (activeLayer === "full" && motionShell && scrollStory) {
  motionShell.dataset.motionMode = "scroll";
  installIdleMotion(boundarySvg, true);
  installScrollStory(boundarySvg, scrollStory, (progress) => {
    if (progress < 0.24) {
      layerStatus.textContent = "SCROLL / INITIALIZE";
      layerSpec.textContent = "INDEX +5° · RAIN -7° · ROUTER ALIGN";
    } else if (progress < 0.68) {
      layerStatus.textContent = "SCROLL / EXPLODED VIEW";
      layerSpec.textContent = "LAYER DEPTH · STRUCTURE EXPOSED · CORE HELD";
    } else {
      layerStatus.textContent = "SCROLL / OUTPUT ROUTE";
      layerSpec.textContent = "PORT-C OPEN · ROUTE PASS · SYSTEM ACTIVE";
    }
  });
}
