// Audio engine: ambient loops (room tone, corridor, running water ...) and one-shot effects (room and UI).
// Every sound is a slot in wwwroot/audio/audio.json; replace the silent placeholder file of a slot with the real
// sound (same name) or point the slot at another file. A missing or broken file stays silent, so the game never
// depends on audio. Everything goes through Web Audio gain nodes (iOS Safari ignores <audio> volume).
// Two buses with their own volume, stored in the browser: "ambient" (loops, incl. radio music from the corridor)
// and "sfx" (room interactions and UI).

type Bus = "ambient" | "sfx";

interface Entry { srcs: string[]; volume: number; vary: number; pitch: number }

const STORE = "toilet.audio";
const BASE = "audio/";
const FADE = 1.5;              // s, ambient fade in / out
const DEFAULTS: Record<Bus, number> = { ambient: 0.7, sfx: 0.8 };

let manifest: { ambient: Record<string, unknown>; sfx: Record<string, unknown> } = { ambient: {}, sfx: {} };
let ctx: AudioContext | null = null;
const buses: Partial<Record<Bus, GainNode>> = {};
const volumes: Record<Bus, number> = { ...DEFAULTS };
const buffers = new Map<string, Promise<AudioBuffer | null>>();
const loops = new Map<string, { gain: GainNode; source: AudioBufferSourceNode | null; level: number }>();
const wanted = new Map<string, number>();     // ambient slot -> level, kept until the browser allows sound
const lastVariant = new Map<string, number>();
const recent: string[] = [];                  // debug: last effects requested

try {
  const stored = JSON.parse(localStorage.getItem(STORE) || "{}") || {};
  for (const bus of ["ambient", "sfx"] as Bus[]) {
    if (Number.isFinite(stored[bus])) volumes[bus] = Math.min(1, Math.max(0, stored[bus]));
  }
} catch { /* storage unavailable */ }

const loaded = fetch(BASE + "audio.json", { cache: "no-cache" })
  .then((r) => (r.ok ? r.json() : null))
  .then((m) => { if (m) manifest = { ambient: m.ambient ?? {}, sfx: m.sfx ?? {} }; })
  .catch(() => { /* no manifest: silent */ });

/** Entry: "file.mp3" | ["a.mp3", "b.mp3"] | { src, volume, vary (pitch spread per play), pitch (fixed rate) } */
function entry(group: "ambient" | "sfx", key: string): Entry | null {
  const e = manifest[group][key] as any;
  if (!e) return null;
  const raw = typeof e === "string" || Array.isArray(e) ? e : e.src;
  const srcs = (Array.isArray(raw) ? raw : raw ? [raw] : []).map((s: string) => BASE + s);
  if (!srcs.length) return null;
  const o = typeof e === "object" && !Array.isArray(e) ? e : {};
  return { srcs, volume: o.volume ?? 1, vary: o.vary ?? 0, pitch: o.pitch > 0 ? o.pitch : 1 };
}

function context(): AudioContext | null {
  if (ctx) return ctx;
  const AC = window.AudioContext ?? (window as any).webkitAudioContext;
  if (!AC) return null;
  ctx = new AC();
  for (const bus of ["ambient", "sfx"] as Bus[]) {
    const g = ctx.createGain();
    g.gain.value = volumes[bus];
    g.connect(ctx.destination);
    buses[bus] = g;
  }
  return ctx;
}

// browsers only allow sound after a user gesture: start then, and bring in the ambience wanted so far
function unlock() {
  const c = context();
  if (!c) return;
  c.resume().then(() => { for (const [k, v] of wanted) ambient(k, v, FADE); }).catch(() => {});
}
for (const ev of ["pointerdown", "keydown", "touchend"]) window.addEventListener(ev, unlock, { capture: true });

function buffer(src: string): Promise<AudioBuffer | null> {
  let p = buffers.get(src);
  if (!p) {
    p = fetch(src)
      .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(r.status)))
      .then((data) => new Promise<AudioBuffer>((ok, fail) => context()!.decodeAudioData(data, ok, fail)))
      .catch(() => null);
    buffers.set(src, p);
  }
  return p;
}

function pick(key: string, srcs: string[]): string {
  if (srcs.length < 2) return srcs[0];
  let i = Math.floor(Math.random() * (srcs.length - 1));
  if (i >= (lastVariant.get(key) ?? -1)) i++;     // never the same variant twice in a row
  lastVariant.set(key, i);
  return srcs[i];
}

/** One-shot effect; gain scales the slot volume (e.g. a splash by its size). */
export function sfx(key: string, gain = 1) {
  recent.push(key);
  if (recent.length > 30) recent.shift();
  const c = context();
  if (!c || c.state !== "running") return;
  loaded.then(async () => {
    const e = entry("sfx", key);
    if (!e) return;
    const buf = await buffer(pick(key, e.srcs));
    if (!buf) return;
    const s = c.createBufferSource();
    s.buffer = buf;
    s.playbackRate.value = e.pitch * (1 + (Math.random() * 2 - 1) * e.vary);
    const g = c.createGain();
    g.gain.value = e.volume * gain;
    s.connect(g).connect(buses.sfx!);
    s.start();
  });
}

/** Ambient loop to a level (0 = fade out and stop); fade in seconds (0 = at once). */
export function ambient(key: string, level: number, fade = FADE) {
  wanted.set(key, level);
  if (level <= 0) wanted.delete(key);
  const c = context();
  if (!c || c.state !== "running") return;
  loaded.then(async () => {
    let l = loops.get(key);
    if (!l) {
      if (level <= 0) return;
      const g = c.createGain();
      g.gain.value = 0;
      g.connect(buses.ambient!);
      l = { gain: g, source: null, level: 0 };
      loops.set(key, l);
      const e = entry("ambient", key);
      const buf = e ? await buffer(e.srcs[0]) : null;
      if (buf && loops.get(key) === l) {
        const s = c.createBufferSource();
        s.buffer = buf;
        s.loop = true;
        s.connect(g);
        s.start(0, Math.random() * buf.duration);    // loops that start together don't phase
        l.source = s;
      }
    }
    const e = entry("ambient", key);
    const target = level * (e?.volume ?? 1);
    const t = c.currentTime;
    l.gain.gain.cancelScheduledValues(t);
    l.gain.gain.setValueAtTime(l.gain.gain.value, t);
    l.gain.gain.linearRampToValueAtTime(target, t + Math.max(0.01, fade));
    l.level = level;
    if (level <= 0) {
      const done = l;
      window.setTimeout(() => {
        if (loops.get(key) !== done || done.level > 0) return;
        try { done.source?.stop(); } catch { /* not started */ }
        done.gain.disconnect();
        loops.delete(key);
      }, (Math.max(0.01, fade) + 0.1) * 1000);
    }
  });
}

/** Fades out every ambient loop (ending, restart). */
export function ambientAllOff(fade = FADE) {
  for (const k of [...wanted.keys(), ...loops.keys()]) ambient(k, 0, fade);
}

export function setVolume(bus: Bus, value: number) {
  volumes[bus] = Math.min(1, Math.max(0, value));
  const g = buses[bus];
  if (g && ctx) g.gain.setTargetAtTime(volumes[bus] * (bus === "ambient" && paused ? 0.33 : 1), ctx.currentTime, 0.05);
  try { localStorage.setItem(STORE, JSON.stringify(volumes)); } catch { /* storage unavailable */ }
}

export function getVolumes(): Record<Bus, number> { return { ...volumes }; }

let paused = false;
/** Pause menu open: the ambience drops to a third (effects keep their level). */
export function pause(on: boolean) {
  paused = on;
  const g = buses.ambient;
  if (g && ctx) g.gain.setTargetAtTime(volumes.ambient * (paused ? 0.33 : 1), ctx.currentTime, 0.15);
}

/** Debug: what is playing / was requested. */
export function audioState() {
  return { state: ctx?.state ?? "none", volumes: { ...volumes }, loops: [...loops].map(([k, l]) => [k, l.level]), recent: [...recent] };
}
