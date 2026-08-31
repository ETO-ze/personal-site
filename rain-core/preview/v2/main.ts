import {
  AmbientLight,
  BoxGeometry,
  CatmullRomCurve3,
  CircleGeometry,
  Color,
  CylinderGeometry,
  DirectionalLight,
  Group,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  PerspectiveCamera,
  PointLight,
  Quaternion,
  RingGeometry,
  Scene,
  SphereGeometry,
  TorusGeometry,
  TubeGeometry,
  Vector3,
  WebGLRenderer
} from "three";
import { createTimeline } from "animejs";

type Chapter = {
  index: string;
  title: string;
  copy: string;
  status: string;
  spec: string;
  detail: [string, string];
  readout: string;
  mode: "dark" | "blueprint";
  focus: number[];
  callouts: string[];
};

type LayerEntry = {
  group: Group;
  baseZ: number;
  explodeZ: number;
  explodeX: number;
};

const canvas = document.querySelector<HTMLCanvasElement>("[data-canvas]")!;
const story = document.querySelector<HTMLElement>("[data-story]")!;
const title = document.querySelector<HTMLElement>("[data-chapter-title]")!;
const copy = document.querySelector<HTMLElement>("[data-chapter-copy]")!;
const chapterIndex = document.querySelector<HTMLElement>("[data-chapter-index]")!;
const sceneStatus = document.querySelector<HTMLElement>("[data-scene-status]")!;
const sceneSpec = document.querySelector<HTMLElement>("[data-scene-spec]")!;
const sceneReadout = document.querySelector<HTMLElement>("[data-scene-readout]")!;
const progressRail = document.querySelector<HTMLElement>("[data-progress]")!;
const fallback = document.querySelector<HTMLElement>("[data-fallback]")!;
const stage = document.querySelector<HTMLElement>("[data-stage]")!;
const chapterDetail = document.querySelector<HTMLElement>("[data-chapter-detail]")!;
const chapterButtons = Array.from(document.querySelectorAll<HTMLButtonElement>("[data-chapter-jump]"));
const callouts = Array.from(document.querySelectorAll<HTMLElement>("[data-callout]"));

if (!canvas || !story || !title || !copy || !chapterIndex || !sceneStatus || !sceneSpec || !progressRail || !fallback) {
  throw new Error("Rain Core V2 preview shell is incomplete.");
}

const chapters: Chapter[] = [
  {
    index: "01 / 08",
    title: "Dormant Core",
    copy: "八层信息结构被压缩为一个正面的路由器物。向下滚动，才能检查它的身份、路由、结构与广播状态。",
    status: "STATE / DORMANT",
    spec: "FRONTAL FACE · 8 STACKED SYSTEMS",
    detail: ["CORE / 00", "QUIET · FRONT-LOCKED · STANDBY"],
    readout: "LOAD 00.16 · TRACE 0/4 · DEPTH 0.00",
    mode: "dark",
    focus: [0, 1, 4, 6],
    callouts: ["boundary", "kernel"]
  },
  {
    index: "02 / 08",
    title: "Identity Wake",
    copy: "核心状态由静默转为可验证。四个接口依次接受凭据，朱红只标记正在发生的访问，不覆盖整个界面。",
    status: "STATE / IDENTITY VERIFIED",
    spec: "K/01 ONLINE · 4 PORTS ARMED",
    detail: ["KERNEL / 07", "AUTH CHALLENGE → PROFILE ACCEPTED"],
    readout: "LOAD 00.31 · PORTS 4/4 · AUTH 98.7%",
    mode: "dark",
    focus: [6, 7],
    callouts: ["kernel"]
  },
  {
    index: "03 / 08",
    title: "Index Align",
    copy: "144 个隐含位置开始对齐。索引环不是时间刻度，而是为路由提供稳定、可复现的地址面。",
    status: "STATE / INDEX LOCK",
    spec: "144 POSITIONS · 19.4% INTENTIONAL GAPS",
    detail: ["INDEX / 02", "ADDRESS SURFACE → LOCKED / R-07 OMITTED"],
    readout: "LOAD 00.42 · INDEX 116/144 · DRIFT 0.003",
    mode: "dark",
    focus: [1, 2],
    callouts: ["index"]
  },
  {
    index: "04 / 08",
    title: "Route Trace",
    copy: "四条主路由开始输送状态。信号并非随机粒子，而是在可读路径上移动，经过节点时留下短暂余辉。",
    status: "STATE / ROUTE PASS",
    spec: "4 MOTION ROUTES · 7 PRIMARY NODES",
    detail: ["ROUTER / 04", "SIGNAL → INDEX → OUTPUT / PASS"],
    readout: "LOAD 00.58 · TRACE 4/4 · LATENCY 12ms",
    mode: "dark",
    focus: [2, 3, 7],
    callouts: ["router", "kernel"]
  },
  {
    index: "05 / 08",
    title: "Orbital Reveal",
    copy: "镜头绕向结构侧面。边界、索引、雨矢量与内部路由开始以不同节律离开同一平面，真实厚度首次可见。",
    status: "STATE / DEPTH REVEAL",
    spec: "CAMERA ORBIT · 8 LAYERS BECOME LEGIBLE",
    detail: ["ASSEMBLY / 08", "FRONTAL MASK → SPATIAL OBJECT"],
    readout: "LOAD 00.66 · DEPTH 02.18 · ORBIT 37°",
    mode: "dark",
    focus: [0, 1, 3, 4, 5, 6],
    callouts: ["boundary", "router"]
  },
  {
    index: "06 / 08",
    title: "Blueprint Audit",
    copy: "实体材质退至工程线稿，视线从氛围转为审查。每一层的空隙、轴向关系和接口位置都可以被单独读取。",
    status: "STATE / ENGINEERING VIEW",
    spec: "WIREFRAME MODE · AXIS + LAYER CALL-OUTS",
    detail: ["AUDIT / 06", "MATERIAL OFF → STRUCTURE EXPLICIT"],
    readout: "LOAD 00.72 · WIREFRAME ON · ERROR 0.00",
    mode: "blueprint",
    focus: [0, 1, 3, 4, 5, 6, 7],
    callouts: ["boundary", "index", "router", "kernel"]
  },
  {
    index: "07 / 08",
    title: "Exploded Audit",
    copy: "八层沿横向空间轴展开：外部边界留在近端，核心与接口被固定在远端，路由关系获得可审查的间距。",
    status: "STATE / STRUCTURE EXPOSED",
    spec: "8 LAYERS · 12.4 UNITS OF DEPTH",
    detail: ["LAYER STACK / 01—08", "BOUNDARY → INDEX → RAIN → ROUTER → CORE"],
    readout: "LOAD 00.77 · DEPTH 12.40 · GAPS 8/8",
    mode: "dark",
    focus: [0, 1, 2, 3, 4, 5, 6, 7],
    callouts: ["boundary", "index", "router", "kernel"]
  },
  {
    index: "08 / 08",
    title: "Broadcast Release",
    copy: "审查结束后，所有层回收至可运行姿态。多个路由同时被广播，但核心依然保持克制、稳定并可继续检查。",
    status: "STATE / RELEASED",
    spec: "ALL ROUTES ACTIVE · ASSEMBLY HELD",
    detail: ["BROADCAST / 08", "FOUR ROUTES → STABLE OUTPUT"],
    readout: "LOAD 00.84 · TRACE 4/4 · SYSTEM STABLE",
    mode: "dark",
    focus: [2, 3, 6, 7],
    callouts: ["router", "kernel"]
  }
];

const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
renderer.setClearColor(0x252423, 0);

const scene = new Scene();
scene.fog = null;
const camera = new PerspectiveCamera(32, 1, 0.1, 100);
const assembly = new Group();
scene.add(assembly);

const graphite = new MeshStandardMaterial({ color: 0x353130, metalness: 0.58, roughness: 0.46 });
const graphiteDark = new MeshStandardMaterial({ color: 0x181716, metalness: 0.38, roughness: 0.62 });
const graphiteSoft = new MeshStandardMaterial({ color: 0x605957, metalness: 0.3, roughness: 0.55 });
const ivory = new MeshStandardMaterial({ color: 0xe8d4c7, metalness: 0.2, roughness: 0.44 });
const signal = new MeshStandardMaterial({ color: 0xe9583d, emissive: new Color(0x8b1a13), emissiveIntensity: 1.45, metalness: 0.2, roughness: 0.35 });
const glass = new MeshStandardMaterial({ color: 0xa48d83, transparent: true, opacity: 0.11, metalness: 0.1, roughness: 0.08, depthWrite: false });
const line = new MeshBasicMaterial({ color: 0xb5aaa3, transparent: true, opacity: 0.46 });
const mute = new MeshBasicMaterial({ color: 0x5a5350, transparent: true, opacity: 0.48 });
const surfaceMaterials = [
  { material: graphite, source: new Color(0x353130), blueprint: new Color(0x4c4540) },
  { material: graphiteDark, source: new Color(0x181716), blueprint: new Color(0x24211f) },
  { material: graphiteSoft, source: new Color(0x605957), blueprint: new Color(0x746a63) },
  { material: ivory, source: new Color(0xe8d4c7), blueprint: new Color(0x8c8179) },
  { material: glass, source: new Color(0xa48d83), blueprint: new Color(0x5b514b) }
];

const layers: LayerEntry[] = [];
const addLayer = (baseZ: number, explodeZ: number, explodeX: number): Group => {
  const group = new Group();
  assembly.add(group);
  layers.push({ group, baseZ, explodeZ, explodeX });
  return group;
};

const add = (group: Group, geometry: BoxGeometry | CylinderGeometry | CircleGeometry | RingGeometry | SphereGeometry | TorusGeometry | TubeGeometry, material: MeshStandardMaterial | MeshBasicMaterial, position?: Vector3): Mesh => {
  const mesh = new Mesh(geometry, material);
  if (position) mesh.position.copy(position);
  group.add(mesh);
  return mesh;
};

const addArc = (group: Group, radius: number, start: number, end: number, z: number, material: MeshStandardMaterial | MeshBasicMaterial, tube = 0.045): void => {
  const points = Array.from({ length: 22 }, (_, index) => {
    const t = start + ((end - start) * index) / 21;
    return new Vector3(Math.cos(t) * radius, Math.sin(t) * radius, z);
  });
  add(group, new TubeGeometry(new CatmullRomCurve3(points), 48, tube, 6, false), material);
};

const boundary = addLayer(0.66, -5.8, -5.1);
addArc(boundary, 4.35, -2.86, -1.05, 0, ivory, 0.055);
addArc(boundary, 4.35, -0.79, 0.55, 0, ivory, 0.055);
addArc(boundary, 4.35, 0.79, 2.4, 0, ivory, 0.055);
addArc(boundary, 4.12, -2.7, 2.76, -0.04, mute, 0.024);
addArc(boundary, 4.57, -0.04, 0.22, 0.02, signal, 0.07);

const index = addLayer(0.43, -4.2, -3.8);
const tickGeometry = new BoxGeometry(0.028, 0.19, 0.05);
const ticks = new InstancedMesh(tickGeometry, graphiteSoft, 112);
const tickMatrix = new Matrix4();
const tickQuaternion = new Quaternion();
for (let i = 0; i < 112; i += 1) {
  const angle = (i / 112) * Math.PI * 2;
  const radius = 3.62;
  tickQuaternion.setFromAxisAngle(new Vector3(0, 0, 1), angle + Math.PI / 2);
  tickMatrix.compose(new Vector3(Math.cos(angle) * radius, Math.sin(angle) * radius, 0), tickQuaternion, new Vector3(1, i % 7 === 0 ? 1.7 : 1, 1));
  ticks.setMatrixAt(i, tickMatrix);
}
ticks.instanceMatrix.needsUpdate = true;
index.add(ticks);
add(index, new TorusGeometry(3.75, 0.038, 6, 112), graphiteDark);

const rain = addLayer(0.19, -2.55, -2.5);
const vectorGeometry = new BoxGeometry(0.035, 0.66, 0.065);
for (let i = 0; i < 54; i += 1) {
  const angle = (i / 54) * Math.PI * 2;
  const radius = 2.65 + (i % 4) * 0.16;
  const vector = add(rain, vectorGeometry, i % 13 === 0 ? signal : graphiteSoft);
  vector.position.set(Math.cos(angle) * radius, Math.sin(angle) * radius, 0);
  vector.rotation.z = angle - 0.62;
}
addArc(rain, 2.92, -2.48, -1.35, 0.02, mute, 0.018);
addArc(rain, 2.92, 0.42, 1.9, 0.02, mute, 0.018);

const router = addLayer(0.0, -1.1, -1.1);
const traceSignals: Array<{ marker: Mesh; path: CatmullRomCurve3; offset: number }> = [];
const routePoints = [
  [new Vector3(-2.45, -0.55, 0), new Vector3(-0.9, -0.35, 0.16), new Vector3(-0.1, 0.32, 0)],
  [new Vector3(-1.1, 2.16, 0), new Vector3(-0.68, 1.02, 0.2), new Vector3(0.14, 0.2, 0)],
  [new Vector3(0.2, 0.18, 0), new Vector3(1.22, 0.58, 0.12), new Vector3(2.52, 0.16, 0)],
  [new Vector3(0.1, -0.1, 0), new Vector3(0.64, -1.12, 0.1), new Vector3(-0.58, -2.34, 0)]
];
routePoints.forEach((points, indexNumber) => {
  const path = new CatmullRomCurve3(points);
  add(router, new TubeGeometry(path, 36, 0.035, 5, false), indexNumber === 2 ? ivory : graphiteSoft);
  points.forEach((point, pointIndex) => {
    if (pointIndex > 0) add(router, new SphereGeometry(pointIndex === 2 ? 0.085 : 0.055, 10, 8), pointIndex === 2 ? signal : ivory, point);
  });
  const marker = add(router, new SphereGeometry(0.09, 12, 10), signal);
  traceSignals.push({ marker, path, offset: indexNumber * 0.23 });
});

const frame = addLayer(-0.24, 0.6, 0.45);
for (let i = 0; i < 3; i += 1) {
  const angle = (i / 3) * Math.PI * 2 + 0.18;
  const arm = add(frame, new BoxGeometry(0.28, 2.88, 0.26), graphite, new Vector3(Math.cos(angle) * 1.48, Math.sin(angle) * 1.48, 0));
  arm.rotation.z = angle - Math.PI / 2;
}
add(frame, new TorusGeometry(1.14, 0.09, 7, 48), graphiteDark);

const glassLayer = addLayer(-0.48, 2.1, 1.8);
add(glassLayer, new RingGeometry(0.94, 1.42, 64), glass);
add(glassLayer, new TorusGeometry(1.42, 0.038, 6, 64), ivory);
add(glassLayer, new TorusGeometry(0.92, 0.03, 6, 64), graphiteSoft);

const kernel = addLayer(-0.72, 3.55, 3.1);
const kernelOuter = add(kernel, new CylinderGeometry(0.78, 0.78, 0.29, 48), graphite);
kernelOuter.rotation.x = Math.PI / 2;
const kernelInner = add(kernel, new CylinderGeometry(0.49, 0.49, 0.34, 40), graphiteDark, new Vector3(0, 0, 0.2));
kernelInner.rotation.x = Math.PI / 2;
add(kernel, new SphereGeometry(0.12, 18, 12), signal, new Vector3(0, 0, 0.45));
const pulseRings: Mesh[] = [];
for (let i = 0; i < 3; i += 1) {
  const pulse = add(kernel, new TorusGeometry(0.32 + i * 0.2, 0.012, 5, 42), signal, new Vector3(0, 0, 0.48));
  pulseRings.push(pulse);
}
for (let i = 0; i < 4; i += 1) {
  const angle = i * Math.PI * 0.5 + Math.PI * 0.25;
  const tick = add(kernel, new BoxGeometry(0.045, 0.34, 0.06), ivory, new Vector3(Math.cos(angle) * 0.67, Math.sin(angle) * 0.67, 0.42));
  tick.rotation.z = angle;
}

const ports = addLayer(-0.96, 5.25, 4.4);
for (let i = 0; i < 4; i += 1) {
  const angle = i * Math.PI * 0.5 + 0.28;
  const port = add(ports, new BoxGeometry(0.32, 0.7, 0.22), i === 1 ? signal : graphiteSoft, new Vector3(Math.cos(angle) * 2.18, Math.sin(angle) * 2.18, 0));
  port.rotation.z = angle - Math.PI / 2;
  add(ports, new SphereGeometry(0.08, 10, 8), ivory, new Vector3(Math.cos(angle) * 2.63, Math.sin(angle) * 2.63, 0.05));
}

const face = addLayer(-1.18, 6.6, 5.55);
add(face, new CircleGeometry(3.42, 80), new MeshBasicMaterial({ color: 0x171615, transparent: true, opacity: 0.18, depthWrite: false }));
add(face, new RingGeometry(3.15, 3.18, 80), mute);

const ambient = new AmbientLight(0xd2c5bd, 1.2);
scene.add(ambient);
const warmKey = new DirectionalLight(0xffc9aa, 4.1);
warmKey.position.set(-4.5, 5.6, 7.8);
scene.add(warmKey);
const coolFill = new DirectionalLight(0x617284, 1.5);
coolFill.position.set(5, -2, 3);
scene.add(coolFill);
const coreGlow = new PointLight(0xe9583d, 18, 7, 2);
coreGlow.position.set(0, 0, 3);
scene.add(coreGlow);

const state = {
  cameraX: 0,
  cameraY: 0,
  cameraZ: 15.4,
  rigX: 0,
  rigY: 0,
  rigZ: 0,
  explode: 0,
  signal: 0.28,
  trace: 0,
  blueprint: 0,
  indexTurn: 0,
  rainTurn: 0,
  pulse: 0.2
};

const scenes = [
  { cameraX: 0, cameraY: 0, cameraZ: 15.4, rigX: 0, rigY: 0, rigZ: 0, explode: 0, signal: 0.28, trace: 0, blueprint: 0, indexTurn: 0, rainTurn: 0, pulse: 0.2 },
  { cameraX: 0.15, cameraY: 0.05, cameraZ: 15.1, rigX: 0.015, rigY: -0.02, rigZ: 0, explode: 0, signal: 1.2, trace: 0.1, blueprint: 0, indexTurn: 0.08, rainTurn: -0.03, pulse: 1 },
  { cameraX: 0.9, cameraY: 0.42, cameraZ: 14.8, rigX: 0.06, rigY: -0.13, rigZ: 0.01, explode: 0.04, signal: 0.78, trace: 0.24, blueprint: 0, indexTurn: 0.7, rainTurn: -0.22, pulse: 0.5 },
  { cameraX: 2.35, cameraY: 1.15, cameraZ: 14.15, rigX: 0.16, rigY: -0.29, rigZ: 0.035, explode: 0.1, signal: 1.35, trace: 1, blueprint: 0, indexTurn: 1.15, rainTurn: -0.46, pulse: 0.82 },
  { cameraX: 4.25, cameraY: 3.08, cameraZ: 13.05, rigX: 0.42, rigY: -0.58, rigZ: 0.06, explode: 0.22, signal: 0.88, trace: 0.45, blueprint: 0, indexTurn: 1.42, rainTurn: -0.66, pulse: 0.38 },
  { cameraX: 2.1, cameraY: 1.75, cameraZ: 18.7, rigX: 0.28, rigY: -0.39, rigZ: -0.01, explode: 0.44, signal: 0.58, trace: 0.3, blueprint: 1, indexTurn: 1.65, rainTurn: -0.78, pulse: 0.28 },
  { cameraX: 0.6, cameraY: 1.8, cameraZ: 28, rigX: 0.28, rigY: -0.34, rigZ: -0.025, explode: 1, signal: 0.74, trace: 0.36, blueprint: 0, indexTurn: 1.9, rainTurn: -0.94, pulse: 0.42 },
  { cameraX: 0.8, cameraY: 0.9, cameraZ: 16.0, rigX: 0.08, rigY: -0.16, rigZ: 0.01, explode: 0.1, signal: 1.5, trace: 1.45, blueprint: 0, indexTurn: 2.28, rainTurn: -1.25, pulse: 1.2 }
];

const timeline = createTimeline({ autoplay: false });
scenes.forEach((sceneState) => {
  timeline.add(state, { ...sceneState, duration: 820, ease: "inOut(3)" });
});

let currentProgress = 0;
let targetPointerX = 0;
let targetPointerY = 0;
let pointerX = 0;
let pointerY = 0;
let raf = 0;
let activeChapter = -1;
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function setChapter(progress: number): void {
  const chapterNumber = Math.min(chapters.length - 1, Math.floor(progress * chapters.length));
  if (chapterNumber === activeChapter) return;
  activeChapter = chapterNumber;
  const chapter = chapters[chapterNumber];
  chapterIndex.textContent = chapter.index;
  title.textContent = chapter.title;
  copy.textContent = chapter.copy;
  sceneStatus.textContent = chapter.status;
  sceneSpec.textContent = chapter.spec;
  sceneReadout.textContent = chapter.readout;
  stage.dataset.mode = chapter.mode;
  chapterDetail.innerHTML = `<span>${chapter.detail[0]}</span><span>${chapter.detail[1]}</span>`;
  chapterButtons.forEach((button, index) => button.setAttribute("aria-current", index === chapterNumber ? "step" : "false"));
  callouts.forEach((callout) => callout.dataset.active = String(chapter.callouts.includes(callout.dataset.callout ?? "")));
}

function resize(): void {
  const { width, height } = canvas.getBoundingClientRect();
  renderer.setSize(Math.max(1, width), Math.max(1, height), false);
  camera.aspect = Math.max(1, width) / Math.max(1, height);
  camera.updateProjectionMatrix();
}

function render(): void {
  const elapsed = performance.now() / 1000;
  const compactViewport = window.innerWidth < 760;
  pointerX += (targetPointerX - pointerX) * 0.04;
  pointerY += (targetPointerY - pointerY) * 0.04;
  assembly.rotation.set(state.rigX + pointerY * 0.06, state.rigY + pointerX * 0.08, state.rigZ);
  const focus = activeChapter >= 0 ? chapters[activeChapter].focus : [];
  layers.forEach((layer, index) => {
    layer.group.position.set(layer.explodeX * state.explode, 0, layer.baseZ + layer.explodeZ * state.explode);
    const emphasis = focus.includes(index) ? 1 : 0;
    const scale = 1 + emphasis * 0.024 + Math.sin(elapsed * 1.7 + index) * emphasis * 0.006;
    layer.group.scale.setScalar(scale);
    layer.group.rotation.z = (index === 1 ? state.indexTurn * 0.22 : index === 2 ? state.rainTurn * 0.16 : 0) + Math.sin(elapsed * 0.42 + index) * 0.008;
  });
  camera.position.set(state.cameraX + pointerX * 0.22, state.cameraY - pointerY * 0.16, state.cameraZ + (compactViewport ? 12 : 0));
  camera.lookAt(0, compactViewport ? 1.05 : 0, 0);
  coreGlow.intensity = 7 + state.signal * 14;
  signal.emissiveIntensity = 0.68 + state.signal * 1.42;
  surfaceMaterials.forEach(({ material, source, blueprint }) => {
    material.color.lerpColors(source, blueprint, state.blueprint);
    material.wireframe = state.blueprint > 0.48;
  });
  glass.opacity = 0.11 - state.blueprint * 0.07;
  line.color.lerpColors(new Color(0xb5aaa3), new Color(0x3b3532), state.blueprint);
  mute.color.lerpColors(new Color(0x5a5350), new Color(0x655b55), state.blueprint);
  pulseRings.forEach((ring, index) => {
    const wave = (Math.sin(elapsed * (1.5 + index * 0.25) + index * 1.9) + 1) * 0.5;
    const scale = 1 + state.pulse * (0.12 + wave * 0.32 + index * 0.05);
    ring.scale.setScalar(scale);
    ring.visible = state.pulse > 0.22;
  });
  traceSignals.forEach(({ marker, path, offset }, index) => {
    const traceProgress = (elapsed * (0.11 + state.trace * 0.16) + offset) % 1;
    marker.position.copy(path.getPointAt(traceProgress));
    const markerScale = Math.max(0.001, state.trace * (0.48 + (index % 2) * 0.18));
    marker.scale.setScalar(markerScale);
    marker.visible = state.trace > 0.04;
  });
  renderer.render(scene, camera);
  raf = requestAnimationFrame(render);
}

function updateScroll(): void {
  const rect = story.getBoundingClientRect();
  const usable = Math.max(1, story.offsetHeight - window.innerHeight);
  currentProgress = reducedMotion ? 0.875 : Math.min(1, Math.max(0, -rect.top / usable));
  timeline.seek(timeline.duration * currentProgress);
  setChapter(currentProgress);
  progressRail.style.transform = `scaleX(${Math.max(0.025, currentProgress)})`;
}

function jumpToChapter(index: number): void {
  const usable = Math.max(1, story.offsetHeight - window.innerHeight);
  window.scrollTo({ top: story.offsetTop + (index / chapters.length) * usable, behavior: reducedMotion ? "instant" : "smooth" });
}

function init(): void {
  try {
    resize();
    updateScroll();
    render();
    window.addEventListener("resize", resize);
    window.addEventListener("scroll", updateScroll, { passive: true });
    window.addEventListener("pointermove", (event) => {
      targetPointerX = (event.clientX / window.innerWidth - 0.5) * 2;
      targetPointerY = (event.clientY / window.innerHeight - 0.5) * 2;
    }, { passive: true });
    chapterButtons.forEach((button) => button.addEventListener("click", () => jumpToChapter(Number(button.dataset.chapterJump))));
    window.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      const direction = event.key === "ArrowDown" ? 1 : -1;
      event.preventDefault();
      jumpToChapter(Math.min(chapters.length - 1, Math.max(0, activeChapter + direction)));
    });
    window.addEventListener("pagehide", () => cancelAnimationFrame(raf), { once: true });
  } catch {
    fallback.hidden = false;
    canvas.hidden = true;
  }
}

if (reducedMotion) {
  story.style.minHeight = "100vh";
  currentProgress = 0.875;
}

init();
