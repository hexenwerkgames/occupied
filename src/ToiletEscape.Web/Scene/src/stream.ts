// Falling water: the faucet's stream, and what pours over the edge of the broken basin. Runs straight down
// until it meets something (basin, a shard lying in it, the siphon, the flood or the floor) and sprays
// where it lands.
import { Color3, Mesh, Ray, Vector3, VertexBuffer, type AbstractMesh, type Scene } from "@babylonjs/core";
import type { WaterFx } from "./water";

const RINGS = 48;
const SIDES = 10;
const SPLASH_EVERY = 0.03;     // s between droplet bursts
const RIPPLE_EVERY = 0.3;      // s between soft waves running out from where the stream lands
const JET_STRENGTH = 0.0025;   // m: height of the churned-up water round the jet, per unit of impact speed
const CLEAR = new Color3(0.75, 0.8, 0.85);

/** A stream that is not a mesh from Blender: where it starts, how thick, when it runs. */
export interface StreamSource {
  top: Vector3;
  radius: number;
  spread: [number, number];   // world x / z stretch of the cross-section (a sheet over an edge is wide)
  active: () => boolean;
}

export class FaucetStream {
  private top: Vector3;
  private r0: number;
  private basinY: number;      // where the stream ends in the intact sink (Blender: basin floor)
  private bottomY: number;
  private t = 0;
  private splashT = 0;
  private rippleT = 0;
  private jetKey: "room" | "toilet" | "sink" | null = null;   // water this stream is churning up
  private pos = new Float32Array(RINGS * SIDES * 3);
  private nrm = new Float32Array(RINGS * SIDES * 3);
  private spread: [number, number] = [1, 1];

  constructor(private scene: Scene, private mesh: Mesh, private water: WaterFx,
              private colourOf: (mesh: string) => Color3 | undefined, private source?: StreamSource) {
    mesh.computeWorldMatrix(true);
    const bb = mesh.getBoundingInfo().boundingBox;
    const c = bb.centerWorld;
    this.top = source ? source.top.clone() : new Vector3(c.x, bb.maximumWorld.y, c.z);
    this.r0 = source ? source.radius : (bb.maximumWorld.x - bb.minimumWorld.x) / 2;
    if (source) this.spread = source.spread;
    this.basinY = source ? -1 : bb.minimumWorld.y;
    this.bottomY = source ? this.top.y : this.basinY;

    // replace the static cylinder (edit 010) by a tube rebuilt every frame
    const idx: number[] = [];
    const flip = mesh.getWorldMatrix().determinant() < 0;   // the glTF root mirrors: keep faces outward
    for (let i = 0; i < RINGS - 1; i++) {
      for (let j = 0; j < SIDES; j++) {
        const a = i * SIDES + j, b = i * SIDES + (j + 1) % SIDES, c2 = a + SIDES, d = b + SIDES;
        if (flip) idx.push(a, b, c2, b, d, c2);
        else idx.push(a, c2, b, b, c2, d);
      }
    }
    mesh.setVerticesData(VertexBuffer.PositionKind, this.pos, true);
    mesh.setVerticesData(VertexBuffer.NormalKind, this.nrm, true);
    mesh.removeVerticesData(VertexBuffer.UVKind);
    mesh.setIndices(idx);
  }

  /** First thing under the stream: height and mesh. */
  private probe(): { y: number; mesh: AbstractMesh | null } {
    const ray = new Ray(new Vector3(this.top.x, this.top.y - 0.02, this.top.z), new Vector3(0, -1, 0), 3);
    const hit = this.scene.pickWithRay(ray, (m) =>
      m !== this.mesh && m.isEnabled() && m.isVisible && m.isPickable && m.visibility > 0);
    let y = hit?.hit && hit.pickedPoint ? hit.pickedPoint.y : 0;
    let mesh = hit?.pickedMesh ?? null;
    // intact basin: the ray finds the drain hole - the water lands on the basin floor around it
    if (!this.source && this.scene.getMeshByName("Sink")?.isEnabled() && y < this.basinY) {
      y = this.basinY;
      mesh = this.scene.getMeshByName("Sink");
    }
    return { y, mesh };
  }

  /** Slot in the water's jet list: the faucet's own stream 0, the overflow over the basin edge 1. */
  private get jetSlot() { return this.source ? 1 : 0; }

  private setJet(key: "room" | "toilet" | "sink" | null, x = 0, z = 0, radius = 0, strength = 0) {
    if (this.jetKey && this.jetKey !== key) this.water.setJet(this.jetKey, this.jetSlot, 0, 0, 0, 0);
    if (key) this.water.setJet(key, this.jetSlot, x, z, radius, strength);
    this.jetKey = key;
  }

  update(dt: number) {
    if (this.source) {
      const on = this.source.active();
      if (on !== this.mesh.isEnabled()) { this.mesh.setEnabled(on); this.bottomY = this.top.y; }
    }
    if (!this.mesh.isEnabled()) { if (this.jetKey) this.setJet(null); return; }
    this.t += dt;
    const { y, mesh } = this.probe();
    // a new obstacle cuts the stream at once; when one goes away the water needs a moment to fall further
    this.bottomY = y > this.bottomY ? y : this.bottomY + (y - this.bottomY) * Math.min(1, dt * 12);
    const len = Math.max(0.01, this.top.y - this.bottomY);
    this.build(len);
    this.splash(len, mesh, dt);
  }

  private build(len: number) {
    const inv = this.mesh.getWorldMatrix().clone().invert();
    const p = new Vector3(), n = new Vector3(), lp = new Vector3(), ln = new Vector3();
    for (let i = 0; i < RINGS; i++) {
      const s = (i / (RINGS - 1)) * len;
      const k = Math.min(1, s / 0.8);
      // a steady jet looks like a solid glass rod: straight, constant, no sway (all the life is at the bottom)
      const ox = 0, oz = 0;
      const r = this.r0 * (1 - 0.15 * k);
      for (let j = 0; j < SIDES; j++) {
        const a = (j / SIDES) * Math.PI * 2;
        n.set(Math.cos(a), 0, Math.sin(a));
        p.set(this.top.x + ox + n.x * r * this.spread[0], this.top.y - s, this.top.z + oz + n.z * r * this.spread[1]);
        Vector3.TransformCoordinatesToRef(p, inv, lp);
        Vector3.TransformNormalToRef(n, inv, ln);
        ln.normalize();
        const o = (i * SIDES + j) * 3;
        this.pos[o] = lp.x; this.pos[o + 1] = lp.y; this.pos[o + 2] = lp.z;
        this.nrm[o] = ln.x; this.nrm[o + 1] = ln.y; this.nrm[o + 2] = ln.z;
      }
    }
    this.mesh.updateVerticesData(VertexBuffer.PositionKind, this.pos);
    this.mesh.updateVerticesData(VertexBuffer.NormalKind, this.nrm);
    this.mesh.refreshBoundingInfo();
  }

  private splash(len: number, mesh: AbstractMesh | null, dt: number) {
    const name = mesh?.name ?? "";
    const isWater = /Water/.test(name);
    const key = name.startsWith("Floor_Water") ? "room" : name === "Toilet_Water" ? "toilet" : "sink";
    // impact zone a few stream widths wide (a sheet over the basin edge is wider than the faucet's jet)
    const jetR = Math.min(0.1, Math.max(0.035, this.r0 * Math.max(this.spread[0], this.spread[1]) * 5));
    const f = Math.min(2, Math.max(0.6, Math.sqrt(2 * 9.81 * len) / 2));   // impact speed / 2 m/s
    const at = new Vector3(this.top.x, this.bottomY + 0.002, this.top.z);
    // drops that land back in a basin end there instead of falling through the porcelain
    const floor = /^(Sink$|Sink_Broken|Sink_Clog|Sink_Water|MirrorFall)/.test(name) ? this.bottomY - 0.004 : undefined;
    this.splashT = Math.min(this.splashT + dt, SPLASH_EVERY * 3);
    while (this.splashT >= SPLASH_EVERY) {
      this.splashT -= SPLASH_EVERY;
      if (isWater) {
        // into water: water sloshing up all round the jet (fat drops, low), fine spray thrown higher and further
        const col = this.colourOf(name) ?? CLEAR;
        this.water.splash(at, 6, jetR * 0.6, [0.25 * f, 0.55 * f], [0.15 * f, 0.45 * f], col, [0.0018, 0.0038], floor, true);
        this.water.splash(at, 4, this.r0 * 1.6, [0.4 * f, 1.0 * f], [0.2 * f, 0.6 * f], col, [0.0009, 0.0022], floor, false);
      } else {
        // onto something hard (basin, shard, pipe, floor): spray bouncing outwards, low and wide
        this.water.splash(at, 8, this.r0 * 1.8, [0.25 * f, 0.8 * f], [0.35 * f, 0.9 * f], CLEAR,
                          [0.0008, 0.0018], floor, false);
        this.water.splash(at, 3, this.r0 * 1.2, [0.7 * f, 1.3 * f], [0.15 * f, 0.4 * f], CLEAR,
                          [0.0008, 0.0016], floor, false);
      }
    }
    if (isWater) {
      this.setJet(key, at.x, at.z, jetR, JET_STRENGTH * f);
      // now and then a soft, long wave running outwards (a dense train of short rings looked like a fingerprint)
      this.rippleT += dt;
      if (this.rippleT >= RIPPLE_EVERY) {
        this.rippleT = 0;
        this.water.ripple(key, at.x, at.z, "wade", 0.35 + 0.15 * f);
      }
    } else if (this.jetKey) this.setJet(null);
  }
}
