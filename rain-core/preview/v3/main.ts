import "./styles.css";
import { AmbientLight, DirectionalLight, Group, PerspectiveCamera, Raycaster, Scene, Vector2, Vector3, WebGLRenderer, type Object3D } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { createTimeline } from "animejs";

type Chapter = { index: string; title: string; copy: string; system: string; detail: string; mode: string; readout: string; focus: string[] };
type StageState = { cameraX: number; cameraY: number; cameraZ: number; pitch: number; yaw: number; roll: number; explode: number; blueprint: number };
type PartNode = Object3D & { userData: { explode_vector?: unknown; role?: string; mate_interface?: string; joint?: string; rc_type?: string } };

const chapters: Chapter[] = [
  { index: "01 / 08", title: "Datum", copy: "这不是悬浮图标。底板是唯一固定件：所有力、定位和拆装路径都从这里追溯。", system: "STATE / GROUND ESTABLISHED", detail: "G01 BASE PLATE · WORLD DATUM", mode: "ASSEMBLED / GROUND", readout: "ONE FIXED PART · D0 ORIGIN", focus: ["PRT_G01_BASE_PLATE", "PRT_G02_FRONT_HOUSING"] },
  { index: "02 / 08", title: "Support", copy: "前后两只轴承将主轴限制在同一轴线上；它们承担径向支撑，锁紧螺母负责轴向保持。", system: "STATE / SHAFT SUPPORTED", detail: "D01–02 BEARINGS · D03 SHAFT · D05 LOCKNUT", mode: "SECTION / SUPPORT PATH", readout: "COAXIAL FIT · AXIS +Z", focus: ["PRT_D01_REAR_BEARING", "PRT_D02_FRONT_BEARING", "PRT_D03_MAIN_SHAFT", "PRT_D05_LOCKNUT"] },
  { index: "03 / 08", title: "Transmit", copy: "键连接的转子把主轴扭矩交给四孔法兰；销钉设定相位，螺栓承受夹紧。", system: "STATE / TORQUE TRANSFER", detail: "D04 ROTOR · M01 FLANGE · M02 DOWELS", mode: "DRIVE / INDEXED FLANGE", readout: "KEY + CLAMP · 4 STATIONS", focus: ["PRT_D04_ROTOR", "PRT_M01_MANIFOLD", "PRT_M02_DOWEL_PAIR", "PRT_M03_BOLT_CIRCLE"] },
  { index: "04 / 08", title: "Capture", copy: "第一通道以鞍座固定到法兰。销轴只允许连杆旋转，双导轨只允许滑台沿径向移动。", system: "CHANNEL 01 / CAPTURE", detail: "C01 YOKE · PIN · LINK · TWIN RAILS", mode: "KINEMATIC / ONE DOF", readout: "PIVOT ±24° · SLIDE 90MM", focus: ["PRT_C01_YOKE", "PRT_C01_PIVOT_PIN", "PRT_C01_LINK", "PRT_C01_RAIL", "PRT_C01_CARRIAGE", "PRT_C01_TOOL"] },
  { index: "05 / 08", title: "Filter", copy: "第二通道复用相同接口，不复用含糊造型。末端滤环可在不扰动导轨的前提下快拆维护。", system: "CHANNEL 02 / FILTER", detail: "C02 REPEATED INTERFACE · SERVICE TOOL", mode: "MODULE / BAYONET", readout: "REPEATABLE SADDLE · LOCK SCREW", focus: ["PRT_C02_YOKE", "PRT_C02_PIVOT_PIN", "PRT_C02_RAIL", "PRT_C02_CARRIAGE", "PRT_C02_TOOL"] },
  { index: "06 / 08", title: "Meter", copy: "第三通道以相同的受控运动送入计量端。管线穿过胶圈、夹具和键控接头，不再是漂浮光线。", system: "CHANNEL 03 / METER", detail: "C03 SLIDER · METER · CLAMPED ROUTE", mode: "ROUTE / RESTRAINED", readout: "GROMMET · CLAMP · CONNECTOR", focus: ["PRT_C03_RAIL", "PRT_C03_CARRIAGE", "PRT_C03_TOOL", "PRT_C03_CONDUIT"] },
  { index: "07 / 08", title: "Output", copy: "第四通道把信号送至排出端；外环由四根支柱承托，并把雨水导向单一排水口。", system: "CHANNEL 04 / OUTPUT", detail: "C04 TOOL · B01 GUARD · B03 DRAIN", mode: "BOUNDARY / DRAIN", readout: "GUARDED ENVELOPE · ONE DRAIN", focus: ["PRT_C04_TOOL", "PRT_C04_CONDUIT", "PRT_B01_GUARD_RING", "PRT_B02_STANDOFF_SET", "PRT_B03_DRAIN_SPOUT"] },
  { index: "08 / 08", title: "Service", copy: "拆解遵循反向装配：盖板、接头、紧固件、销轴、通道模块、法兰，最后才是主轴。点击任一零件审阅它的接口与释放方式。", system: "STATE / SERVICE SEQUENCE", detail: "COVER → TOOL → PIN → MODULE → CORE", mode: "EXPLODED / INSPECT", readout: "44 PARTS · 10 INTERFACES", focus: [] }
];

const states: StageState[] = [
  { cameraX: 0, cameraY: 0, cameraZ: 2.38, pitch: 0, yaw: 0, roll: 0, explode: 0, blueprint: 0 },
  { cameraX: .03, cameraY: .02, cameraZ: 2.13, pitch: .05, yaw: -.10, roll: 0, explode: .03, blueprint: 0 },
  { cameraX: .08, cameraY: .08, cameraZ: 2.25, pitch: .10, yaw: -.22, roll: .01, explode: .10, blueprint: 0 },
  { cameraX: .15, cameraY: .12, cameraZ: 2.34, pitch: .14, yaw: -.32, roll: .01, explode: .17, blueprint: 0 },
  { cameraX: .20, cameraY: .14, cameraZ: 2.42, pitch: .17, yaw: -.41, roll: .02, explode: .25, blueprint: 0 },
  { cameraX: .19, cameraY: .13, cameraZ: 2.30, pitch: .15, yaw: -.50, roll: .02, explode: .35, blueprint: 0 },
  { cameraX: .09, cameraY: .18, cameraZ: 2.60, pitch: .17, yaw: -.35, roll: .01, explode: .48, blueprint: .25 },
  { cameraX: .04, cameraY: .12, cameraZ: 2.82, pitch: .12, yaw: -.22, roll: 0, explode: 1, blueprint: 1 }
];

const canvas = document.querySelector<HTMLCanvasElement>("[data-canvas]")!;
const story = document.querySelector<HTMLElement>("[data-story]")!;
const stage = document.querySelector<HTMLElement>("[data-stage]")!;
const fallback = document.querySelector<HTMLElement>("[data-fallback]")!;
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
const scene = new Scene(); const camera = new PerspectiveCamera(30, 1, .01, 100); const rig = new Group(); scene.add(rig);
scene.add(new AmbientLight(0x9ce3e7, 1.45));
const key = new DirectionalLight(0xe1ffff, 3.1); key.position.set(-1.5, 2.5, 4); scene.add(key);
const rim = new DirectionalLight(0x31cada, 2.5); rim.position.set(2, -1.5, 2.8); scene.add(rim);

const state: StageState = { ...states[0] };
const timeline = createTimeline({ autoplay: false }); states.forEach((frame) => timeline.add(state, { ...frame, duration: 780, ease: "inOut(3)" }));
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const raycaster = new Raycaster(); const pointer = new Vector2();
const partNodes = new Map<string, PartNode>(); const basePositions = new Map<string, Vector3>();
let model: Object3D | null = null; let activeChapter = -1; let selected: PartNode | null = null; let manualExplode = false; let pointerX = 0; let pointerY = 0; let targetPointerX = 0; let targetPointerY = 0; let frameId = 0;

function vectorFrom(value: unknown): Vector3 | null { return Array.isArray(value) && value.length === 3 && value.every((item) => typeof item === "number") ? new Vector3(value[0], value[1], value[2]) : null; }
function partRoot(node: Object3D | null): PartNode | null { let current = node; while (current) { const candidate = current as PartNode; if (candidate.userData?.rc_type === "part") return candidate; current = current.parent; } return null; }
function releaseText(part: PartNode): string { const vector = vectorFrom(part.userData.explode_vector); if (!vector) return "RELEASE / NOT RECORDED"; const axes = [vector.x ? `X ${vector.x > 0 ? "+" : "−"}` : "", vector.y ? `Y ${vector.y > 0 ? "+" : "−"}` : "", vector.z ? `Z ${vector.z > 0 ? "+" : "−"}` : ""].filter(Boolean).join(" / "); return `RELEASE / ${axes}`; }
function showPart(part: PartNode | null): void { if (selected && selected !== part) selected.scale.setScalar(1); selected = part; if (!part) { partName.textContent = "SELECT A PART"; partRole.textContent = "Click a component to expose why it exists."; partInterface.textContent = "INTERFACE / —"; partJoint.textContent = "JOINT / —"; partService.textContent = "RELEASE / —"; stage.dataset.inspect = "false"; return; } part.scale.setScalar(1.035); partName.textContent = part.name.replace("PRT_", "").replaceAll("_", " "); partRole.textContent = part.userData.role ?? "FUNCTION NOT REGISTERED"; partInterface.textContent = `INTERFACE / ${part.userData.mate_interface ?? "—"}`; partJoint.textContent = `JOINT / ${part.userData.joint ?? "—"}`; partService.textContent = releaseText(part); stage.dataset.inspect = "true"; }
function setChapter(amount: number): void { const chapterIndex = Math.min(chapters.length - 1, Math.floor(amount * chapters.length)); if (chapterIndex === activeChapter) return; activeChapter = chapterIndex; const data = chapters[chapterIndex]; index.textContent = data.index; title.textContent = data.title; copy.textContent = data.copy; system.textContent = data.system; detail.textContent = data.detail; mode.textContent = data.mode; readout.textContent = data.readout; stage.dataset.blueprint = String(data.mode.includes("EXPLODED")); buttons.forEach((button, buttonIndex) => button.setAttribute("aria-current", buttonIndex === chapterIndex ? "step" : "false")); if (data.focus.length) showPart(partNodes.get(data.focus[0]) ?? null); }
function resize(): void { const bounds = canvas.getBoundingClientRect(); renderer.setSize(Math.max(1, bounds.width), Math.max(1, bounds.height), false); camera.aspect = Math.max(1, bounds.width) / Math.max(1, bounds.height); camera.updateProjectionMatrix(); }
function collectModel(gltfScene: Object3D): void { gltfScene.traverse((node) => { const part = node as PartNode; if (part.userData?.rc_type === "part" && vectorFrom(part.userData.explode_vector)) { partNodes.set(part.name, part); basePositions.set(part.name, part.position.clone()); } }); }
function updateAssembly(): void { if (!model) return; pointerX += (targetPointerX - pointerX) * .045; pointerY += (targetPointerY - pointerY) * .045; rig.rotation.set(state.pitch + pointerY * .045, state.yaw + pointerX * .07, state.roll); const amount = Math.max(state.explode, manualExplode ? 1 : 0); partNodes.forEach((part, name) => { const base = basePositions.get(name)!; const vector = vectorFrom(part.userData.explode_vector)!; part.position.copy(base).addScaledVector(vector, amount); }); camera.position.set(state.cameraX + pointerX * .08, state.cameraY - pointerY * .06, state.cameraZ + (window.innerWidth < 760 ? .62 : 0)); camera.lookAt(0, window.innerWidth < 760 ? .12 : 0, .06); }
function render(): void { updateAssembly(); renderer.render(scene, camera); frameId = requestAnimationFrame(render); }
function updateScroll(): void { const usable = Math.max(1, story.offsetHeight - window.innerHeight); const amount = reducedMotion ? .875 : Math.min(1, Math.max(0, -story.getBoundingClientRect().top / usable)); timeline.seek(timeline.duration * amount); setChapter(amount); progress.style.transform = `scaleX(${Math.max(.025, amount)})`; }
function jumpTo(chapter: number): void { const usable = Math.max(1, story.offsetHeight - window.innerHeight); window.scrollTo({ top: story.offsetTop + (chapter / chapters.length) * usable, behavior: reducedMotion ? "instant" : "smooth" }); }
function fallbackToStatic(): void { fallback.hidden = false; canvas.hidden = true; }
function inspectAt(event: PointerEvent): void { if (!model) return; const bounds = canvas.getBoundingClientRect(); pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1; pointer.y = -((event.clientY - bounds.top) / bounds.height) * 2 + 1; raycaster.setFromCamera(pointer, camera); const hit = raycaster.intersectObject(model, true)[0]; if (hit) showPart(partRoot(hit.object)); }

new GLTFLoader().load("/rain-core/assets/v3/rain_core_v3_assembly1.glb", (gltf) => { model = gltf.scene; model.scale.setScalar(2.36); rig.add(model); collectModel(model); setChapter(0); }, undefined, fallbackToStatic);
resize(); updateScroll(); render();
window.addEventListener("resize", resize); window.addEventListener("scroll", updateScroll, { passive: true });
window.addEventListener("pointermove", (event) => { targetPointerX = (event.clientX / window.innerWidth - .5) * 2; targetPointerY = (event.clientY / window.innerHeight - .5) * 2; }, { passive: true });
canvas.addEventListener("pointerdown", inspectAt); buttons.forEach((button) => button.addEventListener("click", () => jumpTo(Number(button.dataset.jump))));
explodeButton.addEventListener("click", () => { manualExplode = !manualExplode; explodeButton.setAttribute("aria-pressed", String(manualExplode)); explodeButton.textContent = manualExplode ? "RESTORE ASSEMBLY" : "RELEASE SERVICE VIEW"; });
window.addEventListener("keydown", (event) => { if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); jumpTo(Math.max(0, Math.min(chapters.length - 1, activeChapter + (event.key === "ArrowDown" ? 1 : -1)))); } });
window.addEventListener("pagehide", () => cancelAnimationFrame(frameId), { once: true });
