/**
 * Water feedback: ripples on the water surfaces (normal + vertex wave through a PBR material plugin, so
 * reflections and highlights of the existing water materials move with them) and splash droplets (small
 * glossy water blobs, thin instances, ballistic, they land with a ripple).
 * Triggers come from the viewer: wading, turning, reaching into water, plunger / brush in the toilet.
 * Calm water stays calm: nothing moves without a trigger (no idle shimmer).
 */
import * as audio from "./audio";
import {
  AbstractMesh, Color3, Material, MaterialDefines, MaterialPluginBase, Matrix, Mesh, MeshBuilder, PBRMaterial,
  Quaternion, RegisterClass, Scene, StandardMaterial, UniformBuffer, Vector3, VertexData,
} from "@babylonjs/core";

const MAX_RIPPLES = 16;
const MAX_JETS = 2;            // falling streams that land in one body of water (faucet + basin overflow)
const DROP_RIPPLE_GAP = 0.12;  // s: landing drops add a ring at most this often (hundreds land per second)
const GRAVITY = -9.81;
const MAX_DROPS = 480;
const MAX_SPLATS = 200;
const SPLAT_LIFE = [9, 14];   // s until a wet spot on the floor has dried (it shrinks from the edge)
const MAX_BUBBLES = 90;
// bowl cross-section (half axis x, m) over height (world y), measured in Blender: the sinking surface shrinks
const BOWL_R: [number, number][] = [[0.22, 0.075], [0.24, 0.089], [0.26, 0.1], [0.28, 0.109], [0.3, 0.116],
                                    [0.32, 0.121], [0.335, 0.124], [0.365, 0.128], [0.396, 0.131]];
const FLUSH_BOTTOM_Y = 0.245;   // a free flush draws the water down to here (the drain throat)

function bowlRadius(y: number): number {
  if (y <= BOWL_R[0][0]) return BOWL_R[0][1];
  for (let i = 1; i < BOWL_R.length; i++) {
    const [y1, r1] = BOWL_R[i], [y0, r0] = BOWL_R[i - 1];
    if (y <= y1) return r0 + (r1 - r0) * (y - y0) / (y1 - y0);
  }
  return BOWL_R[BOWL_R.length - 1][1];
}

const smooth = (a: number, b: number, x: number) => {
  const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

const FREE_FLUSH_SECONDS = 6.0;
const MAX_STEP = 1 / 30;      // physics step cap: a stalled frame must not throw the drops away

export type RippleKind = "wade" | "turn" | "reach" | "plunge" | "plop" | "stir" | "drop" | "bail";

/** speed m/s, wavelength m, decay 1/s, amplitude m */
const RIPPLES: Record<RippleKind, [number, number, number, number]> = {
  wade:   [0.32, 0.075, 0.7, 0.0045],
  turn:   [0.26, 0.05, 1.1, 0.0022],
  reach:  [0.28, 0.05, 0.8, 0.004],
  bail:   [0.30, 0.06, 0.8, 0.0035],
  plunge: [0.30, 0.04, 1.4, 0.0045],
  plop:   [0.36, 0.05, 1.0, 0.007],
  stir:   [0.20, 0.03, 1.8, 0.0025],
  drop:   [0.22, 0.022, 2.6, 0.0012],
};

/** Ripple sources of one body of water (room floor, toilet bowl, sink basin), world space. */
class RippleGroup {
  a = new Float32Array(4 * MAX_RIPPLES);   // x, z, start time, amplitude
  b = new Float32Array(4 * MAX_RIPPLES);   // speed, wavelength, decay, -
  lift = 0;                                // whole surface raised (plunger displaces water), m
  extraLift = 0;                           // short bobs on top (flush gulps), m
  // cut-out where another body of water lies apart from this one: x, z, half axes x / z of an ellipse ...
  hole = new Float32Array(4);
  // ... that only counts between these world heights (rx = 0: no hole)
  holeY = new Float32Array([1, 0, 0, 0]);
  // flush vortex (toilet only): funnel centre x / z (world), radius, depth (m) ...
  vortex = new Float32Array(4);
  // ... and the sinking surface: drop (m), shrink towards the centre (1 = none), swirl phase, swirl strength
  sink = new Float32Array([0, 1, 0, 0]);
  // where a stream lands: x, z (world), radius (m), strength (m) per jet - churning, a mound round a dip, foam
  jets = new Float32Array(4 * MAX_JETS);
  jetTarget = new Float32Array(MAX_JETS);   // strength the jet fades to (0 = stream gone)
  lastDrop = -1;
  private next = 0;

  add(x: number, z: number, time: number, kind: RippleKind, scale = 1) {
    if (kind === "drop") {
      // many drops land at once round a jet: a ring for each one gives an interference pattern, not water
      if (time - this.lastDrop < DROP_RIPPLE_GAP) return;
      for (let j = 0; j < MAX_JETS; j++) {
        const r = this.jets[4 * j + 2], w = this.jets[4 * j + 3];
        if (w > 0 && Math.hypot(x - this.jets[4 * j], z - this.jets[4 * j + 1]) < r * 2.5) return;
      }
      this.lastDrop = time;
    }
    const [speed, wl, decay, amp] = RIPPLES[kind];
    const i = this.next;
    this.next = (this.next + 1) % MAX_RIPPLES;
    this.a.set([x, z, time, amp * scale], 4 * i);
    this.b.set([speed, wl, decay, 0], 4 * i);
  }
}

const RIPPLE_FN = `
// 1 inside the cut-out (only within its height band), 0 outside, soft over the last 15 % of the radius
float rippleHoleMask(vec3 wp) {
  if (rippleHole.z <= 0.0 || wp.y < rippleHoleY.x || wp.y > rippleHoleY.y) return 0.0;
  float e = length((wp.xz - rippleHole.xy) / rippleHole.zw);
  return 1.0 - smoothstep(0.85, 1.0, e);
}

// flush: a funnel over the drain plus spiral arms turning round it (0 when there is no vortex)
float vortexH(vec2 p) {
  if (rippleVortex.w <= 0.0 && rippleSink.w <= 0.0) return 0.0;
  vec2 d = p - rippleVortex.xy;
  float r = length(d) + 1e-4;
  float R = rippleVortex.z;
  float funnel = -rippleVortex.w * pow(max(0.0, 1.0 - r / R), 2.5);
  float th = atan(d.y, d.x);
  float env = smoothstep(0.0, 0.015, r) * (1.0 - smoothstep(R * 0.7, R * 1.5, r));
  float spiral = rippleSink.w * 0.0035 * sin(4.0 * th + 75.0 * r - rippleSink.z) * env;
  return funnel + spiral;
}

// stream landing in the water: a dip under the jet, water piled up round it, and lumps that well up,
// circle the jet and sink again (organic sloshing; rings or angular waves looked like a pattern)
float jetLumps(vec2 d, float R, float t) {
  float h = 0.0;
  for (int k = 0; k < 6; k++) {
    float fk = float(k);
    float ang = fk * 1.047 + t * (0.9 + 0.23 * fk) * (mod(fk, 2.0) < 1.0 ? 1.0 : -1.0);
    float rad = R * (0.45 + 0.3 * sin(t * (1.3 + 0.17 * fk) + fk * 2.1));
    vec2 c = rad * vec2(cos(ang), sin(ang));
    float w = R * (0.28 + 0.06 * sin(fk * 1.7));
    float pulse = 0.55 + 0.45 * sin(t * (2.6 + 0.4 * fk) + fk * 1.3);
    vec2 e = (d - c) / w;
    h += pulse * exp(-dot(e, e));
  }
  return h;
}

float jetH(vec2 p, float t) {
  float h = 0.0;
  for (int i = 0; i < ${MAX_JETS}; i++) {
    vec4 j = rippleJet[i];
    if (j.w <= 0.0) continue;
    vec2 d = p - j.xy; float R = j.z;
    float q = length(d) / R;
    if (q > 3.0) continue;
    float dip = -0.8 * exp(-q * q * 9.0);
    float mound = 0.6 * exp(-pow((q - 0.8) / 0.45, 2.0));
    h += j.w * (dip + mound + 0.55 * jetLumps(d, R, t));
  }
  return h;
}

vec2 jetGrad(vec2 p, float t) {
  const float e = 0.002;
  return vec2(jetH(p + vec2(e, 0.0), t) - jetH(p - vec2(e, 0.0), t),
              jetH(p + vec2(0.0, e), t) - jetH(p - vec2(0.0, e), t)) / (2.0 * e);
}

// white aerated water right round the jet: on top of the lumps, thinning out with distance
float jetFoam(vec2 p, float t) {
  float f = 0.0;
  for (int i = 0; i < ${MAX_JETS}; i++) {
    vec4 j = rippleJet[i];
    if (j.w <= 0.0) continue;
    vec2 d = p - j.xy; float q = length(d) / j.z;
    float lumps = jetLumps(d, j.z, t * 1.3 + 4.0);
    float core = (1.0 - smoothstep(0.08, 0.45, q)) * (0.55 + 0.45 * smoothstep(0.3, 0.9, lumps));
    f = max(f, clamp(core + smoothstep(0.5, 1.1, lumps) * (1.0 - smoothstep(0.6, 1.3, q)), 0.0, 1.0)
               * clamp(j.w / 0.003, 0.0, 1.0));
  }
  return f;
}

vec2 vortexGrad(vec2 p) {
  const float e = 0.0025;
  return vec2(vortexH(p + vec2(e, 0.0)) - vortexH(p - vec2(e, 0.0)),
              vortexH(p + vec2(0.0, e)) - vortexH(p - vec2(0.0, e))) / (2.0 * e);
}

float waterRipple(vec2 p, out vec2 grad) {
  float h = 0.0; grad = vec2(0.0);
  for (int i = 0; i < ${MAX_RIPPLES}; i++) {
    vec4 a = rippleA[i]; vec4 b = rippleB[i];
    if (a.w <= 0.0) continue;
    float age = rippleTime - a.z;
    if (age < 0.0 || age > 6.0) continue;
    vec2 d = p - a.xy; float r = length(d) + 1e-4;
    float k = 6.28318 / b.y;
    float x = r - b.x * age;
    float env = a.w * exp(-age * b.z) * exp(-x * x / (b.y * b.y * 3.0)) / (1.0 + r * 6.0);
    env *= smoothstep(0.0, b.y * 0.5, r + b.x * age * 0.5);
    h += env * sin(k * x);
    grad += env * k * cos(k * x) * d / r;
  }
  return h;
}`;

class WaterRipplePlugin extends MaterialPluginBase {
  group: RippleGroup | null = null;
  time = 0;

  constructor(material: Material) {
    super(material, "WaterRipple", 200, { WATER_RIPPLE: false });
    this._enable(true);
  }

  override prepareDefines(defines: MaterialDefines) {
    defines["WATER_RIPPLE"] = true;
  }

  override getClassName() {
    return "WaterRipplePlugin";
  }

  override getUniforms() {
    const decl = `uniform vec4 rippleA[${MAX_RIPPLES}];\nuniform vec4 rippleB[${MAX_RIPPLES}];\nuniform float rippleTime;\nuniform float rippleLift;\nuniform vec4 rippleHole;\nuniform vec4 rippleHoleY;\nuniform vec4 rippleVortex;\nuniform vec4 rippleSink;\nuniform vec4 rippleJet[${MAX_JETS}];`;
    return {
      ubo: [
        { name: "rippleA", size: 4, type: "vec4", arraySize: MAX_RIPPLES },
        { name: "rippleB", size: 4, type: "vec4", arraySize: MAX_RIPPLES },
        { name: "rippleTime", size: 1, type: "float" },
        { name: "rippleLift", size: 1, type: "float" },
        { name: "rippleHole", size: 4, type: "vec4" },
        { name: "rippleHoleY", size: 4, type: "vec4" },
        { name: "rippleVortex", size: 4, type: "vec4" },
        { name: "rippleSink", size: 4, type: "vec4" },
        { name: "rippleJet", size: 4, type: "vec4", arraySize: MAX_JETS },
      ],
      vertex: decl,
      fragment: decl,
    };
  }

  override bindForSubMesh(ubo: UniformBuffer) {
    const g = this.group;
    if (!g) return;
    ubo.updateFloatArray("rippleA", g.a);
    ubo.updateFloatArray("rippleB", g.b);
    ubo.updateFloat("rippleTime", this.time);
    ubo.updateFloat("rippleLift", g.lift + g.extraLift);
    ubo.updateFloat4("rippleHole", g.hole[0], g.hole[1], g.hole[2], g.hole[3]);
    ubo.updateFloat4("rippleHoleY", g.holeY[0], g.holeY[1], 0, 0);
    ubo.updateFloat4("rippleVortex", g.vortex[0], g.vortex[1], g.vortex[2], g.vortex[3]);
    ubo.updateFloat4("rippleSink", g.sink[0], g.sink[1], g.sink[2], g.sink[3]);
    ubo.updateFloatArray("rippleJet", g.jets);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType === "vertex") {
      return {
        CUSTOM_VERTEX_DEFINITIONS: RIPPLE_FN,
        CUSTOM_VERTEX_UPDATE_POSITION: `
          { positionUpdated.xz *= rippleSink.y;            // sinking: the bowl narrows further down
            vec2 rg; vec3 wp = (world * vec4(positionUpdated, 1.0)).xyz;
            positionUpdated.y += (waterRipple(wp.xz, rg) + rippleLift - rippleSink.x + vortexH(wp.xz)
                                  + jetH(wp.xz, rippleTime))
                                 * (1.0 - rippleHoleMask(wp)); }`,
      };
    }
    if (shaderType === "fragment") {
      return {
        CUSTOM_FRAGMENT_DEFINITIONS: RIPPLE_FN,
        CUSTOM_FRAGMENT_BEFORE_LIGHTS: `
          // inside the cut-out this surface does not exist (e.g. room flood below the toilet rim:
          // the bowl holds its own water, the flood must not show through it)
          if (rippleHoleMask(vPositionW) > 0.5) discard;
          { vec2 rg; waterRipple(vPositionW.xz, rg);
            rg += vortexGrad(vPositionW.xz) + jetGrad(vPositionW.xz, rippleTime);
            float up = normalW.y >= 0.0 ? 1.0 : -1.0;
            normalW = normalize(normalW - up * vec3(rg.x, 0.0, rg.y));
            float foam = jetFoam(vPositionW.xz, rippleTime);
            surfaceAlbedo = mix(surfaceAlbedo, vec3(0.84, 0.86, 0.86), foam * 0.6);
            alpha = max(alpha, foam * 0.65); }`,
      };
    }
    return null;
  }
}

// cloning a material (tint) recreates its plugins by class name
RegisterClass("BABYLON.WaterRipplePlugin", WaterRipplePlugin);

interface Drop {
  p: Vector3;
  v: Vector3;
  size: number;
  alive: boolean;
  floor?: number;   // dies below this height (lands in a basin instead of falling through it)
  streak?: boolean; // fine spray: thin and long along its flight, never a round ball
}

export interface ToiletInfo {
  centre: Vector3;       // water surface centre (world)
  radii: [number, number]; // basin half axes x / z at the surface
  waterY: number;
  visible: boolean;
  drain: Vector3 | null; // bottom of the bowl, where flush bubbles come up (world)
  bottomY: number;       // underside of the bowl (world)
  rimY: number;          // top of the rim: above it the flood and the bowl water are one
  murk: number;          // 0 clear .. 1 opaque (dirty): bubbles only show just below the surface
  colour: Color3 | null; // current water colour when dirty
}

export type FlushMode = "free" | "clogged" | "full" | "running" | "stop";

interface Bubble {
  p: Vector3;
  v: number;          // rise speed m/s
  r: number;          // radius m
  phase: number;      // wobble
  alive: boolean;
}

export class WaterFx {
  private groups = new Map<string, RippleGroup>();
  // room flood meshes: original geometry, and whether the bowl cut-out is currently built in
  private floodGeo = new Map<AbstractMesh, { orig: VertexData; holed: boolean }>();
  private plugins = new WeakMap<Material, WaterRipplePlugin>();
  private waterMeshes: AbstractMesh[] = [];
  private time = 0;
  private drops: Drop[] = [];
  private dropMesh: Mesh;
  private dropMat: PBRMaterial;
  private matrices = new Float32Array(16 * MAX_DROPS);
  private splats: { p: Vector3; r: number; age: number; life: number; q: Quaternion; ax: number }[] = [];
  private splatMesh: Mesh;
  private splatMatrices = new Float32Array(16 * MAX_SPLATS);
  // wading / turning bookkeeping
  private bubbles: Bubble[] = [];
  private bubbleMesh: Mesh;
  private bubbleMat: StandardMaterial;
  private bubbleMatrices = new Float32Array(16 * MAX_BUBBLES);
  // flush: mode, seconds since it started, next gulp; "running" = jammed flush, goes on until "stop"
  private flushMode: FlushMode | null = null;
  private flushT = 0;
  private nextGulp = 0;
  private gulps: number[] = [];          // start times of the surface bobs (flush time)
  private spilled = false;

  private lastEye: Vector3 | null = null;
  private lastYaw = 0;
  private walked = 0;
  private turned = 0;

  constructor(private scene: Scene) {
    this.dropMesh = MeshBuilder.CreateIcoSphere("WaterDrops", { radius: 1, subdivisions: 2 }, scene);
    this.dropMesh.isPickable = false;
    this.dropMat = new PBRMaterial("M_WaterDrop", scene);
    this.dropMat.metallic = 0;
    this.dropMat.roughness = 0.03;
    this.dropMat.alpha = 0.62;
    this.dropMat.albedoColor = new Color3(0.8, 0.88, 0.95);
    this.dropMat.backFaceCulling = true;
    this.dropMesh.material = this.dropMat;
    this.dropMesh.thinInstanceSetBuffer("matrix", this.matrices, 16, false);
    this.dropMesh.thinInstanceCount = 0;
    this.dropMesh.alwaysSelectAsActiveMesh = true;
    // wet spots where drops hit the dry floor: darker and glossier than the tiles, they dry from the edge
    this.splatMesh = MeshBuilder.CreateDisc("WaterSplats", { radius: 1, tessellation: 20 }, scene);
    this.splatMesh.isPickable = false;
    const sm = new PBRMaterial("M_WetSpot", scene);
    sm.metallic = 0;
    sm.roughness = 0.06;
    sm.alpha = 0.2;
    sm.albedoColor = new Color3(0.2, 0.21, 0.22);
    sm.backFaceCulling = false;
    sm.zOffset = -2;
    this.splatMesh.material = sm;
    this.splatMesh.thinInstanceSetBuffer("matrix", this.splatMatrices, 16, false);
    this.splatMesh.thinInstanceCount = 0;
    this.splatMesh.alwaysSelectAsActiveMesh = true;
    this.splatMesh.setEnabled(false);
    // air bubbles in the bowl: bright, nearly clear spheres (one draw call)
    this.bubbleMesh = MeshBuilder.CreateIcoSphere("WaterBubbles", { radius: 1, subdivisions: 2 }, scene);
    this.bubbleMesh.isPickable = false;
    // an air bubble: a barely-there body, what reads is the sharp glint of the ceiling light on it
    // (a fresnel rim did not work on the tiny flattened instances: they filled in white)
    const bm = new StandardMaterial("M_WaterBubble", scene);
    bm.diffuseColor = new Color3(0.35, 0.37, 0.38);
    bm.specularColor = new Color3(1, 1, 1);
    bm.specularPower = 160;
    bm.emissiveColor = new Color3(0, 0, 0);
    bm.useSpecularOverAlpha = true;
    bm.alpha = 0.14;
    this.bubbleMesh.material = bm;
    this.bubbleMat = bm;
    this.bubbleMesh.thinInstanceSetBuffer("matrix", this.bubbleMatrices, 16, false);
    this.bubbleMesh.thinInstanceCount = 0;
    this.bubbleMesh.alwaysSelectAsActiveMesh = true;
    // drawn after the water surfaces (they would vanish behind the tinted surface), still depth-tested
    // against the bowl
    this.bubbleMesh.renderingGroupId = 1;
    scene.setRenderingAutoClearDepthStencil(1, false, false, false);
    this.bubbleMesh.setEnabled(false);
    this.refreshMeshes();
  }

  /** Water surfaces of the loaded room (call again after the room changed). */
  refreshMeshes() {
    this.waterMeshes = this.scene.meshes.filter((m) => /^(Floor_Water|Floor_WaterToilet|Toilet_Water|Sink_Water)$/.test(m.name));
  }

  private groupOf(name: string): string {
    if (name.startsWith("Floor_Water")) return "room";
    if (name === "Toilet_Water") return "toilet";
    return "sink";
  }

  private group(key: string): RippleGroup {
    let g = this.groups.get(key);
    if (!g) { g = new RippleGroup(); this.groups.set(key, g); }
    return g;
  }

  ripple(key: "room" | "toilet" | "sink", x: number, z: number, kind: RippleKind, scale = 1) {
    this.group(key).add(x, z, this.time, kind, scale);
  }

  /** A stream landing in this water (slot 0/1 per stream); strength 0 lets it calm down. */
  setJet(key: "room" | "toilet" | "sink", slot: number, x: number, z: number, radius: number, strength: number) {
    const g = this.group(key);
    if (strength > 0) { g.jets[4 * slot] = x; g.jets[4 * slot + 1] = z; g.jets[4 * slot + 2] = radius; }
    g.jetTarget[slot] = strength;
  }

  setLift(key: "room" | "toilet" | "sink", lift: number) {
    this.group(key).lift = lift;
  }

  /** Highest enabled room flood surface (world y), or null when the floor is dry. */
  roomLevel(): number | null {
    let best: number | null = null;
    for (const m of this.waterMeshes) {
      if (!m.name.startsWith("Floor_Water") || !m.isEnabled()) continue;
      const y = m.getBoundingInfo().boundingBox.centerWorld.y;
      if (best === null || y > best) best = y;
    }
    return best;
  }

  /** (x, z) over the bowl opening while the bowl water is still apart from the flood (flood below the rim). */
  inSeparateBowl(x: number, z: number, toilet: ToiletInfo | null): boolean {
    if (!toilet?.visible) return false;
    const u = (x - toilet.centre.x) / toilet.radii[0], w = (z - toilet.centre.z) / toilet.radii[1];
    if (u * u + w * w >= 1.08 * 1.08) return false;
    const level = this.roomLevel();
    return level === null || level < toilet.rimY;
  }

  /** Room flood surface at (x, z): height, or null where the floor is dry (puddle only counts when it covers). */
  roomWaterAt(x: number, z: number, minDepth = 0.02): number | null {
    let best: number | null = null;
    for (const m of this.waterMeshes) {
      if (!m.name.startsWith("Floor_Water") || !m.isEnabled()) continue;
      const bb = m.getBoundingInfo().boundingBox;
      if (x < bb.minimumWorld.x || x > bb.maximumWorld.x || z < bb.minimumWorld.z || z > bb.maximumWorld.z) continue;
      const y = bb.centerWorld.y;
      if (y >= minDepth && (best === null || y > best)) best = y;
    }
    return best;
  }

  /** Splash: count droplets from points round (x, z) at height y; up/out speed ranges in m/s. */
  splash(origin: Vector3, count: number, ring: number, up: [number, number], out: [number, number], color?: Color3,
         size: [number, number] = [0.0025, 0.006], floor?: number, blobs = true) {
    if (color) {
      // a little lighter than the body of water: thin water is clearer
      Color3.LerpToRef(color, new Color3(0.85, 0.9, 0.95), 0.35, this.dropMat.albedoColor);
    }
    for (let i = 0; i < count; i++) {
      const a = Math.random() * Math.PI * 2;
      const dir = new Vector3(Math.cos(a), 0, Math.sin(a));
      const p = origin.add(dir.scale(ring * (0.7 + 0.3 * Math.random())));
      const v = dir.scale(out[0] + Math.random() * (out[1] - out[0]));
      v.y = up[0] + Math.random() * (up[1] - up[0]);
      const free = this.drops.find((d) => !d.alive);
      // now and then a fat blob: that is what makes it look like a lot of water
      const blob = blobs && Math.random() < 0.12 ? 1.9 : 1;
      const drop = { p, v, size: blob * (size[0] + Math.random() * (size[1] - size[0])), alive: true, floor,
                     streak: !blobs };
      if (free) Object.assign(free, drop);
      else if (this.drops.length < MAX_DROPS) this.drops.push(drop);
    }
  }

  /**
   * Per frame. eye/yaw: the player (ripples when wading or turning in deep water).
   * toilet: where droplets fall back into the bowl.
   */
  update(dt: number, eye: Vector3, yaw: number, toilet: ToiletInfo | null) {
    this.time += dt;
    // jets: build up quickly when a stream starts, calm down a little slower when it stops
    for (const g of this.groups.values()) {
      for (let j = 0; j < MAX_JETS; j++) {
        const cur = g.jets[4 * j + 3], tgt = g.jetTarget[j];
        const next = cur + (tgt - cur) * Math.min(1, dt * (tgt > cur ? 6 : 2.5));
        g.jets[4 * j + 3] = next < 1e-5 && tgt === 0 ? 0 : next;
      }
    }
    // plugins on the current water materials (a tint clones the material: attach again)
    for (const m of this.waterMeshes) {
      const mat = m.material;
      if (!mat || !(mat instanceof PBRMaterial)) continue;
      let pl = this.plugins.get(mat);
      if (!pl) {
        pl = (mat.pluginManager?.getPlugin("WaterRipple") as WaterRipplePlugin | null) ?? new WaterRipplePlugin(mat);
        this.plugins.set(mat, pl);
      }
      pl.group = this.group(this.groupOf(m.name));
      pl.time = this.time;
    }
    this.updateFloodHole(toilet);
    // the flood plane cuts through the bowl: between underside and rim the bowl keeps its own water
    const room = this.group("room");
    if (toilet) {
      room.hole.set([toilet.centre.x, toilet.centre.z, toilet.radii[0] * 1.08, toilet.radii[1] * 1.08]);
      room.holeY.set([toilet.bottomY, toilet.rimY]);
    } else room.hole[2] = 0;
    this.wading(dt, eye, yaw);
    this.updateFlush(Math.min(dt, MAX_STEP), toilet);
    this.updateBubbles(Math.min(dt, MAX_STEP), toilet);
    this.updateDrops(Math.min(dt, MAX_STEP), toilet);
    this.updateSplats(dt);
  }

  /**
   * Flush in the bowl. free: big gulps of air, a strong swirl, then the level drops (water sim);
   * clogged: the water surges up with a few heavy gulps (bob of the surface, bubble bursts);
   * full: like clogged, and a wave slops over the rim; running: jammed flush, a steady gentle churn.
   */
  private lastPopSound = 0;

  flush(mode: FlushMode) {
    if (mode === "stop") {
      if (this.flushMode === "running") this.flushMode = null;
      return;
    }
    if (this.flushMode === "running" && mode !== "running") return;   // a jammed flush is already going
    this.flushMode = mode;
    this.flushT = 0;
    this.nextGulp = 0.15;
    this.gulps = [];
    this.spilled = false;
  }

  private updateFlush(dt: number, toilet: ToiletInfo | null) {
    const g = this.group("toilet");
    // surface bobs: each gulp lifts the water a few mm and lets it slosh back
    g.extraLift = this.gulps.reduce((h, t0) => {
      const a = this.flushT - t0;
      return a < 0 || a > 1.5 ? h : h + 0.006 * Math.exp(-a * 4) * Math.sin(a * 22);
    }, 0);
    const mode = this.flushMode;
    if (!mode || !toilet?.visible) { if (!mode) g.extraLift = 0; this.resetVortex(); return; }
    this.flushT += dt;
    const t = this.flushT;
    const duration = { free: FREE_FLUSH_SECONDS, clogged: 4.0, full: 4.0, running: Infinity, stop: 0 }[mode];
    if (t > duration) { this.flushMode = null; this.resetVortex(); return; }
    const c = toilet.centre, [rx, rz] = toilet.radii;
    if (mode === "free") this.vortexStep(dt, t, toilet);
    // swirl: rings travelling round the bowl wall
    const swirl = mode === "free" ? 7 : mode === "running" ? 2.5 : 4;
    if (Math.random() < swirl * dt) {
      const a = t * (mode === "free" ? 5 : 2.5) + Math.random() * 0.6;
      this.ripple("toilet", c.x + Math.cos(a) * rx * 0.75, c.z + Math.sin(a) * rz * 0.75, "stir",
                  mode === "free" ? 1.6 : 1);
    }
    // gulps: air pushed up through the clogged pipe (fewer, heavier) or sucked in by the free drain
    if (t >= this.nextGulp) {
      const heavy = mode === "clogged" || mode === "full";
      const n = mode === "running" ? 2 + Math.floor(Math.random() * 3)
        : heavy ? 5 + Math.floor(Math.random() * 6) : 8 + Math.floor(Math.random() * 8);
      this.spawnBubbles(toilet, n, heavy ? [0.006, 0.013] : [0.004, 0.009]);
      if (mode !== "running" && (heavy || t < 1.2)) this.gulps.push(t);
      this.ripple("toilet", c.x + (Math.random() - 0.5) * rx * 0.5, c.z + (Math.random() - 0.5) * rz * 0.5,
                  heavy ? "plunge" : "stir", heavy ? 1.1 : 0.8);
      this.nextGulp = t + (mode === "running" ? 0.25 + Math.random() * 0.35
        : heavy ? 0.35 + Math.random() * 0.45 : 0.12 + Math.random() * 0.15);
      if (mode === "free" && t > 1.6) this.nextGulp = Infinity;   // bowl is empty now: last slurp
    }
    // brim-full: one wave slops over the rim all round and splashes onto the floor
    if (mode === "full" && !this.spilled && t > 0.7) {
      this.spilled = true;
      const r = (rx + rz) * 0.55;
      this.splash(new Vector3(c.x, toilet.rimY + 0.01, c.z), 70, r, [0.2, 0.7], [0.35, 0.9], toilet.colour ?? undefined);
      this.splash(new Vector3(c.x, toilet.waterY, c.z), 25, 0.03, [0.6, 1.3], [0.1, 0.4], toilet.colour ?? undefined);
      this.ripple("toilet", c.x, c.z, "plop", 1.4);
    }
  }

  /**
   * Free flush: a vortex forms over the drain and spins up, the surface is drawn down deep into the bowl
   * (shrinking with the narrowing bowl), a last slurp, then the bowl slowly fills up again.
   */
  private vortexStep(dt: number, t: number, toilet: ToiletInfo) {
    const g = this.group("toilet");
    const spin = smooth(0.25, 1.1, t) * (1 - smooth(2.3, 3.4, t));          // vortex strength
    const drain = smooth(0.6, 2.2, t) * (1 - smooth(2.8, FREE_FLUSH_SECONDS, t));   // how far down
    const drop = Math.max(0, toilet.waterY - FLUSH_BOTTOM_Y) * drain;
    const at = toilet.drain ?? toilet.centre;
    // the funnel sits between surface centre and drain, a bit narrower as the bowl empties
    const fx = toilet.centre.x + (at.x - toilet.centre.x) * 0.6, fz = toilet.centre.z + (at.z - toilet.centre.z) * 0.6;
    g.vortex.set([fx, fz, Math.min(toilet.radii[0], toilet.radii[1]) * (0.95 - 0.3 * drain), 0.035 * spin]);
    g.sink[0] = drop;
    g.sink[1] = bowlRadius(toilet.waterY - drop) / bowlRadius(toilet.waterY);
    g.sink[2] += dt * (2.5 + 9 * spin);                                      // spiral arms turn round
    g.sink[3] = spin;
    // refilling: water runs in from under the rim all round
    if (t > 2.9 && Math.random() < 6 * dt) {
      const a = Math.random() * Math.PI * 2, r = 0.85;
      this.ripple("toilet", toilet.centre.x + Math.cos(a) * toilet.radii[0] * r * g.sink[1],
                  toilet.centre.z + Math.sin(a) * toilet.radii[1] * r * g.sink[1], "stir", 0.8);
    }
  }

  private resetVortex() {
    const g = this.group("toilet");
    g.vortex.fill(0);
    g.sink.set([0, 1, 0, 0]);
  }

  private spawnBubbles(toilet: ToiletInfo, n: number, size: [number, number]) {
    const from = toilet.drain ?? new Vector3(toilet.centre.x, toilet.waterY - 0.12, toilet.centre.z);
    if (toilet.waterY - from.y < 0.015) return;   // no water above the drain: nothing to bubble through
    for (let i = 0; i < n; i++) {
      const b: Bubble = {
        p: new Vector3(from.x + (Math.random() - 0.5) * 0.03, from.y + Math.random() * 0.02,
                       from.z + (Math.random() - 0.5) * 0.03),
        v: 0.16 + Math.random() * 0.18,
        r: size[0] + Math.random() * (size[1] - size[0]),
        phase: Math.random() * 6.28,
        alive: true,
      };
      const free = this.bubbles.find((x) => !x.alive);
      if (free) Object.assign(free, b);
      else if (this.bubbles.length < MAX_BUBBLES) this.bubbles.push(b);
    }
  }

  private updateBubbles(dt: number, toilet: ToiletInfo | null) {
    let n = 0;
    const tmp = new Matrix();
    const tg = this.group("toilet");
    const surface = toilet ? toilet.waterY + tg.lift + tg.extraLift - tg.sink[0] : -1;
    // murky water hides what is below: a bubble shows up only in the last few mm and takes the water's colour
    // (drawn after the water surface, it would otherwise float above the brown)
    const murk = toilet?.murk ?? 0;
    const clear = new Color3(0.35, 0.37, 0.38);
    if (murk > 0 && toilet?.colour) Color3.LerpToRef(clear, toilet.colour.scale(1.25), Math.min(1, murk * 1.1), this.bubbleMat.diffuseColor);
    else this.bubbleMat.diffuseColor.copyFrom(clear);

    const SHOW_DEPTH = 0.012;   // m below the surface where a bubble becomes visible in fully murky water
    for (const b of this.bubbles) {
      if (!b.alive) continue;
      b.phase += dt * 9;
      b.p.y += b.v * dt;
      // they wobble on the way up and drift out along the bowl wall a little
      b.p.x += Math.cos(b.phase) * 0.012 * dt;
      b.p.z += Math.sin(b.phase * 1.3) * 0.012 * dt;
      if (!toilet || b.p.y >= surface - b.r * 0.3) {
        // pop: a small ring, now and then a tiny spit of water
        b.alive = false;
        if (toilet) {
          this.ripple("toilet", b.p.x, b.p.z, "drop", 0.6 + b.r * 100);
          const now = performance.now();
          if (now - this.lastPopSound > 70) { this.lastPopSound = now; audio.sfx("bubble_pop", 0.3 + b.r * 50); }
          if (b.r > 0.008 && Math.random() < 0.35) {
            this.splash(new Vector3(b.p.x, surface, b.p.z), 2, 0.004, [0.3, 0.7], [0.02, 0.12], toilet.colour ?? undefined,
                        [0.0015, 0.0025]);
          }
        }
        continue;
      }
      // flattened as they rise (a bubble is a wobbly lens, not a ball)
      const k = 1 + 0.15 * Math.sin(b.phase);
      const depth = surface - b.p.y;
      const vis = 1 - murk * (1 - Math.min(1, Math.max(0, 1 - depth / SHOW_DEPTH)));
      if (vis < 0.05) continue;
      const r = b.r * vis;
      Matrix.ComposeToRef(new Vector3(r * k, r * 0.75 / k, r * k), Quaternion.Identity(), b.p, tmp);
      tmp.copyToArray(this.bubbleMatrices, 16 * n++);
      if (n >= MAX_BUBBLES) break;
    }
    this.bubbleMesh.thinInstanceCount = n;
    this.bubbleMesh.thinInstanceBufferUpdated("matrix");
    this.bubbleMesh.setEnabled(n > 0);
  }

  /**
   * While the flood plane lies between underside and rim of the bowl it gets real geometry with a hole
   * over the bowl opening (a shader discard alone is not enough: the highlight pass would still draw it).
   * The hole is a fine polar grid minus every triangle touching the opening; its ragged edge stays
   * inside the ceramic. Outside that band the original disc comes back.
   */
  private updateFloodHole(toilet: ToiletInfo | null) {
    for (const m of this.waterMeshes) {
      if (m.name !== "Floor_Water" || !(m instanceof Mesh)) continue;
      let geo = this.floodGeo.get(m);
      if (!geo) {
        geo = { orig: VertexData.ExtractFromMesh(m), holed: false };
        this.floodGeo.set(m, geo);
      }
      const y = m.getBoundingInfo().boundingBox.centerWorld.y;
      const want = !!toilet && m.isEnabled() && y > toilet.bottomY && y < toilet.rimY;
      if (want === geo.holed) continue;
      geo.holed = want;
      if (want) this.holedGrid(m, geo.orig, toilet!).applyToMesh(m, true);
      else geo.orig.applyToMesh(m, true);
      m.refreshBoundingInfo();
    }
  }

  private holedGrid(m: Mesh, orig: VertexData, toilet: ToiletInfo): VertexData {
    const pos = orig.positions!;
    // outline of the disc: radius over angle, local x / z (the disc lies in the local x-z plane)
    const outline: [number, number][] = [];
    for (let i = 0; i < pos.length; i += 3) {
      const r = Math.hypot(pos[i], pos[i + 2]);
      if (r > 1e-4) outline.push([Math.atan2(pos[i + 2], pos[i]), r]);
    }
    outline.sort((a, b) => a[0] - b[0]);
    const radiusAt = (a: number) => {
      let j = outline.findIndex((o) => o[0] >= a);
      if (j < 0) j = 0;
      const [a1, r1] = outline[j], [a0, r0] = outline[(j - 1 + outline.length) % outline.length];
      let span = a1 - a0; if (span <= 0) span += Math.PI * 2;
      let f = a - a0; if (f < 0) f += Math.PI * 2;
      return r0 + (r1 - r0) * Math.min(1, f / span);
    };
    const localY = pos[1];
    const SEG = 160, RINGS = 90;
    const world = m.computeWorldMatrix(true);
    const tmp = new Vector3();
    const inHole = (x: number, z: number) => {
      Vector3.TransformCoordinatesFromFloatsToRef(x, localY, z, world, tmp);
      const u = (tmp.x - toilet.centre.x) / toilet.radii[0], w = (tmp.z - toilet.centre.z) / toilet.radii[1];
      return u * u + w * w < 1.03;
    };
    const positions: number[] = [0, localY, 0];
    const hole: boolean[] = [inHole(0, 0)];
    for (let k = 1; k <= RINGS; k++) {
      for (let s = 0; s < SEG; s++) {
        const a = (s / SEG) * Math.PI * 2 - Math.PI;
        const r = radiusAt(a) * (k / RINGS);
        const x = Math.cos(a) * r, z = Math.sin(a) * r;
        positions.push(x, localY, z);
        hole.push(inHole(x, z));
      }
    }
    const idx = (k: number, s: number) => (k === 0 ? 0 : 1 + (k - 1) * SEG + (s % SEG));
    // winding as in the original disc (its first triangle decides which side faces up)
    const flip = (() => {
      const ind = orig.indices!;
      const p = (i: number) => new Vector3(pos[3 * ind[i]], pos[3 * ind[i] + 1], pos[3 * ind[i] + 2]);
      const n = Vector3.Cross(p(1).subtract(p(0)), p(2).subtract(p(0)));
      return n.y > 0;
    })();
    const indices: number[] = [];
    const tri = (a: number, b: number, c: number) => {
      if (hole[a] || hole[b] || hole[c]) return;
      if (flip) indices.push(a, c, b); else indices.push(a, b, c);   // (a, b, c) faces local -y
    };
    for (let k = 0; k < RINGS; k++) {
      for (let s = 0; s < SEG; s++) {
        if (k === 0) { tri(0, idx(1, s), idx(1, s + 1)); continue; }
        tri(idx(k, s), idx(k + 1, s), idx(k + 1, s + 1));
        tri(idx(k, s), idx(k + 1, s + 1), idx(k, s + 1));
      }
    }
    const vd = new VertexData();
    vd.positions = positions;
    vd.indices = indices;
    const n0 = orig.normals ? [orig.normals[0], orig.normals[1], orig.normals[2]] : [0, 1, 0];
    vd.normals = positions.flatMap((_, i) => (i % 3 === 0 ? n0 : []));
    if (orig.uvs) vd.uvs = positions.flatMap((v, i) => (i % 3 === 0 ? [v * 0.5 + 0.5, positions[i + 2] * 0.5 + 0.5] : []));
    return vd;
  }

  private wading(dt: number, eye: Vector3, yaw: number) {
    const water = this.roomWaterAt(eye.x, eye.z, 0.03);
    if (water === null || eye.y < water) {
      this.lastEye = eye.clone();
      this.lastYaw = yaw;
      return;
    }
    if (this.lastEye) {
      this.walked += Math.hypot(eye.x - this.lastEye.x, eye.z - this.lastEye.z);
      let dy = yaw - this.lastYaw;
      while (dy > Math.PI) dy -= 2 * Math.PI;
      while (dy < -Math.PI) dy += 2 * Math.PI;
      this.turned += Math.abs(dy);
    }
    this.lastEye = eye.clone();
    this.lastYaw = yaw;
    const depth = Math.min(1.5, water / 0.3 + 0.4);   // deeper water: bigger push
    if (this.walked > 0.11) {
      this.walked = 0;
      // the legs push a bow wave ahead, a little in front of the eye
      const fx = Math.sin(yaw) * 0.12, fz = Math.cos(yaw) * 0.12;
      this.ripple("room", eye.x + fx, eye.z + fz, "wade", depth);
      this.ripple("room", eye.x - fx * 0.5 + (Math.random() - 0.5) * 0.1, eye.z - fz * 0.5, "wade", depth * 0.7);
    }
    if (this.turned > 0.5) {
      this.turned = 0;
      this.ripple("room", eye.x + Math.sin(yaw) * 0.05, eye.z + Math.cos(yaw) * 0.05, "turn", depth);
    }
  }

  private addSplat(x: number, z: number, r: number) {
    // close to an existing spot: that one grows instead (no pile of discs)
    const near = this.splats.find((s) => Math.hypot(s.p.x - x, s.p.z - z) < s.r * 0.8);
    if (near) { near.r = Math.min(0.035, Math.hypot(near.r, r * 0.5)); near.age = 0; return; }
    if (this.splats.length >= MAX_SPLATS) this.splats.shift();
    // slightly oval and turned at random, so the spots do not read as stamped circles
    const q = Quaternion.RotationAxis(Vector3.Up(), Math.random() * Math.PI)
      .multiply(Quaternion.RotationAxis(Vector3.Right(), Math.PI / 2));
    this.splats.push({ p: new Vector3(x, 0.0012, z), r, age: 0, q, ax: 0.55 + Math.random() * 0.45,
                       life: SPLAT_LIFE[0] + Math.random() * (SPLAT_LIFE[1] - SPLAT_LIFE[0]) });
  }

  private updateSplats(dt: number) {
    if (!this.splats.length) { this.splatMesh.setEnabled(false); return; }
    const tmp = new Matrix();
    let n = 0;
    for (const s of this.splats) {
      s.age += dt;
      const k = 1 - Math.max(0, (s.age - s.life * 0.4) / (s.life * 0.6));   // dries from the edge
      if (k <= 0) continue;
      const r = s.r * Math.sqrt(k);
      Matrix.ComposeToRef(new Vector3(r, r * s.ax, r), s.q, s.p, tmp);
      tmp.copyToArray(this.splatMatrices, 16 * n++);
    }
    this.splats = this.splats.filter((s) => s.age < s.life);
    this.splatMesh.thinInstanceCount = n;
    this.splatMesh.thinInstanceBufferUpdated("matrix");
    this.splatMesh.setEnabled(n > 0);
  }

  private updateDrops(dt: number, toilet: ToiletInfo | null) {
    let n = 0;
    const tmp = new Matrix();
    const q = new Quaternion();
    for (const d of this.drops) {
      if (!d.alive) continue;
      d.v.y += GRAVITY * dt;
      d.p.addInPlace(d.v.scale(dt));
      // landing
      if (d.floor !== undefined && d.v.y < 0 && d.p.y < d.floor) { d.alive = false; continue; }
      const inBowl = this.inSeparateBowl(d.p.x, d.p.z, toilet);
      if (inBowl && d.v.y < 0 && d.p.y < toilet!.waterY) {
        d.alive = false;
        if (Math.random() < 0.5) this.ripple("toilet", d.p.x, d.p.z, "drop");
        continue;
      }
      const room = this.roomWaterAt(d.p.x, d.p.z, 0.0);
      const floor = room ?? 0.0;
      if (!inBowl && d.v.y < 0 && d.p.y < floor + d.size) {
        d.alive = false;
        if (room !== null) { if (Math.random() < 0.6) this.ripple("room", d.p.x, d.p.z, "drop"); }
        else if (floor < 0.01) this.addSplat(d.p.x, d.p.z, d.size * (1.5 + Math.random() * 1.3));
        continue;
      }
      // stretched along the velocity: falling water is a streak, not a ball
      const speed = d.v.length();
      const stretch = d.streak ? 2.5 + Math.min(4, speed * 1.2) : 1 + Math.min(2.2, speed * 0.45);
      const dir = speed > 1e-3 ? d.v.scale(1 / speed) : Vector3.Up();
      Quaternion.FromUnitVectorsToRef(Vector3.Up(), dir, q);
      Matrix.ComposeToRef(new Vector3(d.size, d.size * stretch, d.size), q, d.p, tmp);
      tmp.copyToArray(this.matrices, 16 * n);
      n++;
      if (n >= MAX_DROPS) break;
    }
    this.dropMesh.thinInstanceCount = n;
    this.dropMesh.thinInstanceBufferUpdated("matrix");
    this.dropMesh.setEnabled(n > 0);
  }
}
