import "./styles.css";
import { AmbientLight, Box3, DirectionalLight, Group, Object3D, PerspectiveCamera, Raycaster, Scene, Vector2, Vector3, WebGLRenderer } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { createTimeline } from "animejs";
import modelUrl from "../../v4/phase3_practice_sectors/rain_core_v4_phase3_practice_sectors.glb?url";
import fallbackImageUrl from "../../v4/phase4_static_presentation/renders/phase4_assembled_hero.png?url";

type Chapter = { index: string; title: string; copy: string; system: string; detail: string; readout: string; focus: string[] };
type StoryState = { cameraX: number; cameraY: number; cameraZ: number; targetY: number; pitch: number; yaw: number; drive: number; service: number };
type Profile = { role: string; interface: string; joint: string; release: string };

const chapters: Chapter[] = [
  { index: "01 / 08", title: "Datum", copy: "机匣是唯一固定基准。所有受力、定位和服务释放都由此开始。", system: "STATE / DATUM ESTABLISHED", detail: "FIXED CASE · PIVOT RAIL · WORLD DATUM", readout: "ONE FIXED SYSTEM · DRIVE 0.00", focus: ["FIXED_SYSTEM", "FIXED_PIVOT_MOUNTING_RAIL"] },
  { index: "02 / 08", title: "Input", copy: "单侧执行器沿固定导向进入。推杆的直线行程只在这里发生，并由曲柄转成可分配的运动。", system: "STATE / IDENTITY DRIVE", detail: "ACTUATOR ROD · CRANK · FIXED GUIDE SHOE", readout: "ONE INPUT · LINEAR TRAVEL", focus: ["ACTUATOR_ROD", "DRIVE_CRANK", "ACTUATOR_INTERFACE_GUIDE_SHOE"] },
  { index: "03 / 08", title: "Bus", copy: "曲柄把同一条命令送入环形总线；总线被导轨限制，只负责把相位分配给二十四个连接点。", system: "STATE / SHARED BUS", detail: "UNISON RING · 24 BUS LUGS · GUIDE RAIL", readout: "ONE BUS · 24 STATIONS", focus: ["UNISON_BUS_RING_UPPER", "BUS_LUG_01", "BUS_DRIVE_PIN"] },
  { index: "04 / 08", title: "Link", copy: "每个总线耳座通过销接连杆到达摇臂。连杆只传递几何关系，不是为了填满空间的装饰线。", system: "STATE / PINNED LINKAGE", detail: "BUS PIN → LINK → LEVER PIN", readout: "24 PINNED LINKS · ONE LAW", focus: ["LINK_01", "PIN_BUS_01", "PIN_LEVER_01"] },
  { index: "05 / 08", title: "Pivot", copy: "固定叉座和衬套承担支撑；摇臂围绕该点转动，再把命令交给雨翼主轴。", system: "STATE / CONSTRAINED PIVOT", detail: "CLEVIS · BUSHING · LEVER · SPINDLE", readout: "FIXED AXIS · CONTROLLED ARC", focus: ["PIVOT_CLEVIS_01", "PIVOT_BUSHING_01", "LEVER_01"] },
  { index: "06 / 08", title: "Array", copy: "二十四个雨翼复用同一套接口与运动律。重复的不是轮廓，而是可以追溯的装配关系。", system: "STATE / RAIN FIN ARRAY", detail: "24 MODULES · 24 PIVOTS · 24 OUTPUTS", readout: "ARRAY / 24 SYNCHRONIZED FINS", focus: ["RAIN_FIN_01", "RAIN_FIN_07", "RAIN_FIN_13"] },
  { index: "07 / 08", title: "Open", copy: "滚动继续推进同一个归一化 drive。执行器、总线、连杆、摇臂和全部雨翼同时抵达开启端。", system: "STATE / DRIVE 1.00", detail: "ACTUATOR → BUS → LINK → PIVOT → FIN", readout: "ONE NORMALIZED DRIVE · OPEN", focus: ["ACTUATOR_ROD", "BUS_LUG_01", "RAIN_FIN_01"] },
  { index: "08 / 08", title: "Service", copy: "服务视图按真实子总成释放：固定基准、驱动、总线、雨翼模块、Practice 扇区。它不改变机构关系，只揭示装配顺序。", system: "STATE / SERVICE RELEASE", detail: "FIXED → DRIVE → BUS → MODULES → PRACTICE", readout: "ASSEMBLY ORDER · NOT DECORATIVE EXPLOSION", focus: ["IDENTITY_DRIVE", "SHARED_SYSTEM_BUS", "RAIN_FIN_MODULES_24", "PRACTICE_SERVICE_SECTORS"] }
];

const frames: StoryState[] = [
  { cameraX: 15.5, cameraY: 13.5, cameraZ: 20.5, targetY: .25, pitch: .00, yaw: -.04, drive: .00, service: 0 },
  { cameraX: 14.8, cameraY: 10.8, cameraZ: 18.7, targetY: .30, pitch: .03, yaw: -.14, drive: .16, service: 0 },
  { cameraX: 12.8, cameraY: 13.0, cameraZ: 17.3, targetY: .28, pitch: .06, yaw: -.26, drive: .33, service: 0 },
  { cameraX: 10.9, cameraY: 9.0, cameraZ: 16.0, targetY: .35, pitch: .08, yaw: -.38, drive: .49, service: 0 },
  { cameraX: 11.8, cameraY: 11.2, cameraZ: 15.7, targetY: .26, pitch: .10, yaw: -.52, drive: .64, service: 0 },
  { cameraX: 15.2, cameraY: 14.0, cameraZ: 18.2, targetY: .25, pitch: .12, yaw: -.62, drive: .79, service: 0 },
  { cameraX: 16.7, cameraY: 12.4, cameraZ: 20.8, targetY: .20, pitch: .10, yaw: -.46, drive: 1, service: 0 },
  { cameraX: 17.3, cameraY: 18.5, cameraZ: 24.0, targetY: 1.6, pitch: .05, yaw: -.28, drive: 1, service: 1 }
];

const canvas = document.querySelector<HTMLCanvasElement>("[data-canvas]")!;
const story = document.querySelector<HTMLElement>("[data-story]")!;
const stage = document.querySelector<HTMLElement>("[data-stage]")!;
const fallback = document.querySelector<HTMLElement>("[data-fallback]")!;
const fallbackImage = document.querySelector<HTMLImageElement>("[data-fallback-image]")!;
const title = document.querySelector<HTMLElement>("[data-title]")!;
const copy = document.querySelector<HTMLElement>("[data-copy]")!;
const index = document.querySelector<HTMLElement>("[data-index]")!;
const system = document.querySelector<HTMLElement>("[data-system]")!;
const detail = document.querySelector<HTMLElement>("[data-detail]")!;
const mode = document.querySelector<HTMLElement>("[data-mode]")!;
const readout = document.querySelector<HTMLElement>("[data-readout]")!;
const progress = document.querySelector<HTMLElement>("[data-progress]")!;
const partName = document.querySelector<HTMLElement>("[data-part]")!;
const partRole = document.querySelector<HTMLElement>("[data-role]")!;
const partInterface = document.querySelector<HTMLElement>("[data-interface]")!;
const partJoint = document.querySelector<HTMLElement>("[data-joint]")!;
const partService = document.querySelector<HTMLElement>("[data-service]")!;
const explodeButton = document.querySelector<HTMLButtonElement>("[data-explode]")!;
const buttons = Array.from(document.querySelectorAll<HTMLButtonElement>("[data-jump]"));

const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75)); renderer.setClearColor(0x000000, 0);
const scene = new Scene(); const camera = new PerspectiveCamera(31, 1, .1, 100); const rig = new Group(); scene.add(rig);
scene.add(new AmbientLight(0x9ce3e7, 1.42));
const key = new DirectionalLight(0xe1ffff, 3.2); key.position.set(-10, 16, 14); scene.add(key);
const rim = new DirectionalLight(0x31cada, 2.4); rim.position.set(13, 5, -14); scene.add(rim);

const state: StoryState = { ...frames[0] };
// Scroll has one physical output.  Camera language may change per chapter, but
// the mechanism is never driven by a parallel collection of chapter states.
const driveKeyframes = [0, .04, .22, .45, .66, .86, 1, 1, 1];
const timeline = createTimeline({ autoplay: false });
// The timeline owns editorial framing only.  drive and service are derived below.
[...frames.slice(1), frames.at(-1)!].forEach(({ cameraX, cameraY, cameraZ, targetY, pitch, yaw }) => timeline.add(state, { cameraX, cameraY, cameraZ, targetY, pitch, yaw, duration: 780, ease: "inOut(3)" }));
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const raycaster = new Raycaster(); const pointer = new Vector2();
const parts = new Map<string, Object3D>(); const barLengths = new Map<string, number>(); const finPivots = new Map<number, Group>();
const serviceOffsets: [string, number][] = [["IDENTITY_DRIVE", .85], ["SHARED_SYSTEM_BUS", 1.5], ["RAIN_FIN_MODULES_24", 2.42], ["PRACTICE_SERVICE_SECTORS", 3.35]];
let model: Object3D | null = null; let activeChapter = -1; let selected: Object3D | null = null; let manualService = false; let pointerX = 0; let pointerY = 0; let targetPointerX = 0; let targetPointerY = 0; let frameId = 0;

const rad = (degrees: number): number => degrees * Math.PI / 180;
const clamp = (value: number): number => Math.min(1, Math.max(0, value));
const polar = (radius: number, angle: number): Vector3 => new Vector3(radius * Math.cos(angle), 0, -radius * Math.sin(angle));
function sampleCurve(progress: number, values: number[]): number { const scaled = clamp(progress) * (values.length - 1); const index = Math.min(values.length - 2, Math.floor(scaled)); const local = scaled - index; return values[index] + (values[index + 1] - values[index]) * local; }
function driveFromProgress(progress: number): number { return sampleCurve(progress, driveKeyframes); }
function serviceFromProgress(progress: number): number { const local = clamp((progress - .875) / .125); return local * local * (3 - 2 * local); }
const profileFor = (name: string): Profile => {
  if (name.includes("ACTUATOR") || name.includes("CRANK")) return { role: "把唯一线性输入转成环形总线所需的运动。", interface: "ACTUATOR ROD / CRANK PIN / GUIDE SHOE", joint: "SLIDER + PINNED CRANK", release: "REMOVE PIN → WITHDRAW ROD → UNBOLT ACTUATOR" };
  if (name.includes("BUS") || name.includes("UNISON")) return { role: "将同一个输入分配到二十四个运动站位。", interface: "CRANK COUPLER / GUIDE RAIL / 24 BUS LUGS", joint: "GUIDED ROTATION + PINNED LUG", release: "RELEASE COUPLER → LIFT BUS AS SUBASSEMBLY" };
  if (name.includes("LINK")) return { role: "在总线耳座与局部摇臂之间传递确定的几何关系。", interface: "BUS PIN / LEVER PIN", joint: "PINNED LINK / TWO ROTATIONAL DOF", release: "REMOVE BOTH RETAINED PINS" };
  if (name.includes("LEVER") || name.includes("PIVOT")) return { role: "由固定叉座约束运动，并将连杆行程转为雨翼摆动。", interface: "CLEVIS / BUSHING / SPINDLE", joint: "FIXED AXIS PIVOT", release: "REMOVE RETAINER → WITHDRAW SPINDLE" };
  if (name.includes("RAIN_FIN")) return { role: "二十四个同步输出件；每一片都围绕其固定主轴开合。", interface: "PIVOT SPINDLE / ROOT TAB", joint: "ROTATIONAL OUTPUT", release: "RELEASE SPINDLE AFTER LINKAGE" };
  if (name.includes("P0")) return { role: "Practice 扇区的服务边界，不参与主传动链。", interface: "CASE MOUNT / LOCAL FASTENER", joint: "FIXED SERVICE SUBASSEMBLY", release: "RELEASE LOCAL CLAMP OR LATCH" };
  return { role: "固定总成的一部分，提供定位或受力路径。", interface: "FIXED CASE DATUM", joint: "FIXED", release: "RELEASE AFTER DEPENDENT SUBASSEMBLIES" };
};

function setChapter(amount: number): void {
  const chapterIndex = Math.min(chapters.length - 1, Math.floor(amount * chapters.length));
  if (chapterIndex === activeChapter) return;
  activeChapter = chapterIndex;
  const chapter = chapters[chapterIndex];
  index.textContent = chapter.index; title.textContent = chapter.title; copy.textContent = chapter.copy; system.textContent = chapter.system; detail.textContent = chapter.detail;
  stage.dataset.blueprint = String(chapterIndex === chapters.length - 1);
  buttons.forEach((button, buttonIndex) => button.setAttribute("aria-current", buttonIndex === chapterIndex ? "step" : "false"));
  if (chapter.focus.length) showPart(parts.get(chapter.focus[0]) ?? null);
}

function showPart(part: Object3D | null): void {
  selected = part;
  if (!part) { partName.textContent = "SELECT A PART"; partRole.textContent = "点击真实部件，查看它在总成中的原因与连接关系。"; partInterface.textContent = "INTERFACE / —"; partJoint.textContent = "JOINT / —"; partService.textContent = "RELEASE / —"; stage.dataset.inspect = "false"; return; }
  const profile = profileFor(part.name); partName.textContent = part.name.replaceAll("_", " "); partRole.textContent = profile.role; partInterface.textContent = `INTERFACE / ${profile.interface}`; partJoint.textContent = `JOINT / ${profile.joint}`; partService.textContent = `RELEASE / ${profile.release}`; stage.dataset.inspect = "true";
}

function localLength(part: Object3D): number {
  const mesh = part as Object3D & { geometry?: { computeBoundingBox: () => void; boundingBox?: Box3 } };
  mesh.geometry?.computeBoundingBox();
  return Math.max(.001, (mesh.geometry?.boundingBox?.max.x ?? 1) - (mesh.geometry?.boundingBox?.min.x ?? 0));
}

function setPoint(name: string, point: Vector3, height: number): void { const part = parts.get(name); if (part) part.position.set(point.x, height, point.z); }
function setBar(name: string, start: Vector3, end: Vector3, height: number): void {
  const part = parts.get(name); const baseLength = barLengths.get(name); if (!part || !baseLength) return;
  const delta = end.clone().sub(start); const length = Math.hypot(delta.x, delta.z); part.position.copy(start).add(end).multiplyScalar(.5); part.position.y = height; part.rotation.set(0, Math.atan2(-delta.z, delta.x), 0); part.scale.set(length / baseLength, 1, 1);
}

function prepareModel(root: Object3D): void {
  root.traverse((part) => { if (part.name) parts.set(part.name, part); });
  for (let number = 1; number <= 24; number += 1) {
    const id = String(number).padStart(2, "0");
    ["ACTUATOR_ROD", "DRIVE_CRANK", "CRANK_TO_BUS_COUPLER", `LINK_${id}`, `LEVER_${id}`].forEach((name) => { const part = parts.get(name); if (part) barLengths.set(name, localLength(part)); });
    const fin = parts.get(`RAIN_FIN_${id}`); const module = parts.get(`RAIN_FIN_MODULE_${id}`); if (!fin || !module) continue;
    const base = rad(7.5 + (number - 1) * 15); const pivot = polar(4.73, base); const pivotGroup = new Group(); pivotGroup.name = `LIVE_PIVOT_${id}`; module.add(pivotGroup); pivotGroup.position.copy(pivot); pivotGroup.attach(fin); finPivots.set(number, pivotGroup);
  }
}

function updateMechanism(drive: number): void {
  const amount = clamp(drive); const busAngle = rad(-20 + 40 * amount); const rodStart = polar(0, 0).set(-8.62, 0, .55); const rodEnd = polar(0, 0).set(-7.35 + .92 * amount, 0, .55); const crankPivot = polar(0, 0).set(-6.88, 0, 1.62); const busDrivePin = polar(6.02, Math.PI + busAngle);
  setBar("ACTUATOR_ROD", rodStart, rodEnd, .33); setPoint("ACTUATOR_ROD_PIN", rodEnd, .36); setBar("DRIVE_CRANK", crankPivot, rodEnd, .38); setBar("CRANK_TO_BUS_COUPLER", crankPivot, busDrivePin, .42); setPoint("BUS_DRIVE_PIN", busDrivePin, .44);
  const upperBus = parts.get("UNISON_BUS_RING_UPPER"); if (upperBus) upperBus.rotation.y = busAngle;
  for (let number = 1; number <= 24; number += 1) {
    const id = String(number).padStart(2, "0"); const base = rad(7.5 + (number - 1) * 15); const pivot = polar(4.73, base); const busPin = polar(5.95, base + busAngle); const leverAngle = base + rad(27 - 26 * amount); const leverTip = pivot.clone().add(polar(1.05, leverAngle));
    const lug = parts.get(`BUS_LUG_${id}`); if (lug) { lug.position.set(busPin.x, .55, busPin.z); lug.rotation.set(0, base + busAngle, 0); }
    setPoint(`PIN_BUS_${id}`, busPin, .68); setBar(`LINK_${id}`, busPin, leverTip, .66); setBar(`LEVER_${id}`, pivot, leverTip, .60); setPoint(`PIN_LEVER_${id}`, leverTip, .68);
    const finPivot = finPivots.get(number); if (finPivot) finPivot.rotation.y = rad(28 * (amount - .5));
  }
}

function updateAssembly(): void {
  if (!model) return;
  pointerX += (targetPointerX - pointerX) * .045; pointerY += (targetPointerY - pointerY) * .045;
  const service = Math.max(state.service, manualService ? 1 : 0); serviceOffsets.forEach(([name, offset]) => { const group = parts.get(name); if (group) group.position.y = offset * service; });
  updateMechanism(state.drive); rig.rotation.set(state.pitch + pointerY * .045, state.yaw + pointerX * .07, 0); camera.position.set(state.cameraX + pointerX * .65, state.cameraY - pointerY * .45, state.cameraZ + (window.innerWidth < 760 ? 5 : 0)); camera.lookAt(0, state.targetY, 0);
}

function updateReadout(): void { const service = Math.max(state.service, manualService ? 1 : 0); mode.textContent = service > .65 ? "SERVICE RELEASE / DRIVE 1.00" : `ASSEMBLED / DRIVE ${state.drive.toFixed(2)}`; readout.textContent = service > .65 ? "FIXED → DRIVE → BUS → MODULES → PRACTICE" : `ONE DRIVE · 24 LIVE LINKAGES · ${Math.round(state.drive * 100)}%`; }
function resize(): void { const bounds = canvas.getBoundingClientRect(); renderer.setSize(Math.max(1, bounds.width), Math.max(1, bounds.height), false); camera.aspect = Math.max(1, bounds.width) / Math.max(1, bounds.height); camera.updateProjectionMatrix(); }
function render(): void { updateAssembly(); renderer.render(scene, camera); frameId = requestAnimationFrame(render); }
function scrollAmount(): number { const usable = Math.max(1, story.offsetHeight - window.innerHeight); return reducedMotion ? .875 : clamp(-story.getBoundingClientRect().top / usable); }
function updateScroll(): void { const amount = scrollAmount(); timeline.seek(timeline.duration * amount, true); state.drive = driveFromProgress(amount); state.service = serviceFromProgress(amount); setChapter(amount); updateReadout(); progress.style.transform = `scaleX(${Math.max(.025, amount)})`; }
function jumpTo(chapter: number): void { const usable = Math.max(1, story.offsetHeight - window.innerHeight); window.scrollTo({ top: story.offsetTop + (chapter / chapters.length) * usable, behavior: reducedMotion ? "auto" : "smooth" }); }
function fallbackToStatic(): void { fallbackImage.src = fallbackImageUrl; fallback.hidden = false; canvas.hidden = true; }
function partRoot(node: Object3D | null): Object3D | null { let current = node; while (current) { if (parts.has(current.name)) return current; current = current.parent; } return null; }
function inspectAt(event: PointerEvent): void { if (!model) return; const bounds = canvas.getBoundingClientRect(); pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1; pointer.y = -((event.clientY - bounds.top) / bounds.height) * 2 + 1; raycaster.setFromCamera(pointer, camera); const hit = raycaster.intersectObject(model, true)[0]; if (hit) showPart(partRoot(hit.object)); }

new GLTFLoader().load(modelUrl, (gltf) => { model = gltf.scene; rig.add(model); prepareModel(model); activeChapter = -1; updateScroll(); }, undefined, fallbackToStatic);
resize(); updateScroll(); render();
window.addEventListener("resize", resize); window.addEventListener("scroll", updateScroll, { passive: true });
window.addEventListener("pointermove", (event) => { targetPointerX = (event.clientX / window.innerWidth - .5) * 2; targetPointerY = (event.clientY / window.innerHeight - .5) * 2; }, { passive: true });
canvas.addEventListener("pointerdown", inspectAt); buttons.forEach((button) => button.addEventListener("click", () => jumpTo(Number(button.dataset.jump))));
explodeButton.addEventListener("click", () => { manualService = !manualService; explodeButton.setAttribute("aria-pressed", String(manualService)); explodeButton.textContent = manualService ? "RESTORE ASSEMBLY" : "RELEASE SERVICE VIEW"; updateReadout(); });
window.addEventListener("keydown", (event) => { if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); jumpTo(Math.max(0, Math.min(chapters.length - 1, activeChapter + (event.key === "ArrowDown" ? 1 : -1)))); } });
window.addEventListener("pagehide", () => cancelAnimationFrame(frameId), { once: true });
