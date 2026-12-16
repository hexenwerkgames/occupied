/**
 * Small open fire (paper burning in the bin): cheap but believable.
 * - Flames: five quads round the fuel (parallax = volume), each playing a flipbook of a simulated 2D fire
 *   (blender/scripts/fire_flipbook.py: heat field + glow) at its own pace, start frame and side; the shader
 *   blends two frames' heat and cuts crisp colour bands out of it (rim, orange, yellow, core), additive. Each quad faces
 *   the camera fully, its "up" the world vertical projected into the view: a Y-billboard seen from above
 *   (looking down into the bin) turned into a slanted painted strip. Seen from above the flames get
 *   shorter (foreshortened), the quads sit a little towards the camera so they do not cut into the fuel.
 * - Glow + shine: two round, camera-facing additive quads low in the bin (stand in for bloom) - they
 *   follow the light level, which lags behind the flames: no light before flames show.
 * - Smoke: a pale flipbook column over the flames, dark grey soot particles above it, a thin veil of big
 *   puffs fogging the room - all soft (fade against the scene depth); embers: a handful of sparks.
 * - Light: ONE warm point light shared by all fires (Fires), created at load and never disabled - a light
 *   switched on later changes every material's defines and recompiles them all (black frames). Its intensity
 *   follows the fire level, plus a gentle firelight unrest: a few slow overlaid sines (+-8 %, 0.7-3 Hz)
 *   and a 1-2 cm drift of its position (shadows sway a little). No hard flicker, no strobing (user feedback:
 *   strong flicker is tiring; a perfectly steady light did not read as coming from a fire).
 * - Fires are created at load (level 0) and their shaders compiled then, not when something catches fire.
 */
import {
  Color3,
  Color4,
  Constants,
  DynamicTexture,
  Effect,
  Matrix,
  Mesh,
  Quaternion,
  MeshBuilder,
  ParticleSystem,
  PointLight,
  ShaderMaterial,
  Texture,
  Vector2,
  Vector3,
  Vector4,
  type AbstractMesh,
  type Scene,
} from "@babylonjs/core";
import "@babylonjs/core/Shaders/particles.fragment.js";
import "@babylonjs/core/Shaders/particles.vertex.js";

const FLAME_VS = `
precision highp float;
attribute vec3 position;
attribute vec2 uv;
uniform mat4 viewProjection;
uniform mat4 world;
uniform mat4 view;
// container to stay inside - centre x, centre z, radius, unused - radius 0 = none
uniform vec4 uClip;
varying vec2 vUV;
varying float vViewZ;   // camera-space depth (smoke: soft fade against the scene depth)
void main() {
  vUV = uv;
  vec3 w = (world * vec4(position, 1.0)).xyz;
  // in a container (bin) the corners of the camera-facing quad are pulled inside its wall: the quad then
  // bends up along the wall instead of reaching through it - the whole flame shape stays (no cut tips)
  if (uClip.z > 0.0) {
    vec2 d = w.xz - uClip.xy;
    float l = length(d);
    // pulled in by as much as it reached past the wall - the top corners also up by the same: the flame
    // keeps its length (the bottom corners stay down at the fuel)
    if (l > uClip.z) { w.y += (l - uClip.z) * uv.y; w.xz = uClip.xy + d / l * uClip.z; }
  }
  vViewZ = (view * vec4(w, 1.0)).z;
  gl_Position = viewProjection * vec4(w, 1.0);
}`;

const FLAME_FS = `
precision highp float;
varying vec2 vUV;
uniform sampler2D uAtlas;
uniform float uTime;
uniform float uLevel;   // 0..1: ember bed .. full fire
uniform float uSeed;
uniform float uBright;
uniform float uMode;    // 0 = flame, 1 = glow
uniform float uRed;     // glow: 0 = flame orange, 1 = deep ember red (no flames left)
// own occlusion test against the scene depth without the bin lid (depth renderer): the flames stay in
// front of the open lid; everything else (bin wall, fuel) still hides them. uOcclude 0 = normal depth test
uniform sampler2D uDepth;
uniform vec2 uScreen;
uniform float uOcclude;
varying float vViewZ;

// flipbook (blender/scripts/fire_flipbook.py): 8 x 8 frames, frame 0 top left. R = heat, G = blurred heat
const float COLS = 8.0;
const float ROWS = 8.0;
const float FRAMES = 64.0;

vec2 tile(float f, vec2 uv) {
  float col = mod(f, COLS);
  float row = floor(f / COLS);
  // half a texel in from the tile edge: no bleeding from the neighbour frame
  uv = clamp(uv, vec2(0.5 / 128.0, 0.5 / 256.0), vec2(1.0 - 0.5 / 128.0, 1.0 - 0.5 / 256.0));
  return vec2((col + uv.x) / COLS, (ROWS - 1.0 - row + uv.y) / ROWS);
}

void main() {
  float x = vUV.x * 2.0 - 1.0;
  float y = vUV.y;
  if (uMode > 0.5) {
    // glow / shine: diffuse light round the bed (stands in for bloom). uLevel here is the light level.
    // round, centred in the quad, fading out before every edge (no visible quad border)
    float d = length(vec2(x, (y - 0.5) * 2.0));
    float r = max(0.0, 1.0 - d);
    float g = (r * r * 0.6 + pow(r, 5.0) * 1.4) * uBright * uLevel;
    gl_FragColor = vec4(mix(vec3(1.0, 0.5, 0.16), vec3(1.0, 0.2, 0.05), uRed) * g, g);
    return;
  }
  if (uOcclude > 0.5 && vViewZ > texture2D(uDepth, gl_FragCoord.xy / uScreen).r + 0.003) discard;
  // each tongue its own pace, start frame and side (mirrored): the quads never show the same shape
  // fast licking (user feedback: too slow at 13-18 fps)
  float fps = 24.0 + mod(uSeed * 3.7, 7.0);
  float t = uTime * fps + uSeed * 7.0;
  float f0 = mod(floor(t), FRAMES);
  float f1 = mod(f0 + 1.0, FRAMES);
  float k = fract(t);
  vec2 uv = vUV;
  if (mod(floor(uSeed), 2.0) > 0.5) uv.x = 1.0 - uv.x;
  // a low fire: the frame stretched upward - only its lower part (the bed) shows
  uv.y /= mix(0.35, 1.0, uLevel);
  if (uv.y > 1.0) discard;
  // blend the two frames' heat before cutting the bands: the shapes morph instead of popping
  vec2 a = texture2D(uAtlas, tile(f0, uv)).rg;
  vec2 b = texture2D(uAtlas, tile(f1, uv)).rg;
  vec2 hg = mix(a, b, k);
  float v = hg.r * mix(0.7, 1.0, uLevel);
  // crisp colour bands (as in the flipbook preview): dark red rim, orange, yellow, pale core
  // soft band edges (user feedback: outlines too hard); the outer rim fades in widest
  float e = 0.045;
  float m0 = smoothstep(0.04, 0.16, v);
  vec3 col = vec3(0.75, 0.12, 0.03);
  col = mix(col, vec3(1.0, 0.42, 0.06), smoothstep(0.30 - e, 0.30 + e, v));
  col = mix(col, vec3(1.0, 0.72, 0.2), smoothstep(0.58 - e, 0.58 + e, v));
  col = mix(col, vec3(1.0, 0.92, 0.6), smoothstep(0.82 - e, 0.82 + e, v));
  // soft red glow round the shape
  vec3 glow = vec3(0.9, 0.25, 0.05) * hg.g * 0.3 * (1.0 - m0);
  // emissive light, added - several quads overlap: each adds only part of it
  gl_FragColor = vec4((col * m0 + glow) * uBright * 0.95, m0);
}`;

Effect.ShadersStore["fireFlameVertexShader"] = FLAME_VS;
Effect.ShadersStore["fireFlameFragmentShader"] = FLAME_FS;

// smoke column over the flames: flipbook of a simulated smoke plume (fire_smoke.png, same 8 x 8 layout,
// R = density), alpha-blended grey, lit by the room (uLit) and warm from the flames at its foot
const SMOKE_FS = `
precision highp float;
varying vec2 vUV;
uniform sampler2D uSmoke;
uniform float uTime;
uniform float uLevel;
uniform float uSeed;
uniform vec3 uLit;      // room light on the smoke (0 = dark)
uniform vec3 uWarm;     // flame light on its foot
uniform vec3 uGrey;     // smoke colour (pale paper smoke / dark soot layer)
uniform float uAlpha;   // layer opacity
uniform float uRate;    // flipbook frames per second
uniform float uSide;    // cosine of the view pitch: 1 = side view, 0 = straight down
uniform sampler2D uDepth;   // camera-space z of the opaque scene (depth renderer)
uniform vec2 uScreen;       // render size: gl_FragCoord -> depth map uv
uniform float uSoft;        // 1 = soft fade against uDepth, 0 = off (mirror pass: other camera)
varying float vViewZ;
const float COLS = 8.0;
const float ROWS = 8.0;
const float FRAMES = 64.0;
vec2 tile(float f, vec2 uv) {
  float col = mod(f, COLS);
  float row = floor(f / COLS);
  uv = clamp(uv, vec2(0.5 / 128.0, 0.5 / 256.0), vec2(1.0 - 0.5 / 128.0, 1.0 - 0.5 / 256.0));
  return vec2((col + uv.x) / COLS, (ROWS - 1.0 - row + uv.y) / ROWS);
}
void main() {
  float t = uTime * uRate + uSeed * 7.0;
  float f0 = mod(floor(t), FRAMES);
  float f1 = mod(f0 + 1.0, FRAMES);
  vec2 uv = vUV;
  if (mod(floor(uSeed), 2.0) > 0.5) uv.x = 1.0 - uv.x;
  float d = mix(texture2D(uSmoke, tile(f0, uv)).r, texture2D(uSmoke, tile(f1, uv)).r, fract(t));
  // the foot (dense blob at the source) lies in the flames: faded in. The top half fades out slowly and
  // the sides too - the plume reaches the edges of the simulated frame, a hard cut showed the quad.
  // The threshold drops the faint residual haze that filled the whole frame.
  float edge = smoothstep(0.0, 0.2, vUV.x) * (1.0 - smoothstep(0.8, 1.0, vUV.x));
  float a = smoothstep(0.07, 0.6, d) * smoothstep(0.06, 0.24, vUV.y) * (1.0 - smoothstep(0.45, 0.92, vUV.y)) * edge;
  a *= uAlpha * smoothstep(0.03, 0.5, uLevel);
  // looked at from above the flat column lay over the bin opening and greyed the black ash in it
  a *= smoothstep(0.25, 0.6, uSide);   // uLevel here: the smoke level (smoulders on)
  // soft particle: fades out where the quad nears or cuts the wall, lid or floor behind it - a hard
  // depth-test line showed the flat quad
  float scene = texture2D(uDepth, gl_FragCoord.xy / uScreen).r;
  a *= mix(1.0, smoothstep(0.0, 0.15, scene - vViewZ), uSoft);
  vec3 col = uGrey * uLit + uWarm * (1.0 - smoothstep(0.1, 0.45, vUV.y));
  gl_FragColor = vec4(col, a);
}`;
Effect.ShadersStore["fireSmokeFragmentShader"] = SMOKE_FS;
const SMOKE_URL = "img/fx/fire_smoke.png?v=1";

// soft particles: Babylon's particle fragment shader plus a fade against the scene depth - big smoke puffs
// cutting through the wall left hard straight edges that crept up the tiles as the puffs rose
{
  // the vertex shader hands over the camera-space depth (clip w) - reconstructing it from gl_FragCoord.z
  // was off and faded the soot into a blur
  const vsrc = Effect.ShadersStore["particlesVertexShader"];
  const vsoft = vsrc
    .replace("#define CUSTOM_VERTEX_DEFINITIONS", "varying float vSoftZ;\nvarying vec3 vSoftW;")
    .replace("#define CUSTOM_VERTEX_MAIN_END", "vSoftZ = gl_Position.w; vSoftW = vPositionW;");
  Effect.ShadersStore["fireSoftParticlesVertexShader"] = vsoft;
  const src = Effect.ShadersStore["particlesPixelShader"];
  const soft = src
    .replace("#define CUSTOM_FRAGMENT_DEFINITIONS", `uniform sampler2D uDepth;
uniform vec2 uScreen;
uniform vec3 uSoft;
uniform vec3 uLitP;   // light on the smoke: its colour is multiplied by it (unlit particles)
uniform vec4 uTint;   // depth tint: on, view z of the column axis, half depth (m), strength
uniform vec3 uEye;
uniform vec4 uVessel; // container (bin): centre x, z, inner radius, rim y - radius 0: none
varying float vSoftZ;
varying vec3 vSoftW;
// smoke seen against the inside of the container (looking down into the bin): almost gone - lit grey
// puffs over the opening turned the black char and the burning paper into a pale heap from standing height
float vesselFade() {
  if (uVessel.z <= 0.0) return 1.0;
  float scene = texture2D(uDepth, gl_FragCoord.xy / uScreen).r;
  vec3 hit = uEye + (vSoftW - uEye) * (scene / max(vSoftZ, 1e-3));   // view z is linear along the ray
  float inside = (1.0 - smoothstep(uVessel.z * 0.85, uVessel.z * 1.15, length(hit.xz - uVessel.xy)))
               * (1.0 - smoothstep(uVessel.w - 0.03, uVessel.w + 0.02, hit.y));
  return 1.0 - inside;
}
// pseudo volume: puffs in front of the column axis lighter, behind it darker (seen from the camera)
float depthTint() {
  float k = clamp((uTint.y - vSoftZ) / uTint.z, -1.0, 1.0);
  return mix(1.0, 1.0 + k * uTint.w, step(0.5, uTint.x));
}
float softFade() {
  float scene = texture2D(uDepth, gl_FragCoord.xy / uScreen).r;
  return mix(1.0, smoothstep(0.0, uSoft.y, scene - vSoftZ) * vesselFade(), step(0.5, uSoft.x));
}`)
    .replace("gl_FragColor=baseColor;", "baseColor.a*=softFade();baseColor.rgb*=depthTint()*uLitP;gl_FragColor=baseColor;");
  if (vsoft === vsrc || soft === src || !soft.includes("softFade()")) console.warn("fire: soft particle shader patch failed");
  Effect.ShadersStore["fireSoftParticlesPixelShader"] = soft;
}

const LIGHT_COLOR = new Color3(1.0, 0.5, 0.2);
const EMBER_LIGHT_COLOR = new Color3(1.0, 0.22, 0.06);
const LIGHT_INTENSITY = 0.55;     // at level 1 (PBR, falloff physical)
const FADE_PER_SECOND = 0.8;         // level changes this fast (catching fire, dying down)
const LIGHT_RISE_PER_SECOND = 0.55;  // the light follows the growing flames, never ahead of them
const GLOW_HEIGHT = 0.07;            // glow centre over the fuel bed (m, at size 1): low in the bin
const SMOKE_FRONT = 0.17;             // smoke column pushed this far towards the eye (m): in front of the lid
const SMOKE_LIFT = 0.3;
const CEILING_Z = 2.4;   // room height (Blender z, build_room.py ROOM_H): the smoke collects under it
// [name, width, height, lift (m), seed, grey, opacity, frames/s, alphaIndex]: pale paper smoke out of the
// flame tips (the dark soot above it is a particle system: as a flipbook layer it read as one flat blob)
// + warm: how much the flame light tints its foot (the high column: none - it read orange-brown)
const SMOKE_LAYERS: [string, number, number, number, number, number, number, number, number, number][] = [
  ["", 0.5, 1.0, SMOKE_LIFT, 2.0, 0.3, 0.5, 16, 999, 1],
  // a taller, greyer column starting higher up: reads as a plume rising out of the pale smoke
  ["High", 0.75, 1.6, 0.75, 5.3, 0.27, 0.4, 9, 998, 0],
  // the top of the plume under the ceiling (looking up at the corner above the bin it was empty); its
  // upper part runs softly into the ceiling (soft depth fade)
  ["Top", 1.0, 1.4, 1.25, 9.1, 0.25, 0.28, 7, 997, 0],
];              // smoke column foot over the fuel bed (m, at size 1): in the flame tips

/** Tongues: [name, offset x, offset z (m, at size 1), width, height, seed, brightness]; mode 1 = glow.
 *  Each quad shows a whole flipbook fire (several tongues): 1:2 like the frames, a few of them round the bin
 *  opening (inner radius ~0.11 m) - seen from above the fire still fills the bin. Seed: pace, start frame;
 *  an odd integer part mirrors the frames. */
const FLAME_HEIGHT = 1.0;   // overall height scale of the tongues below
const TONGUES: [string, number, number, number, number, number, number][] = [
  ["Core", 0, 0, 0.3, 0.56, 0.0, 0.7],
  ["T1", 0.05, 0.035, 0.24, 0.46, 3.7, 0.6],
  ["T2", -0.05, -0.03, 0.24, 0.44, 8.2, 0.6],
  ["T3", 0.03, -0.06, 0.22, 0.4, 11.3, 0.55],
  ["T4", -0.035, 0.06, 0.22, 0.42, 14.9, 0.55],
];

/** The flipbook atlas (blender/scripts/fire_flipbook.py), shared by all flames. Data, not colour: linear,
 *  no mipmaps (the frames sit side by side; a mip would mix neighbours). ?v= bumps the dev-server cache. */
const ATLAS_URL = "img/fx/fire.png?v=2";
const atlases = new Map<string, WeakMap<Scene, Texture>>();
function atlas(scene: Scene, url = ATLAS_URL): Texture {
  let byScene = atlases.get(url);
  if (!byScene) atlases.set(url, byScene = new WeakMap());
  let t = byScene.get(scene);
  if (!t) {
    t = new Texture(url, scene, { noMipmap: true, samplingMode: Texture.BILINEAR_SAMPLINGMODE });
    t.wrapU = t.wrapV = Texture.CLAMP_ADDRESSMODE;
    byScene.set(scene, t);
  }
  return t;
}

type Quad = { mesh: Mesh; mat: ShaderMaterial; off: Vector3; kind: "flame" | "glow" | "smoke"; lift?: number; warm?: number };

export class Fire {
  private readonly quads: Quad[] = [];
  private readonly smoke: ParticleSystem;
  private readonly soot: ParticleSystem;
  private readonly ceilingSmoke: ParticleSystem;
  private smoked = false;
  private smoulder = 0;
  // light on the smoke particles (room light + flames), multiplied in the soft particle shader
  private readonly smokeLit = new Color3(1, 1, 1);
  private readonly sootLit = new Color3(1, 1, 1);   // smoke level 0..1 (see update)   // this fire has sent soot up (a small socket fire never does)
  // scene depth for the soft particles (set every frame by Fires; null = off, e.g. the mirror pass)
  private depthMap: Texture | null = null;
  private readonly screen = new Vector2(1, 1);
  private readonly vessel = new Vector4(0, 0, 0, 0);   // container (setClip): smoke fades against its inside
  private readonly embers: ParticleSystem;
  private level = 0;
  private lightLevel = 0;   // light + glow: lags behind the flames and rises on a curve (no light before
                            // flames show above the rim)
  private target = 0;
  // flames: follow the level, except as a bare ember bed (embers): then they die down while the bed keeps
  // glowing (dark lumps glowing red between them - glow quads, red light, smoke)
  private flame = 0;
  private flameTarget = 0;
  private time = Math.random() * 50;
  private size = 1;

  constructor(private readonly scene: Scene, readonly name: string, private readonly base: Vector3,
              readonly lightPos: Vector3, draft: Vector3, ceilingY: number) {
    const make = (n: string, w: number, h: number, seed: number, bright: number, mode: number, ox = 0, oz = 0) => {
      const mesh = MeshBuilder.CreatePlane(`Fire_${name}_${n}`, { width: w, height: h }, scene);
      // pivot at the bottom edge: the quad grows upward from the fuel
      // flames: pivot at the bottom edge, the quad grows upward from the fuel; glows: centred (round)
      if (mode === 0) mesh.bakeTransformIntoVertices(Matrix.Translation(0, h / 2, 0));
      mesh.rotationQuaternion = Quaternion.Identity();   // oriented towards the camera in update()
      mesh.isPickable = false;
      mesh.position.copyFrom(base);
      const mat = new ShaderMaterial(`M_Fire_${name}_${n}`, scene, "fireFlame", {
        attributes: ["position", "uv"],
        uniforms: ["viewProjection", "world", "view", "uTime", "uLevel", "uSeed", "uBright", "uMode", "uClip", "uScreen", "uOcclude", "uRed"],
        samplers: ["uAtlas", "uDepth"],
        needAlphaBlending: true,
      });
      mat.backFaceCulling = false;
      mat.disableDepthWrite = true;
      // flames and glows: additive (src + dst) - flames are light; nothing dark shows through them
      // (premultiplied "over" let soot streaks shimmer through; screen blend looked too weak)
      mat.alphaMode = Constants.ALPHA_ONEONE;
      mat.setTexture("uAtlas", atlas(scene));
      mat.setFloat("uSeed", seed);
      mat.setFloat("uBright", bright);
      mat.setFloat("uMode", mode);
      mat.setFloat("uOcclude", 0);
      mat.setFloat("uRed", 0);
      mat.setVector2("uScreen", new Vector2(1, 1));
      mat.setVector4("uClip", new Vector4(0, 0, 0, 0));
      mesh.material = mat;
      mesh.alphaIndex = 1000;
      mat.setFloat("uTime", 0);
      mat.setFloat("uLevel", 0);
      // compile now (at load), not when the fire catches
      void mat.forceCompilationAsync(mesh).catch(() => undefined);
      mesh.setEnabled(false);
      this.quads.push({ mesh, mat, off: new Vector3(ox, 0, oz), kind: mode === 1 ? "glow" : "flame" });
    };
    // wide diffuse glow + a small bright shine right over the bed: the bin reads as the light source
    // round glows deep in the bin, where the light comes from: a blurred shine over the bed and a wider
    // soft glow round it (depth-tested - the bin wall hides them from the side, the rim cuts them off;
    // camera-facing like a sphere, not stretched upward like the flames: from above that read as a column)
    make("Glow", 0.62, 0.62, 0, 0.12, 1);
    make("Shine", 0.3, 0.3, 0, 0.25, 1);
    for (const [n, ox, oz, w, h, seed, bright] of TONGUES) make(n, w, h * FLAME_HEIGHT, seed, bright, 0, ox, oz);

    // smoke column (alpha-blended, drawn before the additive flames) out of the flame tips
    for (const [layer, w, h, lift, seed, grey, alpha, rate, index, warm] of SMOKE_LAYERS) {
      const mesh = MeshBuilder.CreatePlane(`Fire_${name}_SmokeColumn${layer}`, { width: w, height: h }, scene);
      mesh.bakeTransformIntoVertices(Matrix.Translation(0, h / 2, 0));
      mesh.rotationQuaternion = Quaternion.Identity();
      mesh.isPickable = false;
      mesh.position.copyFrom(base);
      const mat = new ShaderMaterial(`M_Fire_${name}_SmokeColumn${layer}`, scene, { vertex: "fireFlame", fragment: "fireSmoke" }, {
        attributes: ["position", "uv"],
        uniforms: ["viewProjection", "world", "view", "uTime", "uLevel", "uSeed", "uLit", "uWarm", "uClip", "uScreen", "uSoft", "uGrey", "uAlpha", "uRate", "uSide"],
        samplers: ["uSmoke", "uDepth"],
        needAlphaBlending: true,
      });
      mat.backFaceCulling = false;
      mat.disableDepthWrite = true;
      mat.alphaMode = Constants.ALPHA_COMBINE;
      mat.setTexture("uSmoke", atlas(scene, SMOKE_URL));
      mat.setFloat("uSeed", seed);
      mat.setColor3("uGrey", new Color3(grey, grey * 0.97, grey * 0.94));
      mat.setFloat("uAlpha", alpha);
      mat.setFloat("uRate", rate);
      mat.setFloat("uSide", 1);
      mat.setFloat("uTime", 0);
      mat.setFloat("uLevel", 0);
      mat.setColor3("uLit", Color3.White());
      mat.setColor3("uWarm", Color3.Black());
      mat.setFloat("uSoft", 0);
      mat.setVector2("uScreen", new Vector2(1, 1));
      mat.setVector4("uClip", new Vector4(0, 0, 0, 0));
      mesh.material = mat;
      mesh.alphaIndex = index;
      void mat.forceCompilationAsync(mesh).catch(() => undefined);
      mesh.setEnabled(false);
      this.quads.push({ mesh, mat, off: Vector3.Zero(), kind: "smoke", lift, warm });
    }

    const blob = new DynamicTexture(`T_FireSmoke_${name}`, { width: 64, height: 64 }, scene, false);
    const ctx = blob.getContext();
    const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
    // smooth bell (1 - r^2)^2 in many stops: three linear stops showed as rings on the 4 m puffs
    for (let i = 0; i <= 16; i++) {
      const r = i / 16;
      g.addColorStop(r, `rgba(255,255,255,${(0.9 * (1 - r * r) ** 2).toFixed(4)})`);
    }
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 64, 64);
    blob.hasAlpha = true;
    blob.update();

    const smoke = new ParticleSystem(`Fire_${name}_Smoke`, 70, scene);
    smoke.particleTexture = blob;
    // well above the rim: big puffs right over the opening greyed the black ash inside the bin
    smoke.emitter = base.add(new Vector3(0, 0.6, 0));
    smoke.minEmitBox = new Vector3(-0.05, 0, -0.05);
    smoke.maxEmitBox = new Vector3(0.05, 0.05, 0.05);
    // draft: horizontal unit vector away from the walls - smoke drifts into the room instead of cutting
    // hard edges into the corner tiles
    const lean = draft.scale(0.25);
    smoke.direction1 = new Vector3(-0.18, 1, -0.18).addInPlace(lean);
    smoke.direction2 = new Vector3(0.18, 1, 0.18).addInPlace(lean);
    smoke.minEmitPower = 0.18;
    smoke.maxEmitPower = 0.3;
    smoke.minLifeTime = 2.8;
    smoke.maxLifeTime = 4.2;   // dissolves into the room haze before it reaches the player
    // a wide, thin veil that fogs up the room (user feedback: a visible dark column over the fire looked
    // worse). Size gradients are absolute metres: puffs grow from 0.5 m to 4.5 m - only a very low alpha
    // keeps them from veiling the picture dark
    smoke.addSizeGradient(0, 0.5);
    smoke.addSizeGradient(1, 4.5);
    // paper smoke: light grey, thin - it billows out and thins into the room haze
    smoke.addColorGradient(0, new Color4(0.3, 0.29, 0.28, 0));
    smoke.addColorGradient(0.12, new Color4(0.32, 0.31, 0.3, 0));
    smoke.addColorGradient(0.3, new Color4(0.38, 0.37, 0.36, 0.12));
    smoke.addColorGradient(0.55, new Color4(0.5, 0.49, 0.48, 0.1));
    smoke.addColorGradient(1, new Color4(0.58, 0.58, 0.57, 0));
    smoke.minAngularSpeed = -0.4;
    smoke.maxAngularSpeed = 0.4;
    smoke.gravity = draft.scale(0.04).addInPlaceFromFloats(0, -0.03, 0);   // drifts into the room, slows near the top
    smoke.blendMode = ParticleSystem.BLENDMODE_STANDARD;
    smoke.emitRate = 0;
    this.soften(smoke, 0.3, this.smokeLit);
    smoke.start();
    this.smoke = smoke;

    // soot: darker, greyer puffs higher up, out of the top of the pale column - medium grey low, dark grey
    // above; desaturated (no flame tint: lit from the side by the fire it read orange-brown)
    const puff = new DynamicTexture(`T_FireSoot_${name}`, { width: 128, height: 128 }, scene, false);
    {
      const c = puff.getContext();
      c.clearRect(0, 0, 128, 128);
      let seed = 7;
      const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
      // lumpy cloud: overlapping soft blobs inside the circle
      for (let i = 0; i < 18; i++) {
        const a = rnd() * Math.PI * 2, d = rnd() * 30, r = 16 + rnd() * 18;
        const x = 64 + Math.cos(a) * d, y = 64 + Math.sin(a) * d;
        const gr = c.createRadialGradient(x, y, 0, x, y, r);
        for (let k = 0; k <= 8; k++) gr.addColorStop(k / 8, `rgba(255,255,255,${(0.16 * (1 - (k / 8) ** 2) ** 2).toFixed(4)})`);
        c.fillStyle = gr;
        c.fillRect(0, 0, 128, 128);
      }
    }
    puff.hasAlpha = true;
    puff.update();
    const soot = new ParticleSystem(`Fire_${name}_Soot`, 90, scene);
    soot.particleTexture = puff;
    const sootFrom = base.add(new Vector3(0, 0.5, 0)).addInPlace(draft.scale(0.08));   // in front of the open lid
    soot.emitter = sootFrom;
    soot.minEmitBox = new Vector3(-0.05, 0, -0.05);
    soot.maxEmitBox = new Vector3(0.05, 0.08, 0.05);
    soot.direction1 = new Vector3(-0.12, 1, -0.12).addInPlace(draft.scale(0.15));
    soot.direction2 = new Vector3(0.12, 1, 0.12).addInPlace(draft.scale(0.15));
    // hot smoke rises to the ceiling (it stopped at about 1.5 m: nothing above the bin when looking up):
    // fast at first, slowing down; the last stretch fades softly into the ceiling (soft particles)
    const rise = Math.max(0.5, ceilingY - sootFrom.y);
    soot.minEmitPower = 0.32;
    soot.maxEmitPower = 0.42;
    soot.addVelocityGradient(0, 1);
    soot.addVelocityGradient(0.5, 0.55);
    soot.addVelocityGradient(1, 0.2);
    // mean speed factor ~0.55: life so that the puffs just reach the ceiling
    soot.minLifeTime = rise / (0.37 * 0.55) * 0.85;
    soot.maxLifeTime = rise / (0.37 * 0.55) * 1.05;
    soot.minInitialRotation = 0;
    soot.maxInitialRotation = Math.PI * 2;
    soot.minAngularSpeed = -0.35;
    soot.maxAngularSpeed = 0.35;
    // absolute metres: rises as a column, spreads under the ceiling
    soot.addSizeGradient(0, 0.2);
    soot.addSizeGradient(0.3, 0.5);
    soot.addSizeGradient(1, 1.3);
    soot.addColorGradient(0, new Color4(0.34, 0.34, 0.34, 0));
    soot.addColorGradient(0.06, new Color4(0.32, 0.32, 0.32, 0));
    soot.addColorGradient(0.16, new Color4(0.3, 0.3, 0.3, 0.26));
    soot.addColorGradient(0.6, new Color4(0.22, 0.22, 0.22, 0.12));
    soot.addColorGradient(1, new Color4(0.2, 0.2, 0.2, 0));
    soot.gravity = draft.scale(0.025);   // drifts a little into the room
    soot.blendMode = ParticleSystem.BLENDMODE_STANDARD;
    soot.emitRate = 0;
    // tint axis: the column's middle (half way up to the ceiling)
    this.soften(soot, 0.1, this.sootLit, sootFrom.add(new Vector3(0, rise * 0.4, 0)).addInPlace(draft.scale(0.15)));
    soot.start();
    this.soot = soot;

    // smoke collecting under the ceiling (windowless room): big, slow, dark puffs over the bin corner that
    // spread out - fed by the room haze, so they hang on after the fire is out
    const cs = new ParticleSystem(`Fire_${name}_CeilingSmoke`, 40, scene);
    cs.particleTexture = puff;
    cs.emitter = new Vector3(base.x, ceilingY - 0.3, base.z).addInPlace(draft.scale(0.25));
    cs.minEmitBox = new Vector3(-0.35, -0.1, -0.35);
    cs.maxEmitBox = new Vector3(0.35, 0.1, 0.35);
    cs.direction1 = new Vector3(-1, -0.05, -1).addInPlace(draft.scale(0.8));
    cs.direction2 = new Vector3(1, 0.05, 1).addInPlace(draft.scale(0.8));
    cs.minEmitPower = 0.03;
    cs.maxEmitPower = 0.07;
    cs.minLifeTime = 10;
    cs.maxLifeTime = 15;
    cs.minInitialRotation = 0;
    cs.maxInitialRotation = Math.PI * 2;
    cs.minAngularSpeed = -0.08;
    cs.maxAngularSpeed = 0.08;
    cs.addSizeGradient(0, 0.9);
    cs.addSizeGradient(1, 2.4);
    // thin: many big puffs overlap up here, and the player's head is in it
    cs.addColorGradient(0, new Color4(0.3, 0.3, 0.3, 0));
    cs.addColorGradient(0.25, new Color4(0.27, 0.27, 0.27, 0.07));
    cs.addColorGradient(0.75, new Color4(0.25, 0.25, 0.25, 0.06));
    cs.addColorGradient(1, new Color4(0.25, 0.25, 0.25, 0));
    cs.blendMode = ParticleSystem.BLENDMODE_STANDARD;
    cs.emitRate = 0;
    this.soften(cs, 0.35, this.sootLit);
    cs.start();
    this.ceilingSmoke = cs;

    const embers = new ParticleSystem(`Fire_${name}_Embers`, 24, scene);
    embers.particleTexture = blob;
    embers.emitter = base.add(new Vector3(0, 0.08, 0));
    embers.minEmitBox = new Vector3(-0.06, 0, -0.06);
    embers.maxEmitBox = new Vector3(0.06, 0.05, 0.06);
    embers.direction1 = new Vector3(-0.25, 1, -0.25);
    embers.direction2 = new Vector3(0.25, 1, 0.25);
    embers.minEmitPower = 0.35;
    embers.maxEmitPower = 0.7;
    embers.minLifeTime = 0.6;
    embers.maxLifeTime = 1.5;
    embers.minSize = 0.006;
    embers.maxSize = 0.012;
    embers.addColorGradient(0, new Color4(1, 0.8, 0.4, 1));
    embers.addColorGradient(1, new Color4(0.8, 0.2, 0.02, 0));
    embers.gravity = new Vector3(0, -0.15, 0);
    embers.blendMode = ParticleSystem.BLENDMODE_ADD;
    embers.emitRate = 0;
    embers.start();
    this.embers = embers;

  }

  /** Container the flames burn in (world: centre, inner radius): the quads stay inside its wall. */
  setClip(centre: Vector3, radius: number) {
    this.vessel.set(centre.x, centre.z, radius, centre.y);
    // a little inside the wall: the flame edge must not touch it
    // (flames only: the round glows and the smoke column over the rim keep their shape)
    for (const q of this.quads) {
      if (q.kind === "flame") q.mat.setVector4("uClip", new Vector4(centre.x, centre.z, radius * 0.92, 0));
    }
  }

  /** level 0 = out, ~0.25 = glowing remains, 1 = burning. size scales the flames. */
  set(level: number, size: number, instant: boolean, embers = false) {
    this.target = Math.max(0, level);
    this.flameTarget = embers ? 0 : this.target;
    this.size = size;
    if (instant) {
      this.level = this.target;
      this.flame = this.flameTarget;
      this.lightLevel = Math.pow(this.target, 1.6);
    }
  }

  /** 0 = flames, 1 = only glowing embers left: glow and light turn deep red. */
  get redness() { return this.level > 0.003 ? 1 - Math.min(1, this.flame / Math.max(0.2, this.level)) : 0; }

  /** ambient: brightness of the room light 0..1 - smoke is unlit, in the dark it must not glow grey. */
  update(dt: number, ambient = 1) {
    const d = this.target - this.level;
    this.level += Math.sign(d) * Math.min(Math.abs(d), FADE_PER_SECOND * dt);
    // the flames collapse slowly (~3 s) into the ember bed
    const fd = this.flameTarget - this.flame;
    this.flame += Math.sign(fd) * Math.min(Math.abs(fd), (fd > 0 ? FADE_PER_SECOND : 0.3) * dt);
    const ld = Math.pow(this.level, 1.6) - this.lightLevel;
    this.lightLevel += Math.sign(ld) * Math.min(Math.abs(ld), (ld > 0 ? LIGHT_RISE_PER_SECOND : FADE_PER_SECOND) * dt);
    const on = this.level > 0.003;
    // smoke level: a smouldering ember bed smokes nearly as much as the flames (0.66 at embers 0.25),
    // and it keeps smoking a while after the fire is out (~15 s fade)
    const smokeTarget = on ? 0.55 + 0.45 * Math.min(1, this.level) : 0;
    this.smoulder = smokeTarget > this.smoulder ? smokeTarget : Math.max(smokeTarget, this.smoulder - dt * 0.045);
    const smoking = this.smoulder > 0.01;
    this.time += dt;
    const eye = this.scene.activeCamera?.globalPosition;
    for (const q of this.quads) {
      const vis = q.kind === "smoke" ? smoking : q.kind === "flame" ? this.flame > 0.003 : on;
      q.mesh.setEnabled(vis);
      if (!vis) continue;
      this.face(q, eye);
      q.mat.setFloat("uTime", this.time);
      q.mat.setFloat("uLevel", Math.min(1, q.kind === "glow" ? this.lightLevel : q.kind === "smoke" ? this.smoulder : this.flame));
      if (q.kind === "glow") {
        q.mat.setFloat("uRed", this.redness);
        // bare ember bed: the round glow lay over the black heap like a red veil (worst from a distance, where
        // the heap no longer cuts into it) - the glow then comes from the lumps' cracks, this only a hint
        q.mat.setFloat("uLevel", Math.min(1, this.lightLevel) * (1 - 0.85 * this.redness));
      }
      if (q.kind === "smoke") {
        const lit = Math.min(1, 0.03 + 0.95 * ambient);
        q.mat.setColor3("uLit", new Color3(lit, lit * 0.98, lit * 0.96));
        q.mat.setColor3("uWarm", new Color3(0.22, 0.1, 0.03).scale(this.lightLevel * (q.warm ?? 1)));
      }
    }
    this.smoke.emitRate = smoking ? 3 + 9 * this.smoulder : 0;
    // smoke is unlit: its colour is multiplied by the room light plus the flames' light (warm) in the soft
    // particle shader. (textureMask did not darken it: on a white texture it changes nothing - the smoke
    // stayed light grey in the dark and veiled the black ash in the bin.)
    const fl = this.lightLevel;
    this.smokeLit.set(Math.min(1, 0.02 + 0.95 * ambient + 0.5 * fl), Math.min(1, 0.02 + 0.95 * ambient + 0.32 * fl),
      Math.min(1, 0.02 + 0.95 * ambient + 0.18 * fl));
    this.embers.emitRate = this.flame > 0.4 ? 5 * this.flame : 0;
    // soot only from a real fire (the small socket fire does not fill the room)
    this.soot.emitRate = smoking && this.size > 0.6 ? 2 + 6 * this.smoulder : 0;
    if (this.soot.emitRate > 0) this.smoked = true;
    const sl = Math.min(1, 0.03 + 0.95 * ambient + 0.2 * fl);
    this.sootLit.set(sl, sl, sl);
  }

  private readonly tmpF = new Vector3();
  private readonly tmpU = new Vector3();
  private readonly tmpR = new Vector3();

  /** Room haze 0..1 (Fires): keeps the smoke layer under the ceiling fed, also after the fire is out. */
  setHaze(haze: number) {
    this.ceilingSmoke.emitRate = this.smoked ? 1.5 * Math.min(1, haze * 2.5 + 0.5 * this.level) : 0;
  }

  /** Particles drawn with the soft particle shader (fade against the scene depth). */
  private soften(ps: ParticleSystem, fadeDistance: number, lit: Color3, tintAxis?: Vector3) {
    const defines: string[] = [];
    ps.fillDefines(defines, ps.blendMode);
    const effect = this.scene.getEngine().createEffectForParticles("fireSoftParticles", ["uScreen", "uSoft", "uTint", "uLitP", "uEye", "uVessel"], ["uDepth"],
      defines.join("\n"), undefined, undefined, undefined, ps, undefined, "fireSoftParticles");
    ps.setCustomEffect(effect, ps.blendMode);
    ps.onBeforeDrawParticlesObservable.add((e) => {
      if (!e) return;
      const on = this.depthMap !== null;
      if (this.depthMap) e.setTexture("uDepth", this.depthMap);
      e.setFloat2("uScreen", this.screen.x, this.screen.y);
      e.setFloat3("uSoft", on ? 1 : 0, fadeDistance, 0);
      // the current pass's view (main camera or mirror): depth of the column axis
      const az = tintAxis ? Vector3.TransformCoordinates(tintAxis, this.scene.getViewMatrix()).z : 0;
      e.setFloat4("uTint", tintAxis ? 1 : 0, az, 0.3, 0.45);
      e.setColor3("uLitP", lit);
      const eye = this.scene.activeCamera?.globalPosition ?? Vector3.ZeroReadOnly;
      e.setFloat3("uEye", eye.x, eye.y, eye.z);
      e.setVector4("uVessel", this.vessel);
    });
  }

  /** Scene depth for the smoke column's soft edge (null = off, e.g. during the mirror pass). */
  setDepth(depth: Texture | null, width: number, height: number) {
    this.depthMap = depth;
    this.screen.set(width, height);
    for (const q of this.quads) {
      if (q.kind === "glow") continue;
      if (depth) { q.mat.setTexture("uDepth", depth); q.mat.setVector2("uScreen", new Vector2(width, height)); }
      q.mat.setFloat(q.kind === "smoke" ? "uSoft" : "uOcclude", depth ? 1 : 0);
      // with the depth map the shader hides them itself (lid left out of the map: flames and the pale
      // smoke stay in front of the open lid); without it (mirror pass) the normal depth test
      q.mat.depthFunction = depth ? Constants.ALWAYS : 0;
    }
  }

  /** Turns all burning quads towards an eye point (the camera; the reflected camera for the mirror). */
  orient(eye: Vector3) {
    for (const q of this.quads) {
      if (!q.mesh.isEnabled()) continue;
      this.face(q, eye);
      q.mesh.computeWorldMatrix(true);
    }
  }

  /** Quad towards the eye, up = world vertical projected into the view; foreshortened from above. */
  private face(q: Quad, eye: Vector3 | undefined) {
    const mesh = q.mesh;
    mesh.position.copyFrom(this.base).addInPlace(q.off.scale(this.size));
    if (q.kind === "glow") mesh.position.y += GLOW_HEIGHT * this.size;
    if (q.kind === "smoke") mesh.position.y += (q.lift ?? SMOKE_LIFT) * this.size;
    if (!eye) { mesh.scaling.setAll(this.size); return; }
    const f = eye.subtractToRef(mesh.position, this.tmpF).normalize();
    // projected vertical: its length is the cosine of the view's pitch (1 = side view, 0 = straight down)
    const u = this.tmpU.set(-f.x * f.y, 1 - f.y * f.y, -f.z * f.y);
    const side = u.length();
    if (side < 0.05) u.set(1 - f.x * f.x, -f.y * f.x, -f.z * f.x);   // straight down: any horizontal
    u.normalize();
    const r = Vector3.CrossToRef(u, f, this.tmpR).normalize();
    Quaternion.RotationQuaternionFromAxisToRef(r, u, f, mesh.rotationQuaternion!);
    if (q.kind === "glow") {
      // round: no foreshortening; a little towards the eye so the fuel does not cut into it
      mesh.scaling.setAll(this.size);
      mesh.position.addInPlace(f.scale(0.04 * this.size));
      return;
    }
    // foreshortened only a little: seen from above the flames still have to read as tall flames
    mesh.scaling.set(this.size, this.size * (0.7 + 0.3 * side), this.size);
    // a little towards the camera: the bottom edge then lies in front of the fuel, not inside it
    mesh.position.addInPlace(f.scale(0.05 * this.size));
    if (q.kind === "smoke") {
      q.mat.setFloat("uSide", side);
      // the column stands in front of the open lid and the wall corner behind the bin (horizontally towards
      // the eye - along the view it hardly moves on screen): cutting through the lid it showed a hard edge
      const hl = Math.hypot(f.x, f.z);
      if (hl > 0.05) mesh.position.addInPlaceFromFloats(f.x / hl * SMOKE_FRONT * this.size, 0, f.z / hl * SMOKE_FRONT * this.size);
    }
  }

  /** Light this fire wants: steady, follows only the (smoothly fading) level; a small fire (size < 1)
   *  lights with its area. */
  get lightIntensity() {
    return this.burning ? LIGHT_INTENSITY * Math.min(1, this.size * this.size) * this.lightLevel : 0;
  }

  get burning() { return this.level > 0.003; }
  get glow() { return this.level; }
  /** Anything of this fire on screen that reads the scene depth (flames, smoke columns, particles). */
  get active() {
    return this.level > 0.001 || this.smoulder > 0.01 || this.flame > 0.003
      || this.smoke.getActiveCount() + this.soot.getActiveCount() + this.ceilingSmoke.getActiveCount() > 0;
  }
}

/** Point in Blender coordinates -> world, supplied by the viewer. */
export type ToWorld = (b: number[]) => Vector3;

export class Fires {
  private readonly fires = new Map<string, Fire>();
  private readonly light: PointLight;

  constructor(private readonly scene: Scene, private readonly toWorld: ToWorld) {
    // the shared fire light: exists and stays enabled from the start (intensity 0) - see the file comment.
    // It sits at the bin rim over the flames (lightPos; bin spec offset 4 cm, 17 cm up): further off (17 cm
    // into the room, or 30 cm up) it lit the tiles above brighter than the fire itself and did not read as
    // coming from the bin. Moderate intensity and a deep orange keep the near walls from burning out.
    this.light = new PointLight("L_Fire", Vector3.Zero(), scene);
    this.light.diffuse = LIGHT_COLOR.clone();   // own copy: lerped towards ember red in update()
    this.light.specular = LIGHT_COLOR.scale(0.12);   // glossy tiles: strong highlights read as blotches
    this.light.intensity = 0;
    this.light.radius = 0.08;
  }

  /** spec: [bx, by, bz, level, size, lx, ly, lz, cx, cy, r, rim, embers] (Blender: flame base; light offset
   *  from it, default 0.12, 0.12, 0.3; optional container: centre, inner radius, rim height - flames stay
   *  inside its wall; embers 1 = no flames, only the glowing bed). */
  apply(name: string, spec: number[], animate: boolean) {
    let f = this.fires.get(name);
    const level = spec[3] ?? 0;
    if (!f) {
      // created even at level 0 (the "out" visual at game start): everything is built and compiled at load
      const [x, y, z] = spec;
      const [lx, ly, lz] = spec.length >= 8 ? spec.slice(5, 8) : [0.12, 0.12, 0.3];
      const b = this.toWorld([x, y, z]);
      const draft = this.toWorld([x + lx, y + ly, z]).subtract(b);
      draft.y = 0;
      f = new Fire(this.scene, name, b, this.toWorld([x + lx, y + ly, z + lz]), draft.normalize(),
        this.toWorld([x, y, CEILING_Z]).y);
      if (spec.length >= 12) {
        const [cx, cy, r, rim] = spec.slice(8, 12);
        const c = this.toWorld([cx, cy, rim]);
        f.setClip(c, r);
      }
      this.fires.set(name, f);
    }
    f.set(level, spec[4] ?? 1, !animate, (spec[12] ?? 0) > 0.5);
  }

  /** Meshes the fire light must not reach: the fuel it burns in. A few cm from the light, the inverse-square
   *  falloff burnt the darkened paper (and the black char) out to white. Called once at load (changes the
   *  light count of those materials: compile then, not when the fire catches). */
  exclude(meshes: AbstractMesh[]) {
    for (const m of meshes) if (!this.light.excludedMeshes.includes(m)) this.light.excludedMeshes.push(m);
  }

  /** Smoke haze in the room 0..1: builds up while flames burn, hangs on long after. */
  haze = 0;
  private t = 0;

  update(dt: number, ambient: number) {
    let flames = 0;
    let lit: Fire | null = null;
    const w = this.scene.getEngine().getRenderWidth(), h = this.scene.getEngine().getRenderHeight();
    for (const f of this.fires.values()) {
      f.update(dt, ambient);
      f.setDepth(this.depth, w, h);   // every frame: new fires, resized canvas
      flames = Math.max(flames, f.glow);
      if (f.lightIntensity > (lit?.lightIntensity ?? 0)) lit = f;
    }
    // one light for all fires: at the brightest one (in practice only one burns at a time)
    this.t += dt;
    const t = this.t;
    // firelight unrest: smooth, low-frequency, small - never a hard flicker
    const wave = 0.045 * Math.sin(t * 4.6) + 0.03 * Math.sin(t * 11.3 + 1.7) + 0.02 * Math.sin(t * 18.9 + 4.1);
    this.light.intensity = lit ? lit.lightIntensity * (1 + wave * Math.min(1, lit.glow * 1.5)) : 0;
    // an ember bed lights deep red
    if (lit) Color3.LerpToRef(LIGHT_COLOR, EMBER_LIGHT_COLOR, lit.redness, this.light.diffuse);
    if (lit) {
      this.light.position.copyFrom(lit.lightPos).addInPlaceFromFloats(
        0.012 * Math.sin(t * 3.1), 0.008 * Math.sin(t * 5.3 + 0.6), 0.012 * Math.sin(t * 2.7 + 2.2));
    }
    // ~90 s of full fire to fill the room; clears over several minutes (no vent, door shut)
    this.haze = flames > 0.3
      ? Math.min(1, this.haze + dt * 0.011 * flames)
      : Math.max(0, this.haze - dt * 0.003);
    for (const f of this.fires.values()) f.setHaze(this.haze);
  }

  private depth: Texture | null = null;

  /** Camera-space depth map of the main camera (smoke column soft edges); soft = false for other passes. */
  setDepth(depth: Texture | null) { this.depth = depth; }

  /** Some fire, smoke or soot exists: the scene depth map is needed (otherwise it is not rendered). */
  get active() {
    for (const f of this.fires.values()) if (f.active) return true;
    return false;
  }

  /** Soft smoke edges on/off: off while rendering from another camera (the mirror). */
  soft(on: boolean) {
    const e = this.scene.getEngine();
    for (const f of this.fires.values()) f.setDepth(on ? this.depth : null, e.getRenderWidth(), e.getRenderHeight());
  }

  /** Turns every fire towards an eye point (render passes from another viewpoint: the mirror). */
  orient(eye: Vector3) {
    for (const f of this.fires.values()) if (f.burning) f.orient(eye);
  }

  /** Brightest fire level (warm light it adds to the haze). */
  glow() {
    let g = 0;
    for (const f of this.fires.values()) g = Math.max(g, f.glow);
    return g;
  }
}
