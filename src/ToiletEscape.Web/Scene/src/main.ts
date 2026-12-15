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
  DynamicTexture,
  Engine,
  HemisphericLight,
  HighlightLayer,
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
  VertexBuffer,
} from "@babylonjs/core";
import "@babylonjs/loaders/glTF";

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
  yank?: string[];   // nodes are ripped upwards, then hidden (instant: just hidden)
  tug?: string[];    // nodes jerk up a little and settle back (animated only)
  tug_scale?: number; // tug strength, 1 = default (e.g. 0.1: something stuck that barely gives)
  plunge?: string[]; // nodes are shown, pumped up and down, pulled out and hidden again (animated only)
  carry?: string[];  // nodes lifted out together with the plunge, then hidden
  lamp?: number[];   // damaged ceiling lamp: [level 0..1, r, g, b, shift_m] - dim, tinted, light from one end
  corridor?: number; // corridor light behind the door, 0..1 (fades; instant when not animated)
  tint?: Record<string, number[]>; // mesh name -> [r, g, b] base colour (fades); [] = back to the original
  stagger?: number;  // animated only: the player nearly falls over (strength, 1 = full)
  delay?: number;    // animated only: seconds before this visual starts (e.g. until something hits)
}

interface Motion {
  node: TransformNode;
  base: Vector3;
  kind: "yank" | "tug" | "plunge" | "carry";
  t: number;
  scale: number;
}

export interface PickDto {
  node: string;
  interactable: string;
  props: Record<string, string>;
}

// ---------------------------------------------------------------------------
// Tunables
// ---------------------------------------------------------------------------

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
const MOTION_SECONDS = { yank: YANK_SECONDS + YANK_HOLD, tug: TUG_SECONDS,
                         plunge: PLUNGE_PUSHES + PLUNGE_LIFT + PLUNGE_HOLD,
                         carry: PLUNGE_PUSHES + PLUNGE_LIFT + PLUNGE_HOLD } as const;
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
  Escape: "back", Backspace: "back",
  " ": "center",
  Enter: "enter",
  F9: "debug",
  "1": "1", "2": "2", "3": "3", "4": "4", "5": "5", "6": "6", "7": "7", "8": "8", "9": "9",
};
const TURN_PITCH_UP = (10 * Math.PI) / 180;
const TURN_PITCH_DOWN = (30 * Math.PI) / 180;
const TURN_LEVEL_PITCH = (20 * Math.PI) / 180; // slightly down: walls and fittings, not bare paint
const ENV_READY_TIMEOUT_MS = 30000;

const CEILING_LIGHT_INTENSITY = 5.5;
const CEILING_LIGHT_COLOR = new Color3(0.9, 0.96, 1.0);   // cool fluorescent
const FILL_INTENSITY = 0.25;
const ENV_INTENSITY = 0.8;
const CHROME_ENV_BOOST = 2.2; // per-material multiplier on top of ENV_INTENSITY
const CORRIDOR_LIGHT_INTENSITY = 3.0;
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
  private selected: Node | null = null;  // object whose action menu is open
  private hinges = new Map<Node, Hinge>();
  private levels = new Map<Node, { current: number; target: number }>();
  private tints = new Map<AbstractMesh, { original: Color3; from: Color3; to: Color3; t: number }>();
  private motions: Motion[] = [];
  private staggerT = -1;            // < 0: no stagger running
  private staggerStrength = 0;
  private staggerOffset = new Vector3();
  private eyePos = new Vector3(0.6, 1.6, 0.4);   // true eye position; the camera adds the stagger offset
  private watchReturn: { yaw: number; pitch: number } | null = null;
  private watchReturnAt = 0;
  private lastUserMove = -1;           // time of the last camera input by the player
  private freeLook = false;             // drag to look around (option); default: turn arrows
  private highlight: HighlightLayer;

  private ceilingLight!: SpotLight;
  private fillLight!: HemisphericLight;
  private lampMaterial: PBRMaterial | null = null;
  // damaged lamp: steady (no flicker - user feedback), faded in once
  private lamp = { level: 1, target: 1, color: new Color3(1, 1, 1), shift: 0 };
  private ceilingBase = new Vector3();
  private lampEmissive = 1;
  // corridor behind the door: light + glowing floor, seen through the gap; goes out when everyone has left
  private corridor = { level: 1, target: 1 };
  private corridorLight!: PointLight;
  private corridorFloorMat!: StandardMaterial;
  private lightOn = true;
  private offByTimer = false;
  private motionSensor = true;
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
    this.camera.inputs.clear();          // own drag-look, no walking
    this.camera.minZ = 0.01;
    this.camera.maxZ = 30;
    this.camera.fov = 0.85;

    this.highlight = new HighlightLayer("hover", this.scene, { isStroke: true, blurHorizontalSize: 0.6,
                                                                 blurVerticalSize: 0.6 });
    this.highlight.innerGlow = false;

    window.addEventListener("resize", this.onResize);
    canvas.addEventListener("contextmenu", (e) => e.preventDefault()); // right-drag = look around
    window.addEventListener("keydown", this.onKey);
  }

  async load(url: string): Promise<ViewpointDto[]> {
    // explicit extension: the URL may carry a cache-busting query string
    await AppendSceneAsync(url, this.scene, { pluginExtension: ".glb" });
    this.root = this.scene.getMeshByName("__root__");

    this.collectViewpoints();
    this.setupMaterials();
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
    this.engine.runRenderLoop(() => this.scene.render());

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
  watch(target: number[]) {
    // look back to where the player was looking before, once the event is over
    if (!this.watchReturn) {
      this.watchReturn = { yaw: this.tween ? this.tween.toYaw : this.yaw, pitch: this.tween ? this.tween.toPitch : this.pitch };
    }
    this.watchReturnAt = performance.now() / 1000 + WATCH_SECONDS + WATCH_HOLD;
    const pos = this.tween ? this.tween.toPos : this.restPos();
    const { yaw, pitch } = yawPitchTo(pos, this.blenderToWorld(target));
    this.tween = { fromPos: this.restPos(), toPos: pos.clone(), fromYaw: this.yaw, toYaw: yaw,
                   fromPitch: this.pitch, toPitch: Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, pitch)), t: 0,
                   seconds: WATCH_SECONDS };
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
    }
    if (animate && v.watch) this.watch(v.watch);
    if (animate && v.stagger) { this.staggerT = 0; this.staggerStrength = v.stagger; }
    for (const [names, kind] of [[v.yank, "yank"], [v.tug, "tug"], [v.plunge, "plunge"], [v.carry, "carry"]] as const) {
      for (const name of names ?? []) for (const n of byName(name)) {
        if (!(n instanceof TransformNode)) continue;
        if (!animate) { if (kind !== "tug") n.setEnabled(false); continue; }
        if (kind === "plunge") n.setEnabled(true);
        // restarting a running motion: keep its rest position, not the displaced one
        const base = this.motions.find((m) => m.node === n)?.base ?? n.position.clone();
        this.motions = this.motions.filter((m) => m.node !== n);
        if (kind === "carry") n.setEnabled(true);
        const scale = kind === "tug" && typeof v.tug_scale === "number" ? v.tug_scale : 1;
        this.motions.push({ node: n, base, kind, t: 0, scale });
      }
    }
    for (const name of v.play ?? []) {
      const g = this.scene.getAnimationGroupByName(name);
      if (!g) continue;
      g.stop();
      if (animate) g.start(false, 1, g.from, g.to);
      else { g.start(false, 1, g.to, g.to); }
    }
    if (this.selected && !this.selected.isEnabled()) this.selected = null;
    this.refreshHighlight();
  }

  private setHinge(n: Node, open: boolean, animate: boolean) {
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

  /** Plunger and the like: ripped up (then gone) or a short jerk. Local y = up in glTF space. */
  private updateMotions(dt: number) {
    const lift = (t: number) => {
      const k = Math.min(1, Math.max(0, (t - PLUNGE_PUSHES) / PLUNGE_LIFT));
      return PLUNGE_LIFT_HEIGHT * (1 - Math.pow(1 - k, 3));
    };
    for (const m of this.motions) {
      m.t += dt;
      let dy = 0;
      if (m.kind === "yank") {
        dy = YANK_HEIGHT * (1 - Math.pow(1 - Math.min(1, m.t / YANK_SECONDS), 3));
      } else if (m.kind === "tug") {
        dy = m.t < TUG_SECONDS ? m.scale * TUG_HEIGHT * Math.sin((Math.PI * m.t) / TUG_SECONDS) : 0;
      } else if (m.kind === "plunge") {
        // quick push down, slower suck back up; then out of the bowl
        dy = m.t < PLUNGE_PUSHES ? -PLUNGE_DEPTH * Math.pow(Math.sin((Math.PI * (m.t % PLUNGE_STROKE)) / PLUNGE_STROKE), 2)
          : lift(m.t);
      } else {
        dy = lift(m.t);
      }
      m.node.position.set(m.base.x, m.base.y + dy, m.base.z);
      if (m.kind !== "tug" && m.t >= MOTION_SECONDS[m.kind]) { m.node.setEnabled(false); m.node.position.copyFrom(m.base); }
    }
    this.motions = this.motions.filter((m) => m.t < MOTION_SECONDS[m.kind]);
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
  private setTint(m: AbstractMesh, rgb: number[], animate: boolean) {
    let tint = this.tints.get(m);
    if (!tint) {
      if (!m.material) return;
      m.material = m.material.clone(m.material.name + "_tint");
      const c = this.baseColor(m);
      if (!c) return;
      tint = { original: c.clone(), from: c.clone(), to: c.clone(), t: 1 };
      this.tints.set(m, tint);
    }
    tint.from = this.baseColor(m)?.clone() ?? tint.original.clone();
    tint.to = rgb.length >= 3 ? new Color3(rgb[0], rgb[1], rgb[2]) : tint.original.clone();
    tint.t = animate ? 0 : 1;
    this.applyTint(m, tint);
  }

  private baseColor(m: AbstractMesh): Color3 | null {
    const mat = m.material;
    if (mat instanceof PBRMaterial) return mat.albedoColor;
    if (mat instanceof StandardMaterial) return mat.diffuseColor;
    return null;
  }

  private applyTint(m: AbstractMesh, tint: { from: Color3; to: Color3; t: number }) {
    const c = this.baseColor(m);
    if (c) Color3.LerpToRef(tint.from, tint.to, easeInOut(tint.t), c);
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

    const lamp = s.getMeshByName("Lamp_Panel");
    if (lamp?.material instanceof PBRMaterial) {
      this.lampMaterial = lamp.material;
      this.lampEmissive = lamp.material.emissiveIntensity;
      const t = extrasOf(lamp)?.["motion_sensor_timeout"];
      if (typeof t === "number") this.motionTimeout = t;
    }
  }

  // --- lights ---------------------------------------------------------------

  private setupLights() {
    const s = this.scene;
    // glTF lights exported from Blender are replaced by tuned Babylon lights
    for (const l of [...s.lights]) l.dispose();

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
      sg.addShadowCaster(m, false);
    }

    // Corridor light behind the door: only leaks in through the floor gap
    // Placed low: stands in for light bouncing off the corridor floor, so the strip reaches into the room
    const corridor = new PointLight("L_Corridor", this.blenderToWorld([-0.6, 0.7, 0.04]), s);
    corridor.diffuse = new Color3(1.0, 0.86, 0.65);
    corridor.specular = new Color3(0.4, 0.35, 0.3);
    corridor.intensity = CORRIDOR_LIGHT_INTENSITY;
    this.corridorLight = corridor;
    const cg = new ShadowGenerator(512, corridor);
    cg.bias = 0.002;
    cg.darkness = 0;
    for (const m of s.meshes) {
      if (m.name.startsWith("Wall_West") || m.name.startsWith("Door")) cg.addShadowCaster(m, false);
    }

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

  private activity() {
    this.lastActivity = performance.now() / 1000;
    this.watchReturn = null;   // the player looks around on their own: no automatic look back
    if (!this.lightOn && this.offByTimer) this.setLight(true);
  }

  // Steady light, no flicker (user feedback: flicker is tiring). On/off only via motion sensor or toggle.
  private lightLevel(): number {
    return this.lightOn ? this.lamp.level : 0;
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
    rt.renderList = s.meshes.filter((m) => !m.name.startsWith("Mirror") && m.name !== "__root__");
    rt.level = 0.92;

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
    p.imageProcessing.exposure = 1.0;
    p.imageProcessing.contrast = 1.15;
    p.imageProcessing.vignetteEnabled = true;
    p.imageProcessing.vignetteWeight = 2.2;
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

  private interactableAt(x: number, y: number): Node | null {
    const usable = (m: AbstractMesh) => m.isPickable && m.isEnabled() && m.isVisible;
    // Water is clear: things lying in it can be reached through the surface. Only where nothing
    // interactable lies under it does the click go to the water itself (bailing).
    const under = this.scene.pick(x, y, (m) => usable(m) && !this.isWater(m));
    const below = this.interactableOf(under?.pickedMesh ?? null);
    if (below) return below;
    const hit = this.scene.pick(x, y, usable);
    return this.interactableOf(hit?.pickedMesh ?? null);
  }

  private isWater(m: AbstractMesh): boolean {
    return extrasOf(this.interactableOf(m))?.["interactable"] === "floor_water";
  }

  private refreshHighlight() {
    this.highlight.removeAllMeshes();
    const n = this.selected ?? this.hovered;
    if (!n) return;
    // An object can consist of several parts (faucet body, lever, spout): highlight all of them
    const id = extrasOf(n)?.["interactable"];
    const roots = id ? this.scene.getNodes().filter((x) => extrasOf(x)?.["interactable"] === id) : [n];
    for (const r of roots) {
      if (!r.isEnabled()) continue;
      const meshes = r instanceof Mesh ? [r, ...r.getChildMeshes()] : (r as AbstractMesh).getChildMeshes?.() ?? [];
      for (const m of meshes) if (m instanceof Mesh) this.highlight.addMesh(m, new Color3(1, 0.85, 0.4));
    }
  }

  private setHover(n: Node | null) {
    if (n === this.hovered) return;
    this.hovered = n;
    this.refreshHighlight();
    this.canvas.style.cursor = n ? "pointer" : this.freeLook ? "grab" : "default";
    const ex = extrasOf(n);
    void this.dotnet?.invokeMethodAsync("OnHover", n ? String(ex?.["interactable"] ?? n.name) : null);
  }

  private pick(x: number, y: number) {
    this.pickNode(this.interactableAt(x, y));
  }

  /** Keyboard: highlight the next/previous object in view (left to right); Enter then opens its menu. */
  cycleTarget(dir: number) {
    this.activity();
    const vp = this.camera.viewport;
    const transform = this.scene.getTransformMatrix();
    const eye = this.camera.globalPosition;
    const forward = this.camera.getDirection(Vector3.Forward());
    const found = new Map<string, { node: Node; x: number }>();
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
  }

  /** Keyboard: open the menu of the highlighted object. */
  pickHovered() {
    if (this.hovered) this.pickNode(this.hovered);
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

  private pickNode(n: Node | null) {
    this.selected = n;
    this.refreshHighlight();
    if (!n) {
      void this.dotnet?.invokeMethodAsync("OnPickedNothing");
      return;
    }
    const ex = extrasOf(n) ?? {};
    const props: Record<string, string> = {};
    for (const [k, v] of Object.entries(ex)) props[k] = Array.isArray(v) ? v.join(", ") : String(v);
    const dto: PickDto = { node: n.name, interactable: String(ex["interactable"]), props };
    void this.dotnet?.invokeMethodAsync("OnPicked", dto);
  }

  // --- per frame ------------------------------------------------------------

  private update(dt: number) {
    const now = performance.now() / 1000;
    // a failing effect must never freeze the camera
    for (const [name, step] of [["hinges", () => this.updateHinges(dt)], ["levels", () => this.updateLevels(dt)],
                                 ["tints", () => this.updateTints(dt)],
                                 ["motions", () => this.updateMotions(dt)]] as const) {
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

    if (this.motionSensor && this.lightOn && now - this.lastActivity > this.motionTimeout) {
      this.setLight(false, true);
    }

    this.lamp.level += (this.lamp.target - this.lamp.level) * Math.min(1, dt * 1.5);
    // steady fade, no flicker (user feedback)
    this.corridor.level += (this.corridor.target - this.corridor.level) * Math.min(1, dt * 2.5);
    this.corridorLight.intensity = CORRIDOR_LIGHT_INTENSITY * this.corridor.level;
    this.corridorLight.setEnabled(this.corridor.level > 0.002);
    this.corridorFloorMat.emissiveColor = CORRIDOR_FLOOR_COLOR.scale(this.corridor.level);
    const level = this.lightLevel();
    const damaged = this.lamp.target < 1;
    this.ceilingLight.intensity = CEILING_LIGHT_INTENSITY * level;
    // a damaged lamp: the fill light drops much more -> hard, creepy contrast; light only from one end
    this.fillLight.intensity = FILL_INTENSITY * level * (damaged ? level : 1);
    this.ceilingLight.diffuse = damaged ? CEILING_LIGHT_COLOR.multiply(this.lamp.color) : CEILING_LIGHT_COLOR;
    this.ceilingLight.position.copyFrom(this.ceilingBase).addInPlaceFromFloats(this.lamp.shift, 0, 0);
    this.scene.environmentIntensity = ENV_INTENSITY * level + 0.005;
    if (this.lampMaterial) {
      this.lampMaterial.emissiveIntensity = this.lampEmissive * Math.max(level, 0.02);
      if (damaged) this.lampMaterial.emissiveColor = this.lamp.color;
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
  };
  return vps;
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

export function dispose() {
  viewer?.dispose();
  viewer = null;
}
