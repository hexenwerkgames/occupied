/**
 * ToiletEscape - Babylon.js scene viewer.
 *
 * Responsibilities (rendering side only): load the room exported from Blender,
 * set up lighting / materials, fixed-viewpoint camera with free look, hover + pick.
 * Game logic (what a click means, which viewpoint to go to) lives in C# (Blazor).
 *
 * Blender coordinates (x east, y north, z up) are converted through the glTF
 * root node, never by hand - see blenderToWorld().
 */
import {
  AbstractMesh,
  AppendSceneAsync,
  Color3,
  Color4,
  Constants,
  DefaultRenderingPipeline,
  Effect,
  PostProcess,
  DepthRenderer,
  DynamicTexture,
  Engine,
  HemisphericLight,
  ImageProcessingConfiguration,
  Matrix,
  Mesh,
  MeshBuilder,
  MirrorTexture,
  Node,
  PBRMaterial,
  Quaternion,
  Plane,
  PointerEventTypes,
  Ray,
  PointLight,
  ParticleSystem,
  ReflectionProbe,
  RenderTargetTexture,
  Scene,
  ShadowGenerator,
  SpotLight,
  SSAO2RenderingPipeline,
  StandardMaterial,
  Texture,
  TransformNode,
  UniversalCamera,
  Vector3,
  VertexData,
  VertexBuffer,
} from "@babylonjs/core";
import "@babylonjs/loaders/glTF";
import * as audio from "./audio";
import * as wet from "./wetHands";
import { WaterFx, type FlushMode, type ToiletInfo } from "./water";
import { FaucetStream } from "./stream";
import { Fires } from "./fire";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface DotNetRef {
  invokeMethodAsync(method: string, ...args: unknown[]): Promise<unknown>;
}

type Extras = Record<string, unknown>;

interface Viewpoint {
  name: string;
  position: Vector3;
  target: Vector3;
  extras: Extras;
}

export interface ViewpointDto {
  name: string;
  start: boolean;
  pose: string | null;
}

/** A hinged part (lid): rotation about its origin, which edit 009 put on the hinge line. */
interface Hinge {
  base: Quaternion;
  axis: Vector3;
  angle: number;
  target: number;
  openAngle: number;
}

/** State visuals sent by Blazor (node names as in Blender). */
export interface VisualDto {
  hide?: string[];
  show?: string[];
  open?: string[];   // rotate about the node's hinge (custom props hinge_axis / open_deg)
  close?: string[];
  play?: string[];   // baked glTF animations (Blender NLA track name); instant = jump to the end
  watch?: number[];  // animated only: the camera turns to this point (Blender coordinates)
  watch_stay?: boolean; // the camera stays there (no look back), e.g. the intro turning to the door
  watch_seconds?: number; // duration of the turn (default WATCH_SECONDS, quick); slow = cutscene
  yank?: string[];   // nodes are ripped upwards, then hidden (instant: just hidden)
  tug?: string[];    // nodes jerk up a little and settle back (animated only)
  tug_scale?: number; // tug strength, 1 = default (e.g. 0.1: something stuck that barely gives)
  plunge?: string[]; // nodes are shown, pumped up and down, pulled out and hidden again (animated only)
  carry?: string[];  // nodes lifted out together with the plunge, then hidden
  lamp?: number[];   // damaged ceiling lamp: [level 0..1, r, g, b, shift_m, drop_m] - dim, tinted, light from one end;
                     // drop: the light hangs this far below the ceiling (the shattered lamp's guts)
  corridor?: number; // corridor light behind the door, 0..1 (fades; instant when not animated)
  tint?: Record<string, number[]>; // mesh name -> [r, g, b(, alpha)] base colour (fades); [] = back to the original
  stagger?: number;  // animated only: the player nearly falls over (strength, 1 = full)
  delay?: number;    // animated only: seconds before this visual starts (e.g. until something hits)
  press?: string[];    // buttons: pushed in towards the wall and let go (animated only)
  pressed?: string[];  // buttons held in (e.g. wedged with a paperclip)
  released?: string[]; // held buttons let go
  flush?: FlushMode;   // water in the bowl: free / clogged / full flush, running (jammed) / stop
  flash?: string[];      // animated only: an item used here - shown, slides in from flash_move, works, slides back, hidden
  flash_move?: number[]; // Blender vector (m): where the flashed item comes from (default: 10 cm towards the player)
  flash_seconds?: number; // total time, default 2.2
  flash_turn?: number;   // degrees: instead of poking, the item turns back and forth by this much (coin in a screw slot)
  flash_axis?: number[]; // Blender vector, turn axis through the item's centre (default: vertical)
  flash_turn_from?: number; // degrees: the item sits turned by this much the whole time (lined up with the slot)
  rattle?: string[];     // animated only: nodes shake along rattle_move and settle (a blocked door jolting)
  rattle_move?: number[]; // Blender vector (m), default 6 mm along x
  rattle_delay?: number;  // seconds before the rattle (the rest of the visual starts at once)
  handle?: string[];      // animated only: door handle parts pushed down about the pivot and sprung back
  handle_pivot?: string;  // node on the turning axis (rose / neck), default: the first handle node
  handle_axis?: number[]; // Blender vector of the turning axis (default x: the door sits in the west wall)
  handle_deg?: number;    // how far down, default 38
  handle_tries?: number;  // presses in a row (2 = rattling at a locked door), default 1
  sfx?: string[];         // animated only: one-shot sounds (slots in wwwroot/audio/audio.json), after delay
  ambient?: Record<string, number>; // ambient loops -> level (0 = off); instant when not animated
  wet?: "clean" | "room" | "toilet"; // animated only: the hands get wet (UI touches leave drops; toilet = its tint)
  fire?: Record<string, number[]>;
  power?: number;    // 0 = fuse tripped: the ceiling lamp (and whatever hangs from it) stays dark, 1 = power back
  sparks?: number[]; // animated only: one burst of sparks at [bx, by, bz, count, underwater (0/1)]
  sway?: Record<string, number[]>; // node -> [amplitude deg, period s]: slow pendulum about its origin; [] = stop // named fire -> [bx, by, bz (flame base), level 0..1 (0 out, ~0.25 embers), size]
}

interface Motion {
  node: TransformNode;
  base: Vector3;
  kind: "yank" | "tug" | "plunge" | "carry" | "flash" | "rattle";
  t: number;
  scale: number;
  move?: Vector3;   // flash / rattle: offset in the parent's local space
  dur?: number;     // flash / rattle: total seconds
  turn?: number;    // flash: turn angle (rad) while working, about axis (parent-local) through the pivot
  turnFrom?: number; // flash: constant offset angle (rad)
  axis?: Vector3;
  baseRot?: Quaternion;
}

/** wwwroot/loader.js: loading screen with real progress (absent in tools that load the page differently). */
interface LoaderApi {
  room(): Promise<Uint8Array | null>;
  progress(name: string, loaded: number, total: number): void;
  prep(f: number, compiling?: boolean): void;
}
const loaderApi = () => (window as unknown as { toiletLoader?: LoaderApi }).toiletLoader;

interface HandleMotion {
  node: TransformNode;
  basePos: Vector3;
  baseRot: Quaternion;
  pivot: Vector3;   // parent space
  axis: Vector3;    // parent space, sign chosen so that the lever goes down
  deg: number;
  tries: number;
  t: number;
}

export interface PickDto {
  node: string;
  interactable: string;
  props: Record<string, string>;
}

// ---------------------------------------------------------------------------
// Tunables
// ---------------------------------------------------------------------------

const PRESS_DEPTH = 0.005;   // m, flush button travel
const PRESS_SECONDS = 0.55;  // in, hold, out
/** Focus: a warm orange glow around the hovered / selected object, added on top, slowly breathing. */
const FOCUS_GLOW = new Color3(0.8, 0.42, 0.08);
const FOCUS_PULSE_SECONDS = 1.8;   // one slow breath, no flicker
const FOCUS_PULSE_MIN = 0.55;      // glow strength at the low point (1 = full)
// broken objects with a hole: the intact original, drawn into the mask only, fills the hole - otherwise the
// glow traces the jagged inner edge on whatever is seen through it. (The broken toilet lid had one, but its
// pieces fly off and the fill then outlined a whole lid on the toilet. None at the moment.)
const FOCUS_FILL: Record<string, string> = {};
const LAMP_CRACK_GLOW = 0.35;    // crack brightness relative to the lamp panel
const FOCUS_OCCLUDERS = /^(Wall_|Floor$|Ceiling)/;   // room shell: hides what lies behind it in the mask
const FOCUS_FILL_LAYER = 0x10000000;   // outside the camera's default layer mask: never in the normal render
const FOCUS_RADIUS_PX = 7;         // how far the glow reaches out from the silhouette

// Outer glow: mask of the focused object (white; only the room shell occludes, so things in front of it - an
// object in the bowl - do not get a glow rim), blurred; added only outside the silhouette. Own pass instead of HighlightLayer: that one needs a stencil, which the MSAA
// post-process target does not have (no glow at all). Full resolution + MSAA: a half-resolution mask gave a
// stair-stepped inner edge.
Effect.ShadersStore["focusGlowFragmentShader"] = `
precision highp float;
varying vec2 vUV;
uniform sampler2D textureSampler;
uniform sampler2D maskSampler;
uniform vec2 radius;      // glow reach in UV
uniform vec2 texel;       // one screen pixel in UV
uniform vec3 glowColor;   // already scaled by the pulse
void main(void) {
  vec4 base = texture2D(textureSampler, vUV);
  if (glowColor.r + glowColor.g + glowColor.b <= 0.0) { gl_FragColor = base; return; }
  // soft silhouette (1 px) so the glow's inner edge is as smooth as the anti-aliased object edge
  float m = (texture2D(maskSampler, vUV).r * 2.0
           + texture2D(maskSampler, vUV + vec2(texel.x, 0.0)).r + texture2D(maskSampler, vUV - vec2(texel.x, 0.0)).r
           + texture2D(maskSampler, vUV + vec2(0.0, texel.y)).r + texture2D(maskSampler, vUV - vec2(0.0, texel.y)).r) / 6.0;
  float sum = 0.0, wsum = 0.0;
  for (int i = 0; i < 48; i++) {
    float a = float(i) * 2.39996;              // golden angle spiral
    float r = sqrt((float(i) + 0.5) / 48.0);
    vec2 o = vec2(cos(a), sin(a)) * r * radius;
    float w = (1.0 - r) * (1.0 - r);           // dense near the edge, fading out fast
    sum += texture2D(maskSampler, vUV + o).r * w;
    wsum += w;
  }
  // gentle gain: many small parts close together (shards) must not add up to a bright cloud
  float glow = clamp(sum / wsum * 1.2, 0.0, 0.85) * (1.0 - m);
  gl_FragColor = vec4(base.rgb + glowColor * glow, base.a);
}`;
const LOOK_SPEED = 0.0045;          // radians per pixel of drag
const PITCH_LIMIT = (80 * Math.PI) / 180;
const DRAG_THRESHOLD_PX = 5;
const TRANSITION_SECONDS = 0.7;
const WATCH_SECONDS = 0.3;
const WATCH_HOLD = 1.8;        // after watching an event, look back to where the player looked before
const YANK_SECONDS = 0.35;     // plunger ripped up
const YANK_HEIGHT = 0.55;
const YANK_HOLD = 0.25;        // stays up in the hand a moment, then goes into the inventory
const TUG_SECONDS = 0.3;
const TUG_HEIGHT = 0.02;
const PLUNGE_STROKES = 3;
const PLUNGE_STROKE = 0.45;   // seconds per push
const PLUNGE_DEPTH = 0.05;
const PLUNGE_LIFT = 0.4;      // pull out of the bowl
const PLUNGE_LIFT_HEIGHT = 0.4;
const PLUNGE_HOLD = 0.5;
const PLUNGE_PUSHES = PLUNGE_STROKES * PLUNGE_STROKE;
const FLASH_SECONDS = 2.2;
const FLASH_SLIDE = 0.35;     // in / out
const RATTLE_SECONDS = 0.6;
const HANDLE_DOWN = 0.14;     // door handle: push down
const HANDLE_HOLD = 0.22;     // held down (and tugged)
const HANDLE_UP = 0.3;        // spring back
const HANDLE_GAP = 0.08;      // between two tries
const MOTION_SECONDS: Record<string, number> = { yank: YANK_SECONDS + YANK_HOLD, tug: TUG_SECONDS,
                         plunge: PLUNGE_PUSHES + PLUNGE_LIFT + PLUNGE_HOLD,
                         carry: PLUNGE_PUSHES + PLUNGE_LIFT + PLUNGE_HOLD };
const STAGGER_RISE = 0.14;     // nearly falling over: fast lurch back ...
const STAGGER_FALL = 0.9;      // ... slow recovery
const STAGGER_BACK = 0.07;
const STAGGER_DOWN = 0.035;
const STAGGER_PITCH = 0.14;    // rad, head tips back (looks up)
const STAGGER_ROLL = 0.06;
const TURN_SECONDS = 0.45;
const HINGE_SECONDS = 0.6;   // time for a 180 degree swing
const TINT_SECONDS = 2.5;    // a tinted surface (dirty toilet water) blends to its new colour
const LEVEL_FOLLOW = 3;      // water surfaces ease towards their target level (1/s)
const LOOK_STEP = (35 * Math.PI) / 180;   // one tilt step of the look pad
const NAV_KEYS: Record<string, string> = {
  ArrowLeft: "left", a: "left", A: "left",
  ArrowRight: "right", d: "right", D: "right",
  ArrowUp: "up", w: "up", W: "up",
  ArrowDown: "down", s: "down", S: "down",
  Escape: "pause", Backspace: "back",
  " ": "center",
  Enter: "enter",
  F9: "debug",
  "1": "1", "2": "2", "3": "3", "4": "4", "5": "5", "6": "6", "7": "7", "8": "8", "9": "9",
};
const TURN_PITCH_UP = (10 * Math.PI) / 180;
const TURN_PITCH_DOWN = (30 * Math.PI) / 180;
const TURN_LEVEL_PITCH = (20 * Math.PI) / 180; // slightly down: walls and fittings, not bare paint
const MAX_FPS = 60;   // frame cap (capFrameRate)
const ENV_READY_TIMEOUT_MS = 30000;

// Light: cool fluorescent, slightly reduced fill; the look comes from contrast + a strong soft vignette
// (chosen from a comparison of variants: "Kontrast & Vignette")
const CEILING_LIGHT_INTENSITY = 5.5;
const CEILING_LIGHT_COLOR = new Color3(0.9, 0.96, 1.0);   // cool fluorescent
const FILL_INTENSITY = 0.2;
const ENV_INTENSITY = 0.75;
const CHROME_ENV_BOOST = 2.2; // per-material multiplier on top of ENV_INTENSITY
const CORRIDOR_POOL_LEVEL = 0.55;   // brightness of the light fan under the door (corridor lit)
const CORRIDOR_FLOOR_COLOR = new Color3(0.45, 0.38, 0.27);

// sRGB colors for the procedural tile textures
const WALL_TILE = "#ecede8";
const WALL_GROUT = "#b9bab3";
const WALL_PAINT = "#cfd2c8";
const FLOOR_TILE = "#9e9ea0";
const FLOOR_GROUT = "#7a7a7a";
const WALL_GROUT_PX = 3;     // 128 px = 20 cm -> ~5 mm joint
const FLOOR_GROUT_PX = 4;    // 256 px = 30 cm -> ~5 mm joint

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const extrasOf = (n: Node | null | undefined): Extras | undefined =>
  (n?.metadata as { gltf?: { extras?: Extras } } | undefined)?.gltf?.extras;

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

function lerpAngle(a: number, b: number, t: number): number {
  let d = (b - a) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return a + d * t;
}

const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

function yawPitchTo(from: Vector3, to: Vector3): { yaw: number; pitch: number } {
  const d = to.subtract(from);
  return { yaw: Math.atan2(d.x, d.z), pitch: -Math.atan2(d.y, Math.hypot(d.x, d.z)) };
}

/** Assign UVs computed from world position (box projection), e.g. for tiles. */
function setWorldUVs(mesh: Mesh, fn: (p: Vector3, n: Vector3) => [number, number]) {
  const pos = mesh.getVerticesData(VertexBuffer.PositionKind);
  const nor = mesh.getVerticesData(VertexBuffer.NormalKind);
  if (!pos || !nor) return;
  const wm = mesh.computeWorldMatrix(true);
  const count = pos.length / 3;
  const uvs = new Float32Array(count * 2);
  const p = new Vector3();
  const n = new Vector3();
  for (let i = 0; i < count; i++) {
    Vector3.TransformCoordinatesFromFloatsToRef(pos[3 * i], pos[3 * i + 1], pos[3 * i + 2], wm, p);
    Vector3.TransformNormalFromFloatsToRef(nor[3 * i], nor[3 * i + 1], nor[3 * i + 2], wm, n);
    const [u, v] = fn(p, n);
    uvs[2 * i] = u;
    uvs[2 * i + 1] = v;
  }
  mesh.setVerticesData(VertexBuffer.UVKind, uvs, false);
}

/** Pixel noise so the tiles do not look like flat vector art. */
function speckle(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, amount: number) {
  const img = ctx.getImageData(x, y, w, h);
  for (let i = 0; i < img.data.length; i += 4) {
    const r = (Math.random() - 0.5) * amount;
    img.data[i] += r;
    img.data[i + 1] += r;
    img.data[i + 2] += r;
  }
  ctx.putImageData(img, x, y);
}

function canvasTexture(
  scene: Scene,
  name: string,
  w: number,
  h: number,
  draw: (ctx: CanvasRenderingContext2D) => void,
  clampV = false,
): DynamicTexture {
  const tex = new DynamicTexture(name, { width: w, height: h }, scene, true);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  draw(ctx);
  tex.update();
  tex.wrapU = Texture.WRAP_ADDRESSMODE;
  tex.wrapV = clampV ? Texture.CLAMP_ADDRESSMODE : Texture.WRAP_ADDRESSMODE;
  tex.anisotropicFilteringLevel = 8;
  return tex;
}

/** One tile (repeats), grout split across the edges so neighbours line up. */
function drawTile(ctx: CanvasRenderingContext2D, x: number, y: number, s: number, tile: string, grout: string,
                  groutPx: number, noise: number) {
  ctx.fillStyle = grout;
  ctx.fillRect(x, y, s, s);
  ctx.fillStyle = tile;
  const g = groutPx / 2;
  ctx.fillRect(x + g, y + g, s - groutPx, s - groutPx);
  if (noise > 0) speckle(ctx, x, y, s, s, noise);
}

// ---------------------------------------------------------------------------
// Viewer
// ---------------------------------------------------------------------------

class ToiletViewer {
  private engine: Engine;
  private scene: Scene;
  private camera: UniversalCamera;
  private root: AbstractMesh | null = null;
  private viewpoints = new Map<string, Viewpoint>();
  private currentViewpoint = "";

  private yaw = 0;
  private pitch = 0;
  private tween: { fromPos: Vector3; toPos: Vector3; fromYaw: number; toYaw: number; fromPitch: number;
                  seconds?: number;
                   toPitch: number; t: number } | null = null;

  private pointerDown: { x: number; y: number; button: number } | null = null;
  private dragging = false;
  private hovered: Node | null = null;
  // keyboard selection of a large surface (water): the visible point it was found at
  private hoverPoint: Vector3 | null = null;
  private selected: Node | null = null;  // object whose action menu is open
  private hinges = new Map<Node, Hinge>();
  private levels = new Map<Node, { current: number; target: number }>();
  private tints = new Map<AbstractMesh, { original: Color3; from: Color3; to: Color3; t: number;
                                          alpha0: number; alphaFrom: number; alphaTo: number }>();
  private motions: Motion[] = [];
  private handles: HandleMotion[] = [];
  private water: WaterFx | null = null;
  private fires: Fires | null = null;
  private depthRenderer: DepthRenderer | null = null;
  private stream: FaucetStream | null = null;
  private overflow: FaucetStream | null = null;
  private staggerT = -1;            // < 0: no stagger running
  private staggerStrength = 0;
  private staggerOffset = new Vector3();
  private eyePos = new Vector3(0.6, 1.6, 0.4);   // true eye position; the camera adds the stagger offset
  private watchReturn: { yaw: number; pitch: number } | null = null;
  private watchReturnAt = 0;
  private lastUserMove = -1;           // time of the last camera input by the player
  private freeLook = false;             // drag to look around (option); default: turn arrows
  // focus: outer glow around the parts of the hovered / selected object. Full-resolution layer: at the default
  // half resolution the glow edge frayed where parts touch (seat on bowl)
  private focusMeshes: Mesh[] = [];
  private focusMask: RenderTargetTexture | null = null;
  private focusMatOn: StandardMaterial | null = null;
  private focusMatOff: StandardMaterial | null = null;
  private focusColor = new Color3(0, 0, 0);   // glow colour scaled by the pulse; black = off
  private focusTime = 0;
  private focusFills = new Map<string, Mesh>();   // original name -> mask-only clone
  // buttons: rest position, held in, running press (seconds, -1 = none)
  private presses = new Map<TransformNode, { base: Vector3; held: boolean; t: number }>();

  private ceilingLight!: SpotLight;
  private burntMeshes: AbstractMesh[] = [];   // bin fuel, char, ember lumps, soot liner + floor (see init)
  private fillLight!: HemisphericLight;
  private lampMaterial: PBRMaterial | null = null;
  // damaged lamp: steady (no flicker - user feedback), faded in once
  private lamp = { level: 1, target: 1, color: new Color3(1, 1, 1), shift: 0, drop: 0 };
  private powerOn = true;
  private medusaLeds: { mat: PBRMaterial; base: number }[] = [];
  private sways = new Map<TransformNode, { base: Quaternion; amp: number; period: number; t: number }>();
  private ceilingBase = new Vector3();
  private lampEmissive = 1;
  private lampCrackMaterial: PBRMaterial | null = null;
  // corridor behind the door: light + glowing floor, seen through the gap; goes out when everyone has left
  private corridor = { level: 1, target: 1 };
  private corridorPool: StandardMaterial | null = null;
  private doorBacking: Mesh | null = null;
  private corridorFloorMat!: StandardMaterial;
  private lightOn = true;
  private offByTimer = false;
  private motionSensor = true;
  // the sensor only counts once the player pressed Start: on the title screen the light must stay on
  private sensorArmed = false;
  private motionTimeout = 40;
  private lastActivity = performance.now() / 1000;

  private readonly onResize = () => this.engine.resize();
  // Navigation keys go to Blazor, which knows which moves the current view allows
  private readonly onKey = (e: KeyboardEvent) => {
    this.activity();
    const nav = e.key === "Tab" ? (e.shiftKey ? "prev" : "next") : NAV_KEYS[e.key];
    if (!nav || e.repeat || (e.target as HTMLElement)?.tagName === "INPUT") return;
    e.preventDefault();
    void this.dotnet?.invokeMethodAsync("OnNavKey", nav);
  };

  constructor(private canvas: HTMLCanvasElement, private dotnet: DotNetRef | null) {
    this.engine = new Engine(canvas, true, { stencil: true, preserveDrawingBuffer: true }, true);
    this.scene = new Scene(this.engine);
    this.scene.clearColor = new Color4(0, 0, 0, 1);
    this.scene.ambientColor = new Color3(0, 0, 0);

    this.camera = new UniversalCamera("eye", new Vector3(0.6, 1.6, 0.4), this.scene);
    // Babylon rewrites upVector from the full rotation whenever rotation.z changes (stagger roll) and then keeps
    // that skewed vector: every later turn looked tilted. Derive up from the rotation every frame instead.
    this.camera.updateUpVectorFromRotation = true;
    wet.onFirstWetTouch(() => void this.dotnet?.invokeMethodAsync("OnWetTouch"));
    this.camera.inputs.clear();          // own drag-look, no walking
    this.camera.minZ = 0.01;
    this.camera.maxZ = 30;
    this.camera.fov = 0.85;

    window.addEventListener("resize", this.onResize);
    canvas.addEventListener("contextmenu", (e) => e.preventDefault()); // right-drag = look around
    window.addEventListener("keydown", this.onKey);
  }

  async load(url: string): Promise<ViewpointDto[]> {
    // the loading screen already downloads the room (in parallel with the runtime); else load the URL here.
    // explicit extension: the URL may carry a cache-busting query string
    const loader = loaderApi();
    const bytes = loader ? await loader.room() : null;
    if (bytes) await AppendSceneAsync(bytes, this.scene, { pluginExtension: ".glb" });
    else {
      await AppendSceneAsync(url, this.scene, { pluginExtension: ".glb",
        onProgress: (e) => loader?.progress("room", e.loaded, e.lengthComputable ? e.total : 0) });
    }
    loader?.prep(0.3);
    this.root = this.scene.getMeshByName("__root__");

    this.collectViewpoints();
    this.setupMaterials();
    this.water = new WaterFx(this.scene);
    this.fires = new Fires(this.scene, (b) => this.blenderToWorld(b));
    // camera-space depth of the opaque scene: the smoke column fades out softly where it meets walls/lid
    // (transparent meshes and particles are not in it)
    // The open bin lid is left out: the flames and the pale smoke test against this map themselves and so
    // always stay in front of the lid (they rise right in front of it; cut by it they showed hard edges).
    // Costs a second pass over the whole scene: rendered only while fire/smoke is there (updateFires), at
    // half resolution (soft edges and the occlusion test sample it by screen UV - any size works)
    const depthRenderer = this.depthRenderer = this.scene.enableDepthRenderer(this.camera, false, true, undefined, true);
    const depthMap = depthRenderer.getDepthMap();
    const halfSize = () => depthMap.resize({ width: Math.max(1, this.engine.getRenderWidth() >> 1),
                                             height: Math.max(1, this.engine.getRenderHeight() >> 1) });
    halfSize();
    this.engine.onResizeObservable.add(halfSize);
    depthRenderer.enabled = false;
    const lid = this.scene.getNodeByName("TrashBin_Lid");
    if (lid) depthMap.renderListPredicate = (m) => m !== lid && !m.isDescendantOf(lid);
    this.fires.setDepth(depthMap);
    const burnt = this.burntMeshes = this.scene.meshes.filter((m) => /^TrashFire_(Fuel|Char|Embers|Soot_Inside)/.test(m.name));
    this.fires.exclude(burnt);
    // burnt paper and char: matte black, no sheen. Room light and env reflection (F0 0.04, grazing Fresnel)
    // still turned the dark paper balls a pale grey from standing height. Fuel gets its own material
    // now (tint clone) so the paper in the full bin keeps its look.
    for (const m of burnt) {
      if (/^TrashFire_Fuel/.test(m.name)) this.prepareTint(m);
      if (!(m.material instanceof PBRMaterial)) continue;
      m.material.metallicF0Factor = 0;
      m.material.environmentIntensity = 0.15;
      m.material.roughness = 1;
    }
    // smoke haze: exp2 fog switched on now with density 0 - turning it on later recompiles every material
    this.scene.fogMode = Scene.FOGMODE_EXP2;
    this.scene.fogDensity = 0;
    const fw = this.scene.getMeshByName("Faucet_Water");
    if (fw instanceof Mesh) {
      this.stream = new FaucetStream(this.scene, fw, this.water, (n) => this.waterColour(n));
      this.overflow = this.makeOverflow(fw);
    }
    this.setupLights();
    this.setupMirror();
    this.setupReflections();
    this.setupPostProcessing();
    this.setupInput();
    for (const n of this.scene.getNodes()) if (extrasOf(n)?.["initially_hidden"]) n.setEnabled(false);
    // the loader autoplays the first animation; baked animations only run when a state asks for them
    for (const g of this.scene.animationGroups) g.stop();

    const start = this.startViewpointName();
    this.goTo(start, true);

    this.scene.onBeforeRenderObservable.add(() => this.update(this.engine.getDeltaTime() / 1000));
    if (new URLSearchParams(location.search).has("fps")) this.fpsOverlay();
    this.capFrameRate(MAX_FPS);
    this.engine.runRenderLoop(() => this.scene.render());
    loader?.prep(0.5, true);

    // Keep the loading screen up until the room renders completely (cap: never hang forever)
    await Promise.race([this.envReady, new Promise((r) => setTimeout(r, ENV_READY_TIMEOUT_MS))]);

    return [...this.viewpoints.values()].map((v) => ({
      name: v.name,
      start: v.extras["start"] === true || v.extras["start"] === 1,
      pose: (v.extras["pose"] as string) ?? null,
    }));
  }

  // --- coordinates ----------------------------------------------------------

  /** Blender (x east, y north, z up) -> Babylon world, through the glTF root transform. */
  private blenderToWorld(v: ArrayLike<number>): Vector3 {
    const gltf = new Vector3(v[0], v[2], -v[1]);
    const wm = this.root ? this.root.computeWorldMatrix(true) : Matrix.Identity();
    return Vector3.TransformCoordinates(gltf, wm);
  }

  // --- viewpoints -----------------------------------------------------------

  private collectViewpoints() {
    for (const node of this.scene.getNodes()) {
      const ex = extrasOf(node);
      if (!ex?.["viewpoint"]) continue;
      const tn = node as unknown as { getAbsolutePosition(): Vector3 };
      const target = this.blenderToWorld(ex["look_target"] as number[]);
      this.viewpoints.set(node.name, { name: node.name, position: tn.getAbsolutePosition().clone(), target,
                                       extras: ex });
    }
  }

  private startViewpointName(): string {
    for (const v of this.viewpoints.values()) if (v.extras["start"]) return v.name;
    return this.viewpoints.keys().next().value ?? "";
  }

  goTo(name: string, instant = false, facing?: Vector3) {
    const vp = this.viewpoints.get(name);
    if (!vp) return;
    // facing: keep the viewpoint's own tilt, only turn towards what the player looked at before
    let { yaw, pitch } = yawPitchTo(vp.position, vp.target);
    if (facing) yaw = yawPitchTo(vp.position, facing).yaw;
    this.watchReturn = null;
    if (instant) {
      this.eyePos.copyFrom(vp.position);
      this.yaw = yaw;
      this.pitch = pitch;
      this.tween = null;
    } else {
      if (name !== this.currentViewpoint) {
        const level = this.water?.roomLevel() ?? null;
        audio.sfx(level !== null && level > 0.03 ? "step_wade" : "step");
      }
      this.tween = { fromPos: this.restPos(), toPos: vp.position.clone(), fromYaw: this.yaw,
                     toYaw: yaw, fromPitch: this.pitch, toPitch: pitch, t: 0 };
    }
    this.currentViewpoint = name;
    void this.dotnet?.invokeMethodAsync("OnViewpointChanged", name);
  }

  /** Turns the view by 90 degrees in place (dir -1 = left, +1 = right). */
  turn(dir: number) {
    const own = this.ownView();
    this.userMoved();
    // Level out steep views (e.g. looking up at the vent) - turning keeps a natural eye height
    const basePitch = own.pitch < -TURN_PITCH_UP || own.pitch > TURN_PITCH_DOWN ? TURN_LEVEL_PITCH : own.pitch;
    // snap to the viewpoint's 90 degree grid, so an event camera (watch) never leaves a crooked heading behind
    const vp = this.viewpoints.get(this.currentViewpoint);
    const grid = vp ? yawPitchTo(vp.position, vp.target).yaw : 0;
    const step = Math.PI / 2;
    const toYaw = grid + (Math.round((own.yaw - grid) / step) + dir) * step;
    const pos = this.tween ? this.tween.toPos : this.restPos();
    this.tween = { fromPos: this.restPos(), toPos: pos.clone(), fromYaw: this.yaw,
                   toYaw, fromPitch: this.pitch, toPitch: basePitch, t: 0, seconds: TURN_SECONDS };
  }

  /** Where the player itself is looking: before an event camera took over, else the current/target view. */
  private ownView(): { yaw: number; pitch: number } {
    if (this.watchReturn) return { ...this.watchReturn };
    return { yaw: this.tween ? this.tween.toYaw : this.yaw, pitch: this.tween ? this.tween.toPitch : this.pitch };
  }

  /** Player input on the camera: cancels event camera, look back and lurch. */
  private userMoved() {
    this.activity();
    this.lastUserMove = performance.now() / 1000;
    this.staggerT = -1;
    this.staggerOffset.setAll(0);
  }

  /** Tilts the view one step (dir -1 = up, +1 = down). */
  look(dir: number) {
    const own = this.ownView();
    this.userMoved();
    const pitch = Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, own.pitch + dir * LOOK_STEP));
    const yaw = own.yaw;
    const pos = this.tween ? this.tween.toPos : this.restPos();
    this.tween = { fromPos: this.restPos(), toPos: pos.clone(), fromYaw: this.yaw, toYaw: yaw,
                   fromPitch: this.pitch, toPitch: pitch, t: 0, seconds: TURN_SECONDS };
  }

  /** Turns the head (not the position) towards a point, e.g. something that is falling down. */
  watch(target: number[], stay = false, seconds = WATCH_SECONDS) {
    // look back to where the player was looking before, once the event is over
    if (stay) this.watchReturn = null;
    else if (!this.watchReturn) {
      this.watchReturn = { yaw: this.tween ? this.tween.toYaw : this.yaw, pitch: this.tween ? this.tween.toPitch : this.pitch };
    }
    this.watchReturnAt = performance.now() / 1000 + seconds + WATCH_HOLD;
    const pos = this.tween ? this.tween.toPos : this.restPos();
    const { yaw, pitch } = yawPitchTo(pos, this.blenderToWorld(target));
    this.tween = { fromPos: this.restPos(), toPos: pos.clone(), fromYaw: this.yaw, toYaw: yaw,
                   fromPitch: this.pitch, toPitch: Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, pitch)), t: 0,
                   seconds };
  }

  /** Eye position without the momentary stagger offset (the camera is eyePos + offset every frame). */
  private restPos(): Vector3 {
    return this.eyePos.clone();
  }

  /** Back to the current viewpoint's own direction. */
  recenter() {
    // hard reset: no lurch, no roll, exact viewpoint
    this.userMoved();
    this.goTo(this.currentViewpoint);
  }

  private reported = new Set<string>();
  private reportOnce(what: string, err: unknown) {
    if (this.reported.has(what)) return;
    this.reported.add(what);
    console.error(`[scene] ${what} update failed`, err);
  }

  /** Goes back to another viewpoint, facing what the player was just looking at. */
  back(name: string) {
    this.activity();
    const here = this.viewpoints.get(this.currentViewpoint);
    this.goTo(name, false, here?.target);
  }

  setFreeLook(on: boolean) {
    this.freeLook = on;
    this.canvas.style.cursor = on ? "grab" : "default";
  }

  /** Applies the look of an object state: show/hide parts, open/close hinged lids. */
  applyVisual(v: VisualDto, animate: boolean) {
    if (animate && v.delay) {
      const rest = { ...v, delay: 0 };
      const at = performance.now() / 1000;
      window.setTimeout(() => {
        // the player moved the camera meanwhile: show the effect, but don't grab the view
        this.applyVisual(this.lastUserMove > at ? { ...rest, watch: undefined, stagger: undefined } : rest, true);
      }, v.delay * 1000);
      return;
    }
    if (animate) for (const k of v.sfx ?? []) audio.sfx(k);
    if (animate && v.wet) {
      const floor = v.wet === "room" ? this.waterColour("Floor_Water") : undefined;
      wet.setWet(1, v.wet === "toilet" ? this.toiletTint() : floor ? [floor.r, floor.g, floor.b] : null);
    }
    for (const [k, level] of Object.entries(v.ambient ?? {})) audio.ambient(k, level, animate ? undefined : 0);
    if (animate && v.rattle && !v.rattle_delay) audio.sfx("door_rattle");
    if (animate && v.flush && v.flush !== "stop" && v.flush !== "running") audio.sfx("flush_" + v.flush);
    if (v.flush === "running") audio.ambient("flush_running", 1, animate ? undefined : 0);
    if (v.flush === "stop") audio.ambient("flush_running", 0, animate ? undefined : 0);
    if (animate && v.press?.length) audio.sfx("flush_button");
    // "Prefix_*" matches every node whose name starts with Prefix_
    const byName = (name: string) => name.endsWith("*")
      ? this.scene.getNodes().filter((n) => n.name.startsWith(name.slice(0, -1)))
      : this.scene.getNodes().filter((n) => n.name === name);
    // show first, then hide: hide wins (a wildcard show can carry exceptions)
    for (const name of v.show ?? []) for (const n of byName(name)) n.setEnabled(true);
    for (const name of v.hide ?? []) for (const n of byName(name)) n.setEnabled(false);
    for (const [names, open] of [[v.open, true], [v.close, false]] as const) {
      for (const name of names ?? []) for (const n of byName(name)) this.setHinge(n, open, animate);
    }
    for (const [name, rgb] of Object.entries(v.tint ?? {})) for (const n of byName(name)) {
      if (n instanceof AbstractMesh) this.setTint(n, rgb, animate);
    }
    if (typeof v.corridor === "number") {
      this.corridor.target = v.corridor;
      if (!animate) this.corridor.level = v.corridor;
    }
    if (v.lamp) {
      const [level, r, g, b, shift] = v.lamp;
      this.lamp.target = level;
      if (!animate) this.lamp.level = level;
      this.lamp.color = new Color3(r ?? 1, g ?? 1, b ?? 1);
      this.lamp.shift = shift ?? 0;
      this.lamp.drop = v.lamp[5] ?? 0;
    }
    for (const [name, spec] of Object.entries(v.fire ?? {})) this.fires?.apply(name, spec, animate);
    if (typeof v.power === "number") this.powerOn = v.power > 0;
    if (animate && v.sparks) this.sparkBurst(v.sparks);
    for (const [name, spec] of Object.entries(v.sway ?? {})) for (const n of byName(name)) {
      if (!(n instanceof TransformNode)) continue;
      const old = this.sways.get(n);
      if (!spec.length) {
        if (old) n.rotationQuaternion = old.base.clone();
        this.sways.delete(n);
        continue;
      }
      const base = old?.base ?? (n.rotationQuaternion ?? Quaternion.FromEulerVector(n.rotation)).clone();
      this.sways.set(n, { base, amp: (spec[0] * Math.PI) / 180, period: spec[1] ?? 3.5, t: old?.t ?? 0 });
    }
    if (animate && v.watch) this.watch(v.watch, v.watch_stay, v.watch_seconds);
    if (animate && v.stagger) { this.staggerT = 0; this.staggerStrength = v.stagger; }
    for (const [names, kind] of [[v.yank, "yank"], [v.tug, "tug"], [v.plunge, "plunge"], [v.carry, "carry"]] as const) {
      for (const name of names ?? []) for (const n of byName(name)) {
        if (!(n instanceof TransformNode)) continue;
        if (!animate) { if (kind !== "tug") n.setEnabled(false); continue; }
        if (kind === "plunge") {
          n.setEnabled(true);
          const brush = /brush/i.test(n.name);
          for (let i = 0; i < PLUNGE_STROKES; i++) {
            window.setTimeout(() => audio.sfx(brush ? "brush_stir" : "plunger_plunge"), i * PLUNGE_STROKE * 1000);
          }
          if (!brush) window.setTimeout(() => audio.sfx("plunger_pull_out"), PLUNGE_PUSHES * 1000);
        }
        // restarting a running motion: keep its rest position, not the displaced one
        const base = this.motions.find((m) => m.node === n)?.base ?? n.position.clone();
        this.motions = this.motions.filter((m) => m.node !== n);
        if (kind === "carry") n.setEnabled(true);
        const scale = kind === "tug" && typeof v.tug_scale === "number" ? v.tug_scale : 1;
        this.motions.push({ node: n, base, kind, t: 0, scale });
      }
    }
    if (animate && v.rattle && v.rattle_delay) {
      const later: VisualDto = { rattle: v.rattle, rattle_move: v.rattle_move };
      window.setTimeout(() => this.applyVisual(later, true), v.rattle_delay * 1000);
      v = { ...v, rattle: undefined };
    }
    if (animate && v.handle?.length) this.pressHandle(v, byName);
    for (const [names, kind] of [[v.flash, "flash"], [v.rattle, "rattle"]] as const) {
      for (const name of names ?? []) for (const n of byName(name)) {
        if (!(n instanceof TransformNode)) continue;
        if (!animate) { if (kind === "flash") n.setEnabled(false); continue; }
        const base = this.motions.find((m) => m.node === n)?.base ?? n.position.clone();
        this.motions = this.motions.filter((m) => m.node !== n);
        const mv = kind === "flash" ? (v.flash_move ?? [0.1, 0, 0]) : (v.rattle_move ?? [0.006, 0, 0]);
        const dirWorld = this.blenderToWorld(mv).subtract(this.blenderToWorld([0, 0, 0]));
        const parent = n.parent as TransformNode | null;
        const inv = parent ? parent.computeWorldMatrix(true).clone().invert() : Matrix.Identity();
        const move = Vector3.TransformNormal(dirWorld, inv);
        const dur = kind === "flash" ? (v.flash_seconds ?? FLASH_SECONDS) : RATTLE_SECONDS;
        if (kind === "flash") { n.setEnabled(true); n.position.copyFrom(base.add(move)); }
        let turn: number | undefined, axis: Vector3 | undefined, baseRot: Quaternion | undefined;
        if (kind === "flash" && v.flash_turn) {
          // turn about the item's own centre (the use props are modelled in place: origin at the world origin)
          if (n instanceof AbstractMesh) n.setPivotPoint(n.getBoundingInfo().boundingBox.center);
          const aw = this.blenderToWorld(v.flash_axis ?? [0, 0, 1]).subtract(this.blenderToWorld([0, 0, 0]));
          axis = Vector3.TransformNormal(aw, inv).normalize();
          baseRot = this.motions.find((m) => m.node === n)?.baseRot
            ?? (n.rotationQuaternion?.clone() ?? Quaternion.FromEulerVector(n.rotation));
          turn = (v.flash_turn * Math.PI) / 180;
        }
        const turnFrom = ((v.flash_turn_from ?? 0) * Math.PI) / 180;
        if (axis && baseRot) n.rotationQuaternion = Quaternion.RotationAxis(axis, turnFrom).multiply(baseRot);
        this.motions.push({ node: n, base, kind, t: 0, scale: 1, move, dur, turn, axis, baseRot, turnFrom });
      }
    }
    for (const name of v.play ?? []) {
      const g = this.scene.getAnimationGroupByName(name);
      if (!g) continue;
      g.stop();
      if (animate) g.start(false, 1, g.from, g.to);
      else { g.start(false, 1, g.to, g.to); }
    }
    for (const [names, how] of [[v.pressed, "hold"], [v.released, "let"], [v.press, "tap"]] as const) {
      for (const name of names ?? []) for (const n of byName(name)) {
        if (!(n instanceof TransformNode)) continue;
        let p = this.presses.get(n);
        if (!p) { p = { base: n.position.clone(), held: false, t: -1 }; this.presses.set(n, p); }
        if (how === "hold") p.held = true;
        else if (how === "let") p.held = false;
        else if (animate && !p.held) p.t = 0;
        this.applyPress(n, p);
      }
    }
    if (v.flush) this.water?.flush(animate || v.flush === "running" || v.flush === "stop" ? v.flush : "stop");
    if (this.selected && !this.selected.isEnabled()) this.selected = null;
    this.refreshHighlight();
  }

  /** Button travel: towards the wall it is mounted on (Blender +y, the pre-wall), in the node's parent space. */
  private applyPress(n: TransformNode, p: { base: Vector3; held: boolean; t: number }) {
    let k = p.held ? 1 : 0;
    if (!p.held && p.t >= 0) {
      const t = p.t;
      k = t < 0.1 ? t / 0.1 : t < 0.3 ? 1 : Math.max(0, 1 - (t - 0.3) / (PRESS_SECONDS - 0.3));
    }
    const dirWorld = this.blenderToWorld([0, 1, 0]).subtract(this.blenderToWorld([0, 0, 0]));
    const parent = n.parent as TransformNode | null;
    const inv = parent ? parent.computeWorldMatrix(true).clone().invert() : Matrix.Identity();
    const local = Vector3.TransformNormal(dirWorld, inv).normalize();
    n.position.copyFrom(p.base.add(local.scale(PRESS_DEPTH * k)));
  }

  private updatePresses(dt: number) {
    for (const [n, p] of this.presses) {
      if (p.t < 0) continue;
      p.t += dt;
      if (p.t >= PRESS_SECONDS) p.t = -1;
      this.applyPress(n, p);
    }
  }

  private setHinge(n: Node, open: boolean, animate: boolean) {
    if (n.name === "Door") this.doorBacking?.setEnabled(!open);
    const tn = n as AbstractMesh;
    let h = this.hinges.get(n);
    if (!h) {
      const ex = extrasOf(n) ?? {};
      // Blender axis -> glTF local axis (x -> x, y -> -z, z -> y); the loader's root handles handedness
      // (y: the root's z mirror flips the rotation sense, so Blender -y maps to glTF +z - checked on the bin lid)
      const axis = { x: new Vector3(1, 0, 0), y: new Vector3(0, 0, 1), z: new Vector3(0, 1, 0) }[
        String(ex["hinge_axis"] ?? "x") as "x" | "y" | "z"] ?? new Vector3(1, 0, 0);
      h = { base: (tn.rotationQuaternion ?? Quaternion.Identity()).clone(), axis, angle: 0, target: 0,
            openAngle: (Number(ex["open_deg"] ?? -90) * Math.PI) / 180 };
      this.hinges.set(n, h);
    }
    h.target = open ? h.openAngle : 0;
    if (!animate) h.angle = h.target;
    this.applyHinge(tn, h);
  }

  private applyHinge(tn: AbstractMesh, h: Hinge) {
    tn.rotationQuaternion = h.base.multiply(Quaternion.RotationAxis(h.axis, h.angle));
  }

  private updateHinges(dt: number) {
    for (const [n, h] of this.hinges) {
      if (h.angle === h.target) continue;
      const step = (Math.PI / HINGE_SECONDS) * dt;
      h.angle = Math.abs(h.target - h.angle) <= step ? h.target : h.angle + Math.sign(h.target - h.angle) * step;
      this.applyHinge(n as AbstractMesh, h);
    }
  }

  /**
   * Sets a water surface to fill level t (0 = empty/hidden, 1 = full). The node carries a level
   * table from Blender (level_z / level_rx / level_ry), so the surface follows the basin wall.
   * t > 1: the surface keeps the last table entry and rises (t - 1) metres above it (room flood).
   */
  setLevel(name: string, t: number) {
    for (const n of this.scene.getNodes()) {
      if (n.name !== name) continue;
      const l = this.levels.get(n);
      if (l && n.name === "Floor_Water" && t < l.target - 0.01) {
        this.water?.ripple("room", this.eyePos.x + Math.sin(this.yaw) * 0.3, this.eyePos.z + Math.cos(this.yaw) * 0.3, "bail", 1.4);
      }
      if (l) l.target = t;
      else this.levels.set(n, { current: t, target: t });
      this.applyLevel(n as AbstractMesh, this.levels.get(n)!.current);
    }
  }

  private applyLevel(m: AbstractMesh, t: number) {
    const ex = extrasOf(m) ?? {};
    const zs = ex["level_z"] as number[] | undefined;
    if (!zs?.length) return;
    m.setEnabled(t > 0.001);
    const lerpTable = (key: string) => {
      const table = ex[key] as number[];
      const f = Math.max(0, Math.min(1, t)) * (table.length - 1);
      const i = Math.min(table.length - 2, Math.floor(f));
      return table.length === 1 ? table[0] : lerp(table[i], table[i + 1], f - i);
    };
    // glTF local space: Blender z -> y, Blender y -> z
    m.position.y = lerpTable("level_z") + Math.max(0, t - 1);
    m.scaling.x = lerpTable("level_rx");
    m.scaling.z = lerpTable("level_ry");
  }

  /** Door handle pushed down (and sprung back) about its rose: turn in the parent's space through the pivot. */
  private pressHandle(v: VisualDto, byName: (name: string) => Node[]) {
    const nodes = v.handle!.flatMap(byName).filter((n): n is TransformNode => n instanceof TransformNode);
    if (!nodes.length) return;
    const pivotNode = (v.handle_pivot ? byName(v.handle_pivot)[0] : nodes[0]) as TransformNode | undefined;
    const parent = nodes[0].parent as TransformNode | null;
    const pw = parent ? parent.computeWorldMatrix(true) : Matrix.Identity();
    const inv = pw.clone().invert();
    const aw = this.blenderToWorld(v.handle_axis ?? [1, 0, 0]).subtract(this.blenderToWorld([0, 0, 0]));
    let axis = Vector3.TransformNormal(aw, inv).normalize();
    // a press that is still running: start from its rest pose, not the pushed one
    const rest = (n: TransformNode) => {
      const h = this.handles.find((m) => m.node === n);
      return { pos: h?.basePos ?? n.position.clone(),
               rot: h?.baseRot ?? n.rotationQuaternion?.clone() ?? Quaternion.FromEulerVector(n.rotation) };
    };
    const pivot = pivotNode ? rest(pivotNode).pos.clone() : rest(nodes[0]).pos.clone();
    // down = the lever's free end (its origin sits off the axis) drops in world space
    const lever = nodes.map((n) => rest(n).pos).find((p) => Vector3.Distance(p, pivot) > 0.005);
    if (lever) {
      const tryTurn = (a: Vector3) => {
        const off = lever.subtract(pivot);
        const turned = pivot.add(off.applyRotationQuaternion(Quaternion.RotationAxis(a, 0.3)));
        return Vector3.TransformCoordinates(turned, pw).y;
      };
      if (tryTurn(axis) > tryTurn(axis.negate())) axis = axis.negate();
    }
    for (const n of nodes) {
      const r = rest(n);
      this.handles = this.handles.filter((m) => m.node !== n);
      this.handles.push({ node: n, basePos: r.pos, baseRot: r.rot, pivot, axis, deg: v.handle_deg ?? 38,
                          tries: Math.max(1, v.handle_tries ?? 1), t: 0 });
    }
  }

  private updateHandles(dt: number) {
    const one = HANDLE_DOWN + HANDLE_HOLD + HANDLE_UP;
    for (const h of this.handles) {
      h.t += dt;
      const i = Math.floor(h.t / (one + HANDLE_GAP));
      const t = h.t - i * (one + HANDLE_GAP);
      let k = 0;
      if (i < h.tries && t < one) {
        if (t < HANDLE_DOWN) k = 1 - Math.pow(1 - t / HANDLE_DOWN, 3);
        else if (t < HANDLE_DOWN + HANDLE_HOLD) {
          // against the stop: a small tug while held
          k = 1 - 0.06 * Math.sin((Math.PI * (t - HANDLE_DOWN)) / HANDLE_HOLD);
        } else {
          // spring back with a slight overshoot
          const u = (t - HANDLE_DOWN - HANDLE_HOLD) / HANDLE_UP;
          k = Math.cos(u * Math.PI * 1.5) * Math.exp(-3.2 * u);
          if (u > 0.98) k = 0;
        }
      }
      const q = Quaternion.RotationAxis(h.axis, (k * h.deg * Math.PI) / 180);
      h.node.position.copyFrom(h.pivot.add(h.basePos.subtract(h.pivot).applyRotationQuaternion(q)));
      h.node.rotationQuaternion = q.multiply(h.baseRot);
    }
    const total = (n: HandleMotion) => n.tries * (one + HANDLE_GAP);
    for (const h of this.handles) if (h.t >= total(h)) { h.node.position.copyFrom(h.basePos); h.node.rotationQuaternion = h.baseRot.clone(); }
    this.handles = this.handles.filter((h) => h.t < total(h));
  }

  /** Plunger and the like: ripped up (then gone) or a short jerk. Local y = up in glTF space. */
  private updateMotions(dt: number) {
    const lift = (t: number) => {
      const k = Math.min(1, Math.max(0, (t - PLUNGE_PUSHES) / PLUNGE_LIFT));
      return PLUNGE_LIFT_HEIGHT * (1 - Math.pow(1 - k, 3));
    };
    for (const m of this.motions) {
      const t0 = m.t;
      m.t += dt;
      let dy = 0;
      if (m.kind === "yank") {
        dy = YANK_HEIGHT * (1 - Math.pow(1 - Math.min(1, m.t / YANK_SECONDS), 3));
      } else if (m.kind === "tug") {
        dy = m.t < TUG_SECONDS ? m.scale * TUG_HEIGHT * Math.sin((Math.PI * m.t) / TUG_SECONDS) : 0;
      } else if (m.kind === "flash" || m.kind === "rattle") {
        const d = m.dur ?? FLASH_SECONDS;
        let k: number;
        if (m.kind === "flash") {
          // slide in (ease out), work (small pokes along the same line), slide back out (ease in)
          const out = d - FLASH_SLIDE;
          const working = m.t >= FLASH_SLIDE && m.t < out;
          k = m.t < FLASH_SLIDE ? Math.pow(1 - m.t / FLASH_SLIDE, 3)
            : working ? (m.turn ? 0 : 0.12 * Math.pow(Math.sin((Math.PI * (m.t - FLASH_SLIDE)) / 0.45), 2))
            : Math.pow(Math.min(1, (m.t - out) / FLASH_SLIDE), 3);
          if (m.turn && m.axis && m.baseRot) {
            // turning in the slot: twist, ease back, twist again (a screwdriver hand)
            const a = (m.turnFrom ?? 0) + (working ? m.turn * Math.pow(Math.sin((Math.PI * (m.t - FLASH_SLIDE)) / 0.7), 2) : 0);
            m.node.rotationQuaternion = Quaternion.RotationAxis(m.axis, a).multiply(m.baseRot);
            if (m.t >= d) m.node.rotationQuaternion = m.baseRot.clone();
          }
        } else {
          k = Math.sin(m.t * 2 * Math.PI * 9) * Math.exp(-6 * m.t / d);
        }
        m.node.position.copyFrom(m.base.add(m.move!.scale(k)));
        if (m.t >= d) { if (m.kind === "flash") m.node.setEnabled(false); m.node.position.copyFrom(m.base); }
        continue;
      } else if (m.kind === "plunge") {
        // quick push down, slower suck back up; then out of the bowl
        dy = m.t < PLUNGE_PUSHES ? -PLUNGE_DEPTH * Math.pow(Math.sin((Math.PI * (m.t % PLUNGE_STROKE)) / PLUNGE_STROKE), 2)
          : lift(m.t);
      } else {
        dy = lift(m.t);
      }
      m.node.position.set(m.base.x, m.base.y + dy, m.base.z);
      if (m.kind === "plunge") {
        try { this.plungeFx(m, t0, dy); } catch (err) { this.reportOnce("plungeFx", err); }
      }
      if (m.kind !== "tug" && m.t >= MOTION_SECONDS[m.kind]) { m.node.setEnabled(false); m.node.position.copyFrom(m.base); }
    }
    this.motions = this.motions.filter((m) => m.t < (m.dur ?? MOTION_SECONDS[m.kind]));
  }

  callDotnet(method: string, ...args: unknown[]) {
    return this.dotnet?.invokeMethodAsync(method, ...args);
  }

  /** Debug: water effects and the toilet surface (screenshot tools). */
  get waterFx() { return this.water; }
  debugToilet() { return this.toiletInfo(); }

  /** Toilet water surface for the water effects (null before the room is loaded). */
  private toiletInfo(): ToiletInfo | null {
    const m = this.scene.getMeshByName("Toilet_Water");
    if (!m) return null;
    const bb = m.getBoundingInfo().boundingBox;
    const c = bb.centerWorld;
    const bowl = this.scene.getMeshByName("Toilet_Bowl")?.getBoundingInfo().boundingBox;
    const drain = this.scene.getMeshByName("Toilet_DrainHole")?.getBoundingInfo().boundingBox.centerWorld.clone() ?? null;
    // murk: how far the water colour has drifted from clean (brush slop) - 0 clear .. 1 opaque brown
    const tint = this.tints.get(m);
    const now = this.baseColor(m);
    const murk = tint && now ? Math.min(1, Math.sqrt((now.r - tint.original.r) ** 2 + (now.g - tint.original.g) ** 2
                                                     + (now.b - tint.original.b) ** 2) / 0.35) : 0;
    return { murk, colour: murk > 0 && now ? now.clone() : null, centre: c.clone(), radii: [Math.max(0.02, bb.extendSizeWorld.x), Math.max(0.02, bb.extendSizeWorld.z)],
             waterY: c.y, visible: m.isEnabled(), drain,
             bottomY: bowl ? bowl.minimumWorld.y : c.y - 0.25, rimY: bowl ? bowl.maximumWorld.y : c.y + 0.04 };
  }

  /**
   * Plunger / brush in the bowl: the water swells with every push, squirts out round the cup, ripples run
   * to the rim; pulling the plunger out ends with a big plop. The brush only splashes a little and swirls.
   */
  private plungeFx(m: Motion, t0: number, dy: number) {
    const w = this.water;
    const ti = this.toiletInfo();
    if (!w || !ti?.visible) return;
    const brush = /Brush/i.test(m.node.name);
    const t1 = m.t;
    const at = m.node.getAbsolutePosition();
    const origin = new Vector3(brush ? ti.centre.x : at.x, ti.waterY, brush ? ti.centre.z : at.z);
    const color = (m.node.getScene().getMeshByName("Toilet_Water")?.material as PBRMaterial | null)?.albedoColor;
    const crossed = (ts: number) => t0 < ts && t1 >= ts;
    w.setLift("toilet", t1 < PLUNGE_PUSHES ? Math.max(0, -dy) * (brush ? 0.15 : 0.6) : 0);
    for (let i = 0; i < PLUNGE_STROKES; i++) {
      const ts = (i + 0.35) * PLUNGE_STROKE;          // the push is fastest here
      if (!crossed(ts)) continue;
      if (brush) {
        w.splash(origin, 10 + 4 * i, 0.05, [0.4, 1.0], [0.1, 0.45], color, [0.002, 0.004]);
        for (let k = 0; k < 3; k++) {
          const a = t1 * 5 + (k * 2 * Math.PI) / 3;
          w.ripple("toilet", origin.x + Math.cos(a) * 0.05, origin.z + Math.sin(a) * 0.05, "stir");
        }
      } else {
        // every push a bit wilder: a crown squirting out round the cup, plus a few far fliers
        w.splash(origin, 55 + 30 * i, 0.075, [0.9 + 0.35 * i, 2.0 + 0.6 * i], [0.25, 0.8 + 0.25 * i], color,
                 [0.003, 0.0075]);
        w.splash(origin, 6 + 4 * i, 0.07, [1.6, 2.6 + 0.4 * i], [0.9, 1.5 + 0.3 * i], color, [0.003, 0.006]);
        w.ripple("toilet", origin.x, origin.z, "plunge", 1.2 + 0.4 * i);
        // it splashes up into the face: drops all over the screen, more with every push
        wet.screenSplash(0.35 + 0.2 * i, this.toiletTint());
      }
    }
    const out = PLUNGE_PUSHES + 0.06;                 // the cup comes free
    if (crossed(out)) {
      if (brush) {
        w.splash(origin, 14, 0.02, [0.0, 0.35], [0.0, 0.15], color, [0.002, 0.0045]);
        w.ripple("toilet", origin.x, origin.z, "stir", 1.5);
      } else {
        // the cup comes free with a slurp: a column shoots up, a ring slops over the rim
        w.splash(origin, 110, 0.025, [1.6, 3.6], [0.05, 0.55], color, [0.0035, 0.009]);
        w.splash(origin, 50, 0.08, [0.6, 1.4], [0.6, 1.3], color, [0.003, 0.007]);
        w.ripple("toilet", origin.x, origin.z, "plop", 1.6);
      }
    }
    if (crossed(out + 0.25) && !brush) w.ripple("toilet", origin.x, origin.z, "plop", 0.8);
  }

  /** One damped lurch backwards (no shaking): fast out, slow back. Returns the extra pitch/roll. */
  private updateStagger(dt: number): { pitch: number; roll: number } {
    this.staggerOffset.setAll(0);
    if (this.staggerT < 0) return { pitch: 0, roll: 0 };
    this.staggerT += dt;
    const t = this.staggerT;
    const k = t < STAGGER_RISE ? Math.sin((Math.PI / 2) * (t / STAGGER_RISE))
      : 1 - easeInOut(Math.min(1, (t - STAGGER_RISE) / STAGGER_FALL));
    if (t >= STAGGER_RISE + STAGGER_FALL) this.staggerT = -1;
    const a = k * this.staggerStrength;
    const back = new Vector3(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    this.staggerOffset.copyFrom(back.scale(STAGGER_BACK * a)).addInPlaceFromFloats(0, -STAGGER_DOWN * a, 0);
    return { pitch: -STAGGER_PITCH * a, roll: STAGGER_ROLL * a };
  }

  /** Base colour of a mesh's own material copy: blends to rgb; an empty rgb restores the original. */
  /**
   * Behind the loading screen: prepares the tint materials (first tint clones a material) and renders every
   * hidden mesh for a few frames, so all shader variants (main pass, mirror with clip plane, ...) compile now.
   * Otherwise the first fire, soot or shard compiles mid-game: black/garbled frames for ~0.3 s.
   */
  async warmup(tintTargets: string[]) {
    for (const name of tintTargets) {
      const nodes = name.endsWith("*")
        ? this.scene.getNodes().filter((n) => n.name.startsWith(name.slice(0, -1)))
        : this.scene.getNodes().filter((n) => n.name === name);
      for (const n of nodes) if (n instanceof AbstractMesh) this.prepareTint(n);
    }
    const switched: Node[] = [];
    for (const m of this.scene.meshes) {
      if (m.isEnabled() || !m.material || m.getTotalVertices() === 0) continue;
      for (let n: Node | null = m; n; n = n.parent) {
        if (!n.isEnabled(false)) { n.setEnabled(true); switched.push(n); }
      }
    }
    await this.scene.whenReadyAsync();
    await new Promise<void>((resolve) => {
      let frames = 0;
      const obs = this.scene.onAfterRenderObservable.add(() => {
        if (++frames < 4) return;
        this.scene.onAfterRenderObservable.remove(obs);
        resolve();
      });
    });
    for (const n of switched) n.setEnabled(false);
  }

  /** Gives the mesh its own material copy to tint (once). */
  private prepareTint(m: AbstractMesh) {
    let tint = this.tints.get(m);
    if (tint || !m.material) return tint;
    m.material = m.material.clone(m.material.name + "_tint");
    const c = this.baseColor(m);
    if (!c) return undefined;
    const a = m.material!.alpha;
    tint = { original: c.clone(), from: c.clone(), to: c.clone(), t: 1,
             alpha0: a, alphaFrom: a, alphaTo: a };
    this.tints.set(m, tint);
    return tint;
  }

  private setTint(m: AbstractMesh, rgb: number[], animate: boolean) {
    const tint = this.prepareTint(m);
    if (!tint) return;
    tint.from = this.baseColor(m)?.clone() ?? tint.original.clone();
    tint.to = rgb.length >= 3 ? new Color3(rgb[0], rgb[1], rgb[2]) : tint.original.clone();
    // optional 4th value: opacity (murky water lets less of the bowl through)
    tint.alphaFrom = m.material!.alpha;
    tint.alphaTo = rgb.length >= 4 ? rgb[3] : tint.alpha0;
    tint.t = animate ? 0 : 1;
    this.applyTint(m, tint);
  }

  private baseColor(m: AbstractMesh): Color3 | null {
    const mat = m.material;
    if (mat instanceof PBRMaterial) return mat.albedoColor;
    if (mat instanceof StandardMaterial) return mat.diffuseColor;
    return null;
  }

  private applyTint(m: AbstractMesh, tint: { from: Color3; to: Color3; t: number; alphaFrom: number; alphaTo: number }) {
    const c = this.baseColor(m);
    const k = easeInOut(tint.t);
    if (c) Color3.LerpToRef(tint.from, tint.to, k, c);
    if (m.material) m.material.alpha = tint.alphaFrom + (tint.alphaTo - tint.alphaFrom) * k;
  }

  private updateTints(dt: number) {
    for (const [m, tint] of this.tints) {
      if (tint.t >= 1) continue;
      tint.t = Math.min(1, tint.t + dt / TINT_SECONDS);
      this.applyTint(m, tint);
    }
  }

  private updateLevels(dt: number) {
    for (const [n, l] of this.levels) {
      if (Math.abs(l.target - l.current) < 1e-4) continue;
      l.current += (l.target - l.current) * Math.min(1, dt * LEVEL_FOLLOW);
      this.applyLevel(n as AbstractMesh, l.current);
    }
  }

  eyeHeight(): number {
    return this.eyePos.y;
  }

  /** Closes the action menu highlight. */
  clearSelection() {
    this.selected = null;
    this.refreshHighlight();
  }

  // --- materials ------------------------------------------------------------

  private setupMaterials() {
    const s = this.scene;

    // Walls: one tile column (u repeats every 0.2 m). The texture is 128 x 2048 px = 0.2 x 3.2 m
    // (power of two, otherwise Babylon resizes it), v = height / 3.2. Canvas top = v 1, so the
    // six tile rows (0..1.2 m) are drawn at the bottom of the canvas, paint above.
    const WALL_TEX_H = 2048;
    const wallDraw = (rough: boolean) => (ctx: CanvasRenderingContext2D) => {
      const px = 128;
      const tileTop = WALL_TEX_H - 6 * px;
      ctx.fillStyle = rough ? "rgb(0,200,0)" : WALL_PAINT;          // G = roughness, B = metallic
      ctx.fillRect(0, 0, px, tileTop);
      if (!rough) speckle(ctx, 0, 0, px, tileTop, 6);
      for (let r = 0; r < 6; r++) {
        drawTile(ctx, 0, tileTop + r * px, px, rough ? "rgb(0,55,0)" : WALL_TILE, rough ? "rgb(0,210,0)" : WALL_GROUT,
                 WALL_GROUT_PX, rough ? 0 : 5);
      }
    };
    const wallMat = new PBRMaterial("M_Wall_Tiles_RT", s);
    wallMat.albedoTexture = canvasTexture(s, "T_Wall", 128, WALL_TEX_H, wallDraw(false), true);
    wallMat.metallicTexture = canvasTexture(s, "T_Wall_RM", 128, WALL_TEX_H, wallDraw(true), true);
    wallMat.useRoughnessFromMetallicTextureGreen = true;
    wallMat.useMetallnessFromMetallicTextureBlue = true;
    wallMat.metallic = 1;
    wallMat.roughness = 1;

    const singleTile = (tile: string, grout: string, px: number, groutPx: number, rough: boolean) =>
      (ctx: CanvasRenderingContext2D) =>
        drawTile(ctx, 0, 0, px, rough ? "rgb(0,70,0)" : tile, rough ? "rgb(0,215,0)" : grout, groutPx, rough ? 0 : 7);

    const floorMat = new PBRMaterial("M_Floor_Tiles_RT", s);
    floorMat.albedoTexture = canvasTexture(s, "T_Floor", 256, 256,
                                           singleTile(FLOOR_TILE, FLOOR_GROUT, 256, FLOOR_GROUT_PX, false));
    floorMat.metallicTexture = canvasTexture(s, "T_Floor_RM", 256, 256, singleTile("", "", 256, FLOOR_GROUT_PX, true));
    floorMat.useRoughnessFromMetallicTextureGreen = true;
    floorMat.useMetallnessFromMetallicTextureBlue = true;
    floorMat.metallic = 1;
    floorMat.roughness = 1;

    const shelfMat = new PBRMaterial("M_Shelf_Tiles_RT", s);
    shelfMat.albedoTexture = canvasTexture(s, "T_Shelf", 128, 128,
                                           singleTile(WALL_TILE, WALL_GROUT, 128, WALL_GROUT_PX, false));
    shelfMat.metallic = 0;
    shelfMat.roughness = 0.3;

    for (const m of s.meshes) {
      if (!(m instanceof Mesh)) continue;
      const n = m.name;
      if (n === "Floor") {
        setWorldUVs(m, (p) => [p.x / 0.3, p.z / 0.3]);
        m.material = floorMat;
      } else if (n.startsWith("Wall_") || n === "PreWall") {
        setWorldUVs(m, (p, nr) => {
          const ax = Math.abs(nr.x), az = Math.abs(nr.z);
          const u = ax >= az ? p.z / 0.2 : p.x / 0.2;
          return [u, p.y / 3.2];
        });
        m.material = wallMat;
      } else if (n === "PreWall_Shelf") {
        setWorldUVs(m, (p, nr) => {
          const ax = Math.abs(nr.x), ay = Math.abs(nr.y), az = Math.abs(nr.z);
          if (ay >= ax && ay >= az) return [p.x / 0.2, p.z / 0.2];
          return ax >= az ? [p.z / 0.2, p.y / 0.2] : [p.x / 0.2, p.y / 0.2];
        });
        m.material = shelfMat;
      }
      m.receiveShadows = true;
    }
    // soot / scorch decals are drawn first among the transparent meshes: sorted by distance alone, the soot
    // inside the bin came after the flames and laid its dark streaks over the fire
    for (const m of s.meshes) if (/Soot|Scorch/.test(m.name)) m.alphaIndex = 0;

    const lamp = s.getMeshByName("Lamp_Panel");
    if (lamp?.material instanceof PBRMaterial) {
      this.lampMaterial = lamp.material;
      this.lampEmissive = lamp.material.emissiveIntensity;
      const crack = s.getMaterialByName("M_LampCrack");
      if (crack instanceof PBRMaterial) this.lampCrackMaterial = crack;
      for (const m of s.materials) {
        if (m.name.startsWith("M_MedusaLed") && m instanceof PBRMaterial) this.medusaLeds.push({ mat: m, base: m.emissiveIntensity || 1 });
      }
      const t = extrasOf(lamp)?.["motion_sensor_timeout"];
      if (typeof t === "number") this.motionTimeout = t;
    }
  }

  // --- lights ---------------------------------------------------------------

  /** A flat quad from four Blender-space corners (unpickable). */
  private quad(name: string, corners: number[][], mat: StandardMaterial, uvs = [0, 0, 1, 0, 1, 1, 0, 1]) {
    const m = new Mesh(name, this.scene);
    const vd = new VertexData();
    vd.positions = corners.flatMap((c) => { const w = this.blenderToWorld(c); return [w.x, w.y, w.z]; });
    vd.indices = [0, 1, 2, 0, 2, 3];
    vd.uvs = uvs;
    const normals: number[] = [];
    VertexData.ComputeNormals(vd.positions, vd.indices, normals);
    vd.normals = normals;
    vd.applyToMesh(m);
    m.material = mat;
    m.isPickable = false;
    return m;
  }

  /** Warm light on the floor in front of the gap under the door: bright at the gap, fanning out and fading
   *  into the room. Door opening y 0.33-1.07; the fan reaches 0.75 m in. */
  private makeDoorGapLight() {
    const s = this.scene;
    const W = 128, H = 128, depth = 0.75, y0 = 0.0, y1 = 1.3, gapA = 0.33, gapB = 1.07;
    const tex = new DynamicTexture("T_DoorGapLight", { width: W, height: H }, s, false);
    const ctx = tex.getContext() as CanvasRenderingContext2D;
    const img = ctx.createImageData(W, H);
    const smooth = (e0: number, e1: number, x: number) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
    for (let j = 0; j < H; j++) {
      const d = (j / (H - 1)) * depth;                       // distance from the door into the room
      for (let i = 0; i < W; i++) {
        const y = y0 + (i / (W - 1)) * (y1 - y0);
        // the fan widens with distance; soft edges
        const spread = 0.03 + d * 0.45;
        const inside = Math.min(smooth(gapA - spread, gapA + 0.04, y), smooth(gapB + spread, gapB - 0.04, y));
        const v = Math.exp(-d / 0.16) * inside * (0.35 + 0.65 * smooth(0, 0.03, d + 0.01));
        const k = (j * W + i) * 4;
        img.data[k] = 255 * v; img.data[k + 1] = 214 * v; img.data[k + 2] = 160 * v; img.data[k + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    tex.update();
    tex.wrapU = tex.wrapV = Texture.CLAMP_ADDRESSMODE;
    const m = new StandardMaterial("M_DoorGapLight", s);
    m.disableLighting = true;
    m.diffuseColor = Color3.Black();
    m.specularColor = Color3.Black();
    m.emissiveTexture = tex;
    tex.level = CORRIDOR_POOL_LEVEL;
    m.alpha = 0.999;                       // blended pass ...
    m.alphaMode = Constants.ALPHA_ADD;     // ... adding light onto the floor
    m.disableDepthWrite = true;
    m.backFaceCulling = false;             // winding depends on the Blender->world mirror
    m.fogEnabled = false;                  // light, not a surface: the smoke must not tint it
    // u along y (across the door), v from the door into the room - canvas row 0 is v = 1 (invertY)
    this.quad("DoorGap_Light", [[0.001, y0, 0.0015], [0.001, y1, 0.0015], [depth, y1, 0.0015], [depth, y0, 0.0015]], m,
              [0, 1, 1, 1, 1, 0, 0, 0]);
    return m;
  }

  private setupLights() {
    const s = this.scene;
    // glTF lights exported from Blender are replaced by tuned Babylon lights
    // (the shared fire light is ours, created in init before the load - it must survive)
    for (const l of [...s.lights]) if (l.name !== "L_Fire") l.dispose();

    const isCeilingLevel = (m: AbstractMesh) =>
      m.name.startsWith("Ceiling") || m.name.startsWith("Vent") || m.name === "Lamp_Panel";
    const isStructure = (m: AbstractMesh) =>
      m.name.startsWith("Wall_") || m.name === "Floor" || m.name === "__root__" || isCeilingLevel(m);

    // Ceiling fluorescent panel: emits downward only -> wide spot (Lambert-like falloff).
    // A spot also allows PCF shadows; point-light cube shadows only get coarse Poisson filtering.
    this.ceilingLight = new SpotLight("L_Ceiling", this.blenderToWorld([0.65, 0.5, 2.37]), new Vector3(0, -1, 0),
                                      2.6, 1, s);
    this.ceilingLight.diffuse = CEILING_LIGHT_COLOR;
    this.ceilingLight.specular = CEILING_LIGHT_COLOR;
    this.ceilingLight.intensity = CEILING_LIGHT_INTENSITY;
    // the burnt bin contents sit deep in the bin, facing the lamp: lit by it, black paper/char read
    // mid-grey from standing height next to the sooty inner wall (lit at a grazing angle). The bin
    // shades its floor anyway - only the fill light and a little env reach them.
    this.ceilingLight.excludedMeshes.push(...this.burntMeshes);
    this.ceilingLight.radius = 0.25;
    this.ceilingBase.copyFrom(this.ceilingLight.position);
    this.ceilingLight.shadowMinZ = 0.05;
    this.ceilingLight.shadowMaxZ = 3;
    this.ceilingLight.excludedMeshes = s.meshes.filter(isCeilingLevel);
    const sg = new ShadowGenerator(2048, this.ceilingLight);
    sg.usePercentageCloserFiltering = true;
    sg.filteringQuality = ShadowGenerator.QUALITY_HIGH;
    sg.bias = 0.002;
    sg.normalBias = 0.04;    // grazing light on vertical faces (flush buttons, door, bin) -> acne stripes below this
    sg.darkness = 0.15;
    // Flat parts that can stand vertical (door, flush plate, opened lids) self-shadow in stripes under
    // grazing light and cast no visible shadow anyway, so they only receive. Water is transparent.
    for (const m of s.meshes) {
      if (isStructure(m) || /^(Door|Flush)|Water/.test(m.name) || extrasOf(m)?.["hinge_axis"]) continue;
      // bricks behind the fallen plaster sit inside the wall: as casters they striped the wall face (acne)
      if (/^PlasterFall_(Bricks|Mortar)/.test(m.name)) continue;
      // small parts flat on the wall: the large normal bias (receiver pushed 4 cm off the wall) smears their
      // shadow into a long dark streak below them; a real shadow that close would be a thin line anyway
      if (/^(Socket|PaperHolder)/.test(m.name) && !/RodFloor|Fallen/.test(m.name)) continue;
      sg.addShadowCaster(m, false);
    }

    // Corridor light: no real light. A low point light behind the door leaked through its coarse shadow map
    // as a long light spear along the floor and the wall. Instead: a soft warm fan of light on the floor in
    // front of the gap under the door (additive, unlit), fading with the corridor level.
    this.corridorPool = this.makeDoorGapLight();
    // the corridor floor also showed through the narrow gaps beside and above the leaf: a black backing
    // behind the frame closes them; only the gap under the door stays open (hidden when the door opens)
    this.doorBacking = this.quad("DoorGap_Backing", [[-0.05, 0.3, 0.03], [-0.05, 1.1, 0.03], [-0.05, 1.1, 2.02], [-0.05, 0.3, 2.02]],
                                 (() => { const m = new StandardMaterial("M_DoorGapBacking", s); m.disableLighting = true;
                                          m.emissiveColor = Color3.Black(); m.diffuseColor = Color3.Black();
                                          m.specularColor = Color3.Black(); m.backFaceCulling = false; return m; })());

    // Lit corridor floor behind the door - what you see through the gap
    const c0 = this.blenderToWorld([-2.0, -0.6, 0.001]);
    // reaches to the inner wall face (x = 0) so it covers the room floor under the door leaf
    const c1 = this.blenderToWorld([-0.002, 2.0, 0.001]);
    const corridorFloor = MeshBuilder.CreateGround("Corridor_Floor",
      { width: Math.abs(c1.x - c0.x), height: Math.abs(c1.z - c0.z) }, s);
    corridorFloor.position.set((c0.x + c1.x) / 2, c0.y, (c0.z + c1.z) / 2);
    const cm = new StandardMaterial("M_CorridorFloor", s);
    cm.disableLighting = true;
    cm.emissiveColor = CORRIDOR_FLOOR_COLOR.clone();
    this.corridorFloorMat = cm;
    corridorFloor.material = cm;
    corridorFloor.isPickable = false;

    // Weak fill, stands in for bounce light together with the reflection probe
    this.fillLight = new HemisphericLight("L_Fill", new Vector3(0, 1, 0), s);
    this.fillLight.diffuse = new Color3(0.9, 0.93, 0.95);
    this.fillLight.groundColor = new Color3(0.55, 0.56, 0.56);
    this.fillLight.specular = Color3.Black();
    this.fillLight.intensity = FILL_INTENSITY;
  }


  setLight(on: boolean, byTimer = false) {
    if (on) this.lastActivity = performance.now() / 1000;   // otherwise the sensor switches it off again at once
    if (on === this.lightOn) return;
    this.lightOn = on;
    this.offByTimer = !on && byTimer;
    void this.dotnet?.invokeMethodAsync("OnLightChanged", on, byTimer);
  }

  setMotionSensor(enabled: boolean) {
    this.motionSensor = enabled;
    this.activity();
  }

  /** The game has started (Start pressed): from now on the motion sensor counts idle time. */
  armMotionSensor() {
    this.sensorArmed = true;
    this.activity();
  }

  private activity() {
    this.lastActivity = performance.now() / 1000;
    this.watchReturn = null;   // the player looks around on their own: no automatic look back
    if (!this.lightOn && this.offByTimer) this.setLight(true);
  }

  // Steady light, no flicker (user feedback: flicker is tiring). On/off only via motion sensor or toggle.
  private lightLevel(): number {
    return this.lightOn && this.powerOn ? this.lamp.level : 0;
  }

  // --- mirror & reflections -------------------------------------------------

  private setupMirror() {
    const s = this.scene;
    const mirror = s.getMeshByName("Mirror");
    if (!mirror) return;
    // Reflective face sits at Blender x = 1.292 and faces west (-x). Babylon expects the plane
    // normal to point away from the reflective side.
    const p0 = this.blenderToWorld([1.292, 0.425, 1.38]);
    const p1 = this.blenderToWorld([1.0, 0.425, 1.38]);
    const intoRoom = p1.subtract(p0).normalize();
    // Full canvas resolution + MSAA: the mirror is a separate render target, so the main
    // pipeline's anti-aliasing does not reach it (thin door gap / frame edges stair-stepped).
    const rt = new MirrorTexture("RT_Mirror", { ratio: 1 }, s, true);
    rt.samples = 4;
    rt.mirrorPlane = Plane.FromPositionAndNormal(p0, intoRoom.scale(-1));
    // a predicate, not a fixed list: meshes made later (the fires) are reflected too
    rt.renderListPredicate = (m) => !m.name.startsWith("Mirror") && m.name !== "__root__";
    rt.level = 0.92;
    // the fire quads face the camera: for the mirror pass they turn to the reflected camera, then back
    const plane = rt.mirrorPlane;
    rt.onBeforeRenderObservable.add(() => {
      const eye = this.camera.globalPosition;
      const d = plane.signedDistanceTo(eye);
      this.fires?.orient(eye.subtract(plane.normal.scale(2 * d)));
      this.fires?.soft(false);   // the depth map is the main camera's: no soft smoke edge in the mirror
    });
    rt.onAfterRenderObservable.add(() => { this.fires?.orient(this.camera.globalPosition); this.fires?.soft(true); });

    const mat = new StandardMaterial("M_Mirror_RT", s);
    mat.diffuseColor = new Color3(0.02, 0.02, 0.02);
    mat.specularColor = new Color3(0.2, 0.2, 0.2);
    mat.reflectionTexture = rt;
    mirror.material = mat;
  }

  private resolveEnvReady: () => void = () => {};
  /** Resolves once the captured environment is applied and all shaders are recompiled. */
  private readonly envReady = new Promise<void>((resolve) => (this.resolveEnvReady = resolve));

  private setupReflections() {
    const s = this.scene;
    s.environmentIntensity = ENV_INTENSITY;
    // Capture only once all shaders are compiled (a first-frame capture is black), and use it as
    // environment only afterwards - otherwise the probe samples itself (framebuffer feedback loop).
    // Also wait a few frames so the shadow maps exist - otherwise the capture is fully in shadow
    // and chrome reflects a black room.
    s.executeWhenReady(() => {
      let frames = 0;
      const wait = s.onAfterRenderObservable.add(() => {
        if (++frames < 10) return;
        s.onAfterRenderObservable.remove(wait);
        this.captureEnvironment();
      });
    });
  }

  private captureEnvironment() {
    const s = this.scene;
    {
      // useFloat + linearSpace: the capture holds linear HDR values. Without linearSpace it is
      // flagged as gamma and decoded a second time (0.2 -> 0.03): chrome turned black.
      const probe = new ReflectionProbe("Probe_Room", 512, s, true, true, true);
      probe.position = this.blenderToWorld([0.65, 0.5, 1.4]);
      for (const m of s.meshes) if (!m.name.startsWith("Mirror") && m.name !== "__root__") probe.renderList!.push(m);
      probe.refreshRate = RenderTargetTexture.REFRESHRATE_RENDER_ONCE;
      // A probe only renders when something references it - force one capture explicitly.
      const rt = probe.cubeTexture;
      s.customRenderTargets.push(rt);
      const obs = rt.onAfterRenderObservable.add((face) => {
        if (face !== 5) return;
        rt.onAfterRenderObservable.remove(obs);
        // not while the scene iterates its render targets
        s.onAfterRenderObservable.addOnce(() => {
          s.customRenderTargets.splice(s.customRenderTargets.indexOf(rt), 1);
          s.environmentTexture = rt;
          // The probe is not prefiltered: without this, rough surfaces (rubber, paint) mirror the
          // room as sharply as chrome.
          for (const mat of s.materials) {
            if (mat instanceof PBRMaterial) {
              mat.realTimeFiltering = true;
              mat.realTimeFilteringQuality = Constants.TEXTURE_FILTERING_QUALITY_MEDIUM;
              // Polished metal only shows what it reflects; the probe sits mid-room and sees a
              // rather dim room, so chrome reads as gunmetal. Boost its reflections and widen the
              // highlight slightly so it reads as bright silver.
              // brushed holder metal: lying on the floor it faces the over-bright lamp panel in the probe
              // and blew out into a white blob - duller and a weaker reflection
              if (mat.name.startsWith("M_HolderMetal")) {
                mat.roughness = Math.max(mat.roughness ?? 0, 0.5);
                mat.environmentIntensity = 0.45;
              }
              if (mat.name.startsWith("M_Chrome")) {
                if (mat.metallic !== null && mat.metallic > 0.5) {
                  mat.environmentIntensity = CHROME_ENV_BOOST;
                  mat.roughness = Math.max(mat.roughness ?? 0, 0.12);
                }
              }
            }
          }
          // Switching materials to the new environment recompiles every PBR shader; until that is
          // done Babylon skips those meshes (black room). Report readiness only afterwards.
          s.executeWhenReady(() => this.resolveEnvReady());
        });
      });
    }
  }

  // --- post -----------------------------------------------------------------

  private setupPostProcessing() {
    const s = this.scene;
    const ssao = new SSAO2RenderingPipeline("ssao", s, { ssaoRatio: 0.5, blurRatio: 1 }, [this.camera]);
    ssao.radius = 0.35;
    ssao.totalStrength = 1.1;
    ssao.samples = 16;
    ssao.maxZ = 10;
    ssao.expensiveBlur = true;

    const p = new DefaultRenderingPipeline("post", true, s, [this.camera]);
    p.samples = 4;
    p.fxaaEnabled = true;
    p.imageProcessingEnabled = true;
    p.imageProcessing.toneMappingEnabled = true;
    p.imageProcessing.toneMappingType = ImageProcessingConfiguration.TONEMAPPING_ACES;
    p.imageProcessing.exposure = 0.95;
    p.imageProcessing.contrast = 1.5;
    // static (screen-space, not animated) +-1/255 noise: the dark smooth gradients (fog, smoke, firelight on
    // the tiles) otherwise show 8-bit steps - with contrast 1.5 as visible bands creeping up the wall
    p.imageProcessing.ditheringEnabled = true;
    p.imageProcessing.ditheringIntensity = 1.5 / 255;
    p.imageProcessing.vignetteEnabled = true;
    p.imageProcessing.vignetteWeight = 5.5;   // strong, soft: dark edges, tunnel view
    p.imageProcessing.vignetteColor = new Color4(0, 0, 0, 0);
    p.bloomEnabled = true;
    p.bloomThreshold = 0.85;
    p.bloomWeight = 0.25;
    p.bloomKernel = 48;
    // No animated grain - it reads as flicker
    p.grainEnabled = false;
  }

  // --- input ----------------------------------------------------------------

  private setupInput() {
    const s = this.scene;
    let last = { x: 0, y: 0 };
    s.onPointerObservable.add((pi) => {
      const e = pi.event as PointerEvent;
      switch (pi.type) {
        case PointerEventTypes.POINTERDOWN:
          this.activity();
          this.pointerDown = { x: e.clientX, y: e.clientY, button: e.button };
          last = { x: e.clientX, y: e.clientY };
          this.dragging = false;
          break;
        case PointerEventTypes.POINTERMOVE:
          this.activity();
          if (this.pointerDown) {
            if (!this.dragging &&
                Math.hypot(e.clientX - this.pointerDown.x, e.clientY - this.pointerDown.y) > DRAG_THRESHOLD_PX) {
              this.dragging = true;
              this.setHover(null);
            }
            // Right-drag always looks around; left/touch drag only with the free-look option
            if (this.dragging && (this.pointerDown.button === 2 || this.freeLook) && !this.tween) {
              this.yaw += (e.clientX - last.x) * LOOK_SPEED;
              this.pitch = Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, this.pitch + (e.clientY - last.y) * LOOK_SPEED));
            }
            last = { x: e.clientX, y: e.clientY };
          } else if (e.pointerType === "mouse") {
            // the hover label sits just above the pointer (CSS .hud-hover): no glancing up to the top edge
            const root = document.documentElement.style;
            root.setProperty("--hover-x", `${e.clientX}px`);
            root.setProperty("--hover-y", `${e.clientY}px`);
            this.setHover(this.interactableAt(s.pointerX, s.pointerY));
          }
          break;
        case PointerEventTypes.POINTERUP:
          if (this.pointerDown && !this.dragging && this.pointerDown.button === 0) this.pick(s.pointerX, s.pointerY);
          this.pointerDown = null;
          this.dragging = false;
          break;
      }
    });
  }

  /** hit (optional): receives the world point that was clicked on the returned object. */
  private interactableAt(x: number, y: number, hit?: { point: Vector3 | null }): Node | null {
    const usable = (m: AbstractMesh) => m.isPickable && m.isEnabled() && m.isVisible;
    // Water is clear: things lying in it can be reached through the surface. Only where nothing
    // interactable lies under it does the click go to the water itself (bailing).
    const under = this.scene.pick(x, y, (m) => usable(m) && !this.isWater(m));
    const below = this.interactableOf(under?.pickedMesh ?? null);
    if (below) {
      if (hit) hit.point = under?.pickedPoint ?? null;
      return below;
    }
    const top = this.scene.pick(x, y, usable);
    if (hit) hit.point = top?.pickedPoint ?? null;
    return this.interactableOf(top?.pickedMesh ?? null);
  }

  private isWater(m: AbstractMesh): boolean {
    return extrasOf(this.interactableOf(m))?.["interactable"] === "floor_water";
  }

  private refreshHighlight() {
    this.focusMeshes = [];
    this.focusColor.set(0, 0, 0);
    if (this.focusMask) {
      const i = this.scene.customRenderTargets.indexOf(this.focusMask);
      if (i >= 0) this.scene.customRenderTargets.splice(i, 1);
    }
    const n = this.selected ?? this.hovered;
    if (!n) return;
    // An object can consist of several parts (faucet body, lever, spout): highlight all of them
    const id = extrasOf(n)?.["interactable"];
    const roots = id ? this.scene.getNodes().filter((x) => extrasOf(x)?.["interactable"] === id) : [n];
    for (const r of roots) {
      if (!r.isEnabled()) continue;
      const meshes = r instanceof Mesh ? [r, ...r.getChildMeshes()] : (r as AbstractMesh).getChildMeshes?.() ?? [];
      for (const m of meshes) if (m instanceof Mesh && m.isEnabled() && m.isVisible) this.focusMeshes.push(m);
    }
    // running / standing water belongs to the object but is not the object (faucet stream, sink water):
    // only tinted when the object is nothing but water (the flood)
    // the same for soot / scorch decals (their quads would glow as rectangles around the object) and the door
    // frame (part of 'door' for clicks, but the glow then ran along the wall left, right and above)
    const solid = this.focusMeshes.filter((m) => !/Water|Soot|Scorch|^DoorFrame/.test(m.name));
    if (solid.length) this.focusMeshes = solid;
    if (!this.focusMeshes.length) return;
    const mask = this.ensureFocusPass();
    const list: AbstractMesh[] = [...this.focusMeshes];
    for (const [prefix, original] of Object.entries(FOCUS_FILL)) {
      if (!this.focusMeshes.some((m) => m.name.startsWith(prefix))) continue;
      const fill = this.focusFill(original);
      if (fill) list.push(fill);
    }
    for (const m of list) mask.setMaterialForRendering(m, this.focusMatOn!);
    // the room shell occludes (black): the flood runs on under the walls, the vent shaft above the ceiling -
    // those parts must not glow through. Objects are left out: one standing in front (paper in the bowl)
    // would get a glow rim of its own.
    // The flood is the exception: everything stands in it, so every opaque object occludes it.
    const focus = new Set<AbstractMesh>(list);
    const water = this.focusMeshes.every((m) => /Water/.test(m.name));
    const occludes = (m: AbstractMesh) => FOCUS_OCCLUDERS.test(m.name)
      || (water && m.renderingGroupId === 0 && !/Water/.test(m.name) && (!m.material || m.material.alpha >= 0.99));
    for (const m of this.scene.meshes) {
      if (focus.has(m) || !m.isEnabled() || !m.isVisible || !occludes(m)) continue;
      list.push(m);
      mask.setMaterialForRendering(m, this.focusMatOff!);
    }
    mask.renderList = list;
    this.scene.customRenderTargets.push(mask);
    this.focusTime = 0;   // a new focus starts at full glow
    FOCUS_GLOW.scaleToRef(1, this.focusColor);
  }

  /** Mask-only copy of a (hidden) original mesh, in its last pose. */
  private focusFill(name: string): Mesh | null {
    let fill = this.focusFills.get(name);
    if (!fill) {
      const src = this.scene.getMeshByName(name);
      if (!(src instanceof Mesh)) return null;
      fill = src.clone("FocusFill_" + name, null, true)!;
      for (const c of fill.getChildMeshes()) c.dispose();
      fill.parent = null;
      src.computeWorldMatrix(true).decompose(fill.scaling, undefined, fill.position);
      fill.rotationQuaternion = Quaternion.Identity();
      src.computeWorldMatrix(true).decompose(undefined, fill.rotationQuaternion, undefined);
      fill.layerMask = FOCUS_FILL_LAYER;
      fill.isPickable = false;
      fill.setEnabled(true);
      this.focusFills.set(name, fill);
    }
    return fill;
  }

  private ensureFocusPass(): RenderTargetTexture {
    if (this.focusMask) return this.focusMask;
    const s = this.scene;
    const flat = (name: string, c: Color3) => {
      const m = new StandardMaterial(name, s);
      m.disableLighting = true;
      m.emissiveColor = c;
      m.diffuseColor = Color3.Black();
      m.specularColor = Color3.Black();
      m.backFaceCulling = false;
      // no fog in the mask: with smoke haze the black occluders turned fog-coloured and the whole room glowed
      m.fogEnabled = false;
      return m;
    };
    this.focusMatOn = flat("M_FocusOn", Color3.White());
    this.focusMatOff = flat("M_FocusOff", Color3.Black());
    this.focusMatOff.backFaceCulling = true;   // walls seen from inside only
    const mask = new RenderTargetTexture("focusMask", { ratio: 1 }, s, false);
    mask.samples = 4;   // anti-aliased mask edge (WebGL2; WebGL1 falls back to 1)
    mask.activeCamera = this.camera;
    mask.clearColor = new Color4(0, 0, 0, 1);
    // only the focused object: an RTT also draws every particle system with a point emitter (fire smoke) -
    // the grey smoke filled the mask, the glow then added orange over the whole screen on every hover
    mask.renderParticles = false;
    mask.renderSprites = false;
    // the fill copies live on their own layer: visible to the mask pass only
    let layer = 0;
    mask.onBeforeRenderObservable.add(() => { layer = this.camera.layerMask; this.camera.layerMask = layer | FOCUS_FILL_LAYER; });
    mask.onAfterRenderObservable.add(() => { this.camera.layerMask = layer; });
    this.focusMask = mask;
    // appended after the rendering pipelines: added on top of the tone-mapped image (a clean orange)
    const pp = new PostProcess("focusGlow", "focusGlow", ["radius", "texel", "glowColor"], ["maskSampler"], 1, this.camera);
    pp.onApply = (e) => {
      e.setTexture("maskSampler", mask);
      const w = this.engine.getRenderWidth(), h = this.engine.getRenderHeight();
      e.setFloat2("texel", 1 / w, 1 / h);
      e.setFloat2("radius", FOCUS_RADIUS_PX / w * (h / 640), FOCUS_RADIUS_PX / h * (h / 640));
      e.setColor3("glowColor", this.focusColor);
    };
    return mask;
  }

  /** Slow breathing of the focus glow (sine, never off). */
  private updateFocusPulse(dt: number) {
    if (!this.focusMeshes.length) return;
    this.focusTime += dt;
    const k = FOCUS_PULSE_MIN + (1 - FOCUS_PULSE_MIN) * (0.5 + 0.5 * Math.cos((this.focusTime / FOCUS_PULSE_SECONDS) * 2 * Math.PI));
    FOCUS_GLOW.scaleToRef(k, this.focusColor);
  }

  private setHover(n: Node | null) {
    if (n === this.hovered) return;
    this.hovered = n;
    this.hoverPoint = null;
    this.refreshHighlight();
    this.canvas.style.cursor = n ? "pointer" : this.freeLook ? "grab" : "default";
    const ex = extrasOf(n);
    void this.dotnet?.invokeMethodAsync("OnHover", n ? String(ex?.["interactable"] ?? n.name) : null);
  }

  private pick(x: number, y: number) {
    const hit = { point: null as Vector3 | null };
    const n = this.interactableAt(x, y, hit);
    this.pickNode(n, hit.point);
  }

  /** Keyboard: highlight the next/previous object in view (left to right); Enter then opens its menu. */
  cycleTarget(dir: number) {
    this.activity();
    const vp = this.camera.viewport;
    const transform = this.scene.getTransformMatrix();
    const eye = this.camera.globalPosition;
    const forward = this.camera.getDirection(Vector3.Forward());
    const found = new Map<string, { node: Node; x: number; point?: Vector3 }>();
    // Water is one big surface: its middle is mostly out of view or under something. Find it with
    // rays through a screen grid instead; the hit nearest to the screen centre stands for it.
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;   // scene.pick takes CSS pixels
    let bestWater: { node: Node; x: number; point: Vector3; d: number } | null = null;
    for (let gy = 0; gy < 7; gy++) {
      for (let gx = 0; gx < 9; gx++) {
        const sx = (0.06 + 0.88 * gx / 8), sy = (0.06 + 0.88 * gy / 6);
        const hit = this.scene.pick(sx * w, sy * h, (m) => m.isPickable && m.isEnabled() && m.isVisible);
        if (!hit?.pickedMesh || !hit.pickedPoint || !this.isWater(hit.pickedMesh)) continue;
        const d = Math.hypot(sx - 0.5, sy - 0.5);
        if (!bestWater || d < bestWater.d) {
          bestWater = { node: this.interactableOf(hit.pickedMesh)!, x: sx, point: hit.pickedPoint.clone(), d };
        }
      }
    }
    if (bestWater) found.set("floor_water", { node: bestWater.node, x: bestWater.x, point: bestWater.point });
    for (const m of this.scene.meshes) {
      if (!m.isEnabled() || !m.isVisible || !m.isPickable) continue;
      const owner = this.interactableOf(m);
      const id = owner && String(extrasOf(owner)?.["interactable"]);
      if (!owner || !id || found.has(id)) continue;
      const c = m.getBoundingInfo().boundingBox.centerWorld;
      if (Vector3.Dot(c.subtract(eye), forward) <= 0.05) continue;       // behind the eye
      const p = Vector3.Project(c, Matrix.Identity(), transform, vp);  // x, y in 0..1 (z is not needed)
      if (p.x < 0.03 || p.x > 0.97 || p.y < 0.03 || p.y > 0.97) continue;
      // visible = nothing else in front of it
      const d = c.subtract(eye);
      const hit = this.scene.pickWithRay(new Ray(eye, d.normalizeToNew(), d.length() + 0.01),
        (x) => x.isPickable && x.isEnabled() && x.isVisible && (this.isWater(x) ? id === "floor_water" : true));
      if (hit?.pickedMesh && this.interactableOf(hit.pickedMesh) !== owner &&
          String(extrasOf(this.interactableOf(hit.pickedMesh))?.["interactable"]) !== id) continue;
      found.set(id, { node: owner, x: p.x });
    }
    const list = [...found.values()].sort((a, b) => a.x - b.x);
    if (list.length === 0) { this.setHover(null); return; }
    const curId = this.hovered && extrasOf(this.hovered)?.["interactable"];
    const i = list.findIndex((e) => extrasOf(e.node)?.["interactable"] === curId);
    const next = i < 0 ? (dir > 0 ? 0 : list.length - 1) : (i + dir + list.length) % list.length;
    this.setHover(list[next].node);
    this.hoverPoint = list[next].point ?? null;
  }

  /** Debug: interactable id under the keyboard / pointer highlight. */
  hoveredId(): string | null {
    return this.hovered ? String(extrasOf(this.hovered)?.["interactable"] ?? this.hovered.name) : null;
  }

  /** Keyboard: open the menu of the highlighted object. */
  pickHovered() {
    if (this.hovered) this.pickNode(this.hovered, this.hoverPoint);
  }

  private interactableOf(m: Node | null): Node | null {
    let n: Node | null = m;
    while (n && n !== this.root) {
      if (extrasOf(n)?.["interactable"]) return n;
      n = n.parent;
    }
    return null;
  }

  /** Debug: tap an object by its interactable name. */
  pickInteractable(id: string) {
    this.pickNode(this.scene.getNodes().find((n) => n.isEnabled() && extrasOf(n)?.["interactable"] === id) ?? null);
  }

  /** at: the clicked world point (pointer picks only), so the water reacts where it was touched. */
  private pickNode(n: Node | null, at: Vector3 | null = null) {
    this.selected = n;
    this.refreshHighlight();
    if (!n) {
      void this.dotnet?.invokeMethodAsync("OnPickedNothing");
      return;
    }
    const ex = extrasOf(n) ?? {};
    try { this.reachFx(n, at); } catch (err) { this.reportOnce("reachFx", err); }
    const props: Record<string, string> = {};
    for (const [k, v] of Object.entries(ex)) props[k] = Array.isArray(v) ? v.join(", ") : String(v);
    const dto: PickDto = { node: n.name, interactable: String(ex["interactable"]), props };
    void this.dotnet?.invokeMethodAsync("OnPicked", dto);
  }

  /** Reaching into the flood for something lying in it (or into the water itself): rings and a few drops. */
  private reachFx(n: Node, at: Vector3 | null = null) {
    const w = this.water;
    if (!w) return;
    const meshes = n instanceof AbstractMesh ? [n, ...n.getChildMeshes()] : (n as TransformNode).getChildMeshes?.() ?? [];
    if (!meshes.length) return;
    let p: Vector3;
    if (this.isWater(meshes[0])) {
      // the water itself: where it was clicked, else (keyboard) in front of the feet
      p = at?.clone() ?? new Vector3(this.eyePos.x + Math.sin(this.yaw) * 0.35, 0, this.eyePos.z + Math.cos(this.yaw) * 0.35);
    } else {
      // a thing in the water: is its underside wet; rings where the hand goes in (click point, else its middle)
      const bbs = meshes.map((m) => m.getBoundingInfo().boundingBox);
      p = new Vector3(at?.x ?? bbs.reduce((a, b) => a + b.centerWorld.x, 0) / bbs.length,
                      Math.min(...bbs.map((b) => b.minimumWorld.y)),
                      at?.z ?? bbs.reduce((a, b) => a + b.centerWorld.z, 0) / bbs.length);
    }
    // something in the bowl while the flood is still below the rim: the bowl water answers, not the flood
    const ti = this.toiletInfo();
    if (!this.isWater(meshes[0]) && ti && w.inSeparateBowl(p.x, p.z, ti)) {
      if (p.y > ti.waterY) return;
      w.ripple("toilet", p.x, p.z, "reach", 1.0);
      audio.sfx("water_touch", 0.6);
      wet.setWet(0.9, this.toiletTint());
      w.splash(new Vector3(p.x, ti.waterY, p.z), 6, 0.03, [0.25, 0.6], [0.05, 0.25], this.waterColour("Toilet_Water"),
               [0.002, 0.0035]);
      return;
    }
    const y = w.roomWaterAt(p.x, p.z, 0.015);
    if (y === null || (!this.isWater(meshes[0]) && p.y > y)) return;
    w.ripple("room", p.x, p.z, "reach", 1.3);
    audio.sfx("water_touch");
    const dirty = this.waterColour("Floor_Water");
    wet.setWet(0.9, dirty ? [dirty.r, dirty.g, dirty.b] : null);
    w.splash(new Vector3(p.x, y, p.z), 8, 0.05, [0.25, 0.7], [0.05, 0.3], dirty, [0.002, 0.004]);
  }

  /** Current colour of a water surface (the floor flood is murky; the bowl may be tinted). */
  private waterColour(mesh: string): Color3 | undefined {
    const m = this.scene.getMeshByName(mesh);
    return m ? this.baseColor(m)?.clone() : undefined;
  }

  /** Colour of the toilet water if it is tinted (dirty), else null (clear). */
  private toiletTint(): number[] | null {
    const m = this.scene.getMeshByName("Toilet_Water");
    const t = m ? this.tints.get(m) : undefined;
    if (!t || t.to.equals(t.original)) return null;
    return [t.to.r, t.to.g, t.to.b];
  }

  get firesFx() { return this.fires; }

  /** Slow pendulum (e.g. the lamp's guts hanging on their cables): two crossed swings, smooth, no jitter. */
  private updateSways(dt: number) {
    for (const [n, s] of this.sways) {
      s.t += dt;
      const w = (2 * Math.PI) / s.period;
      const qa = Quaternion.RotationAxis(Vector3.Right(), s.amp * Math.sin(w * s.t));
      const qb = Quaternion.RotationAxis(Vector3.Forward(), s.amp * 0.6 * Math.sin(w * 0.73 * s.t + 1.1));
      n.rotationQuaternion = s.base.multiply(qa).multiply(qb);
    }
  }

  /** One burst of sparks (short circuit); underwater: a few bluish flashes that do not fly. */
  private sparkBurst(spec: number[]) {
    const [x, y, z, count = 60, under = 0] = spec;
    const ps = new ParticleSystem("Sparks", Math.max(10, count), this.scene);
    ps.particleTexture = this.sparkTexture();
    ps.emitter = this.blenderToWorld([x, y, z]);
    ps.minEmitBox = ps.maxEmitBox = Vector3.Zero();
    ps.createSphereEmitter(0.01, 1);
    if (under) {
      ps.addColorGradient(0, new Color4(0.7, 0.85, 1, 1));
      ps.addColorGradient(1, new Color4(0.2, 0.4, 1, 0));
      ps.minEmitPower = 0.02; ps.maxEmitPower = 0.08;
      ps.minLifeTime = 0.08; ps.maxLifeTime = 0.25;
      ps.minSize = 0.01; ps.maxSize = 0.03;
      ps.gravity = Vector3.Zero();
    } else {
      ps.addColorGradient(0, new Color4(1, 0.95, 0.75, 1));
      ps.addColorGradient(0.5, new Color4(1, 0.62, 0.2, 1));
      ps.addColorGradient(1, new Color4(0.8, 0.25, 0.05, 0));
      ps.minEmitPower = 0.6; ps.maxEmitPower = 1.8;
      ps.minLifeTime = 0.25; ps.maxLifeTime = 0.8;
      ps.minSize = 0.003; ps.maxSize = 0.008;
      ps.gravity = new Vector3(0, -9.81, 0);
    }
    ps.blendMode = ParticleSystem.BLENDMODE_ADD;
    ps.manualEmitCount = count;
    ps.targetStopDuration = 1.2;
    ps.disposeOnStop = true;
    ps.start();
  }

  private sparkTex: DynamicTexture | null = null;
  private sparkTexture() {
    if (this.sparkTex) return this.sparkTex;
    const t = new DynamicTexture("T_Spark", { width: 32, height: 32 }, this.scene, false);
    const ctx = t.getContext();
    const g = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
    g.addColorStop(0, "rgba(255,255,255,1)");
    g.addColorStop(0.35, "rgba(255,255,255,0.6)");
    g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 32, 32);
    t.hasAlpha = true;
    t.update();
    this.sparkTex = t;
    return t;
  }

  /** Frame cap: on 90/120/144 Hz displays requestAnimationFrame fires that often - twice the GPU work,
   *  heat and battery for no visible gain here. Whole engine frames are skipped (Babylon's frame requester
   *  hook), so delta time, particles and animations stay correct. A frame may come up to 3 ms early: on
   *  144 Hz (6.9 ms ticks) a strict 16.7 ms gap would only hit every third tick (48 fps). */
  private capFrameRate(fps: number) {
    const frame = 1000 / fps;
    let target = 0, handle = 0;
    this.engine.customAnimationFrameRequester = {
      requestAnimationFrame: (cb: FrameRequestCallback) => {
        const tick = (now: number) => {
          if (now + 3 < target) { handle = requestAnimationFrame(tick); return; }
          target = Math.max(target + frame, now - frame);   // fell far behind: do not race to catch up
          cb(now);
        };
        handle = requestAnimationFrame(tick);
        return handle;
      },
      cancelAnimationFrame: () => cancelAnimationFrame(handle),
    };
  }

  /** Debug (?fps in the URL): frame rate, frame time, render size, depth pass on/off - for checks on phones. */
  private fpsOverlay() {
    const el = document.createElement("div");
    el.style.cssText = "position:fixed;left:6px;top:6px;z-index:99999;padding:3px 6px;font:12px/1.3 monospace;"
      + "color:#fff;background:rgba(0,0,0,.6);border-radius:4px;pointer-events:none;white-space:pre";
    document.body.appendChild(el);
    let frames = 0, sum = 0, worst = 0, t0 = performance.now();
    this.scene.onAfterRenderObservable.add(() => {
      const dt = this.engine.getDeltaTime();
      frames++; sum += dt; worst = Math.max(worst, dt);
      const now = performance.now();
      if (now - t0 < 500) return;
      const e = this.engine;
      el.textContent = `${(frames * 1000 / (now - t0)).toFixed(0)} fps  ${(sum / frames).toFixed(1)} ms (max ${worst.toFixed(0)})\n`
        + `${e.getRenderWidth()}x${e.getRenderHeight()} @${(1 / e.getHardwareScalingLevel()).toFixed(2)}  `
        + `depth ${this.depthRenderer?.enabled ? "on" : "off"}`;
      frames = 0; sum = 0; worst = 0; t0 = now;
    });
  }

  // --- per frame ------------------------------------------------------------

  /** Fires and their smoke haze: exp2 fog over the whole room, tinted by whatever light there is. */
  private updateFires(dt: number) {
    if (!this.fires) return;
    const light = this.lightLevel();
    this.fires.update(dt, light);
    if (this.depthRenderer) this.depthRenderer.enabled = this.fires.active;
    const h = this.fires.haze;
    const s = this.scene;
    // fog is on from the start (set in init: switching it on later recompiles every material); 0 = clear air
    // full haze: a veil, the far wall keeps its texture (thicker fog flattens every surface into one colour)
    s.fogDensity = 0.22 * h;
    // smoke is dark: only faintly lit by the room light and the flames - a bright fog colour washes the room out
    const g = this.fires.glow();
    const base = 0.015 + 0.16 * light;
    s.fogColor = new Color3(base + 0.06 * g, base * 0.97 + 0.03 * g, base * 0.94 + 0.01 * g);
  }

  private update(dt: number) {
    const now = performance.now() / 1000;
    // a failing effect must never freeze the camera
    for (const [name, step] of [["hinges", () => this.updateHinges(dt)], ["levels", () => this.updateLevels(dt)],
                                 ["tints", () => this.updateTints(dt)], ["focus", () => this.updateFocusPulse(dt)],
                                 ["motions", () => this.updateMotions(dt)], ["presses", () => this.updatePresses(dt)],
                                 ["handles", () => this.updateHandles(dt)], ["fires", () => this.updateFires(dt)], ["sways", () => this.updateSways(dt)],
                                 ["water", () => this.water?.update(dt, this.eyePos, this.yaw, this.toiletInfo())],
                                 ["stream", () => { this.stream?.update(dt); this.overflow?.update(dt); }]] as const) {
      try { step(); } catch (err) { this.reportOnce(name, err); }
    }
    if (this.watchReturn && !this.tween && now >= this.watchReturnAt) {
      const r = this.watchReturn;
      this.watchReturn = null;
      const pos = this.restPos();
      this.tween = { fromPos: pos.clone(), toPos: pos.clone(), fromYaw: this.yaw, toYaw: r.yaw,
                     fromPitch: this.pitch, toPitch: r.pitch, t: 0, seconds: TURN_SECONDS };
    }

    if (this.tween) {
      const tw = this.tween;
      tw.t = Math.min(1, tw.t + dt / (tw.seconds ?? TRANSITION_SECONDS));
      const k = easeInOut(tw.t);
      Vector3.LerpToRef(tw.fromPos, tw.toPos, k, this.eyePos);
      this.yaw = lerpAngle(tw.fromYaw, tw.toYaw, k);
      this.pitch = lerp(tw.fromPitch, tw.toPitch, k);
      if (tw.t >= 1) this.tween = null;
    }
    let st = { pitch: 0, roll: 0 };
    try {
      st = this.updateStagger(dt);
    } catch (err) {
      this.staggerT = -1;
      this.staggerOffset.setAll(0);
      this.reportOnce("stagger", err);
    }
    this.camera.position.copyFrom(this.eyePos).addInPlace(this.staggerOffset);
    this.camera.rotation.set(this.pitch + st.pitch, this.yaw, st.roll);

    if (this.sensorArmed && this.motionSensor && this.lightOn && now - this.lastActivity > this.motionTimeout) {
      this.setLight(false, true);
    }

    // a hit switches the lamp at once (one quick step, ~0.1 s) - no slow fade, no flicker
    this.lamp.level += (this.lamp.target - this.lamp.level) * Math.min(1, dt * 30);
    // steady fade, no flicker (user feedback)
    this.corridor.level += (this.corridor.target - this.corridor.level) * Math.min(1, dt * 2.5);
    if (this.corridorPool?.emissiveTexture) this.corridorPool.emissiveTexture.level = CORRIDOR_POOL_LEVEL * this.corridor.level;
    this.corridorFloorMat.emissiveColor = CORRIDOR_FLOOR_COLOR.scale(this.corridor.level);
    const level = this.lightLevel();
    const damaged = this.lamp.target < 1;
    this.ceilingLight.intensity = CEILING_LIGHT_INTENSITY * level;
    // a damaged lamp: the fill light drops much more -> hard, creepy contrast; light only from one end
    this.fillLight.intensity = FILL_INTENSITY * level * (damaged ? level : 1);
    this.ceilingLight.diffuse = damaged ? CEILING_LIGHT_COLOR.multiply(this.lamp.color) : CEILING_LIGHT_COLOR;
    this.ceilingLight.specular = this.ceilingLight.diffuse;   // highlights on shards/chrome in the lamp's colour
    this.ceilingLight.position.copyFrom(this.ceilingBase).addInPlaceFromFloats(this.lamp.shift, -this.lamp.drop, 0);
    // the guts' LED sticks: lit with the lamp, dark without power (steady, no flicker)
    const ledOn = this.lamp.target > 0 ? Math.min(1, level / this.lamp.target) : 0;
    for (const l of this.medusaLeds) l.mat.emissiveIntensity = l.base * ledOn;
    this.scene.environmentIntensity = ENV_INTENSITY * level + 0.005;
    if (this.lampMaterial) {
      if (damaged) {
        // the panel itself must look as green as the light it throws: the pale light colour would burn out
        // to white at full emission, so push its saturation (3x away from white) and keep the glow lower
        const c = this.lamp.color;
        const sat = new Color3(1 + (c.r - 1) * 3, 1 + (c.g - 1) * 3, 1 + (c.b - 1) * 3).clampToRef(0, 1, new Color3());
        this.lampMaterial.emissiveColor = sat;
        this.lampMaterial.albedoColor = sat;
        this.lampMaterial.emissiveIntensity = Math.min(this.lampEmissive, 0.9) * Math.max(level, 0.02) / Math.max(this.lamp.target, 0.05) * 0.6;
      } else {
        this.lampMaterial.emissiveIntensity = this.lampEmissive * (this.powerOn ? Math.max(level, 0.02) : 0);
      }
      // reflections see the over-bright panel: a pale tint would still read white -> the saturated colour
      const lc = this.lamp.color;
      this.tintReflections(damaged
        ? new Color3(1 + (lc.r - 1) * 3, 1 + (lc.g - 1) * 3, 1 + (lc.b - 1) * 3).clampToRef(0, 1, new Color3())
        : null);
      // cracks in the diffuser: a dimmed copy of the panel's glow (light still comes through)
      if (this.lampCrackMaterial) {
        this.lampCrackMaterial.emissiveColor = this.lampMaterial.emissiveColor;
        this.lampCrackMaterial.emissiveIntensity = this.lampMaterial.emissiveIntensity * LAMP_CRACK_GLOW;
      }
    }
  }

  /**
   * Broken sink with the tap running: the remaining basin (edit 023: broken along a line just behind the
   * drain) cannot hold the water - it pours over the break edge next to the drain and falls to the floor.
   */
  private makeOverflow(faucet: Mesh): FaucetStream | null {
    const broken = this.scene.getMeshByName("Sink_Broken");
    if (!broken) return null;
    // Blender (1.12, 0.47) lies on the basin floor just inside the break; the sheet starts just beyond it
    const wasOn = broken.isEnabled();
    broken.setEnabled(true);
    broken.computeWorldMatrix(true);
    const edge = this.blenderToWorld([1.12, 0.47, 1.0]);
    const hit = this.scene.pickWithRay(new Ray(edge, new Vector3(0, -1, 0), 0.5), (m) => m === broken);
    broken.setEnabled(wasOn);
    const lipY = hit?.hit && hit.pickedPoint ? hit.pickedPoint.y : this.blenderToWorld([0, 0, 0.72]).y;
    const top = this.blenderToWorld([1.12, 0.488, 0]);
    top.y = lipY;
    const mesh = new Mesh("Sink_Overflow", this.scene);
    mesh.material = faucet.material;
    mesh.isPickable = false;
    mesh.setEnabled(false);
    return new FaucetStream(this.scene, mesh, this.water!, (n) => this.waterColour(n), {
      top, radius: 0.0055, spread: [1.3, 0.9],
      active: () => faucet.isEnabled() && broken.isEnabled(),
    });
  }

  private reflectionTint = "";
  /** The environment probe was captured in white light: tint all reflections with the lamp colour so
   *  shards and metal match a green room. null = white. Real-time mirrors are left alone. */
  private tintReflections(c: Color3 | null) {
    const key = c ? c.toHexString() : "";
    if (key === this.reflectionTint) return;
    this.reflectionTint = key;
    for (const m of this.scene.materials) {
      if (m instanceof PBRMaterial && !(m.reflectionTexture instanceof MirrorTexture)) {
        m.reflectionColor = c ? c.clone() : Color3.White();
      }
    }
  }

  get viewpointName() {
    return this.currentViewpoint;
  }

  /** Debug access (dev tools / screenshot script). */
  get babylonScene() {
    return this.scene;
  }

  /** Debug: free camera placement in Blender coordinates. */
  lookFrom(pos: number[], target: number[]) {
    const p = this.blenderToWorld(pos);
    const { yaw, pitch } = yawPitchTo(p, this.blenderToWorld(target));
    this.tween = null;
    this.eyePos.copyFrom(p);
    this.yaw = yaw;
    this.pitch = pitch;
  }

  dispose() {
    window.removeEventListener("resize", this.onResize);
    window.removeEventListener("keydown", this.onKey);
    this.engine.dispose();
  }
}

// ---------------------------------------------------------------------------
// Module API for Blazor (IJSObjectReference)
// ---------------------------------------------------------------------------

let viewer: ToiletViewer | null = null;

export async function init(canvas: HTMLCanvasElement, dotnet: DotNetRef | null, glbUrl: string): Promise<ViewpointDto[]> {
  viewer?.dispose();
  viewer = new ToiletViewer(canvas, dotnet);
  const vps = await viewer.load(glbUrl);
  // Debug / screenshot hook
  (window as unknown as { __toilet: unknown }).__toilet = {
    ready: true,
    goTo: (n: string) => viewer?.goTo(n, true),
    setLight: (on: boolean) => viewer?.setLight(on),
    viewpoints: vps.map((v) => v.name),
    scene: viewer.babylonScene,
    lookFrom: (pos: number[], target: number[]) => viewer?.lookFrom(pos, target),
    pick: (id: string) => viewer?.pickInteractable(id),
    applyVisual: (v: VisualDto, animate = true) => viewer?.applyVisual(v, animate),
    setLevel: (name: string, t: number) => viewer?.setLevel(name, t),
    walkTo: (n: string) => viewer?.goTo(n),
    audio: () => audio.audioState(),
    wet: (v = 1, c: number[] | null = null) => wet.setWet(v, c),
    splash: (v = 1, c: number[] | null = null) => wet.screenSplash(v, c),
    // test tools: calls a [JSInvokable] of the page (DebugSetup / DebugState exist in debug builds only)
    dotnet: (method: string, ...args: unknown[]) => viewer?.callDotnet(method, ...args),
    turn: (dir: number) => viewer?.turn(dir),
    water: () => viewer?.waterFx,
    fires: () => viewer?.firesFx,
    cycle: (dir: number) => viewer?.cycleTarget(dir),
    hovered: () => viewer?.hoveredId(),
    toilet: () => viewer?.debugToilet(),
    engine: () => viewer?.babylonScene.getEngine(),
  };
  return vps;
}

export function warmup(tintTargets: string[]) {
  return viewer?.warmup(tintTargets);
}

export function goTo(name: string) {
  viewer?.goTo(name);
}

export function setLight(on: boolean) {
  viewer?.setLight(on);
}

export function turn(dir: number) {
  viewer?.turn(dir);
}

export function look(dir: number) {
  viewer?.look(dir);
}

export function recenter() {
  viewer?.recenter();
}

export function back(name: string) {
  viewer?.back(name);
}

export function setFreeLook(on: boolean) {
  viewer?.setFreeLook(on);
}

export function applyVisual(v: VisualDto, animate: boolean) {
  viewer?.applyVisual(v, animate);
}

/** Eye height of the player above the floor (Blender z, metres), without the momentary lurch. */
export const sfx = (key: string, gain = 1) => audio.sfx(key, gain);
export const ambient = (key: string, level: number, fade?: number) => audio.ambient(key, level, fade);
export const ambientAllOff = (fade?: number) => audio.ambientAllOff(fade);
export const setVolume = (bus: "ambient" | "sfx", value: number) => audio.setVolume(bus, value);
export const getVolumes = () => audio.getVolumes();
export const pause = (on: boolean) => audio.pause(on);

export function eyeHeight(): number {
  return viewer?.eyeHeight() ?? 1.6;
}

export function setLevel(name: string, t: number) {
  viewer?.setLevel(name, t);
}

export function cycleTarget(dir: number) {
  viewer?.cycleTarget(dir);
}

export function pickHovered() {
  viewer?.pickHovered();
}

export function clearSelection() {
  viewer?.clearSelection();
}

export function setMotionSensor(enabled: boolean) {
  viewer?.setMotionSensor(enabled);
}

export function armMotionSensor() {
  viewer?.armMotionSensor();
}

export function dispose() {
  viewer?.dispose();
  viewer = null;
}
