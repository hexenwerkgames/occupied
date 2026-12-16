// Wet hands: after touching water, every touch of a UI button leaves beading drops on the screen.
// Drops are plain DOM elements in an overlay that ignores the pointer: a radial gradient (highlight top left,
// darker rim bottom right) plus backdrop-filter, so whatever lies beneath looks lensed. Big drops slide down a
// little and stretch, then all shrink and fade (evaporate). No blinking.
// Wetness dries over time and with every touch; dirty toilet water leaves brownish drops.

import * as audio from "./audio";

const DRY_SECONDS = 75;        // wetness falls to ~37 % in this time
const TOUCH_USE = 0.14;        // each wet touch wipes off some water
const MIN_LEVEL = 0.06;
const MAX_DROPS = 120;       // incl. the tiny droplets runs leave behind
const UI = "button, .hud-dialog, .slot, .pad";

let level = 0;
let lastT = performance.now();
let tint: [number, number, number] | null = null;   // null = clear water
let layer: HTMLDivElement | null = null;
let onFirstTouch: (() => void) | null = null;
let touched = false;

function dry() {
  const now = performance.now();
  level *= Math.exp(-(now - lastT) / 1000 / DRY_SECONDS);
  lastT = now;
}

/** Hands get wet (level 0..1); colour: water tint 0..1 (brown toilet water) or null for clear water. */
export function setWet(value: number, color: number[] | null = null) {
  dry();
  level = Math.max(level, Math.min(1, value));
  tint = color && color.length >= 3 ? [color[0], color[1], color[2]] : null;
}

export function wetLevel() { dry(); return level; }

/** Called once, on the first wet UI touch (the player comments on it). */
export function onFirstWetTouch(cb: () => void) { onFirstTouch = cb; }

function ensureLayer(): HTMLDivElement {
  if (layer) return layer;
  layer = document.createElement("div");
  layer.className = "wet-layer";
  document.body.appendChild(layer);
  return layer;
}

function dropStyle(size: number, h = size * 0.9, col: [number, number, number] | null = tint): string {
  // a lens like rain on a window: nearly clear (backdrop-filter does the refraction), a small glint top left,
  // light gathered on the opposite inner edge, a faint dark rim. Toilet water: a tinted body on top.
  const [r, g, b] = col ? col.map((c) => Math.round(Math.min(1, c * 2.4) * 255)) : [235, 243, 250];
  const body = col ? 0.32 : 0.0;
  const k = size / 12;
  return `width:${size}px;height:${h}px;` +
    `background:radial-gradient(circle at 66% 76%, rgba(255,255,255,0.28) 0, rgba(255,255,255,0) 40%),` +
    ` radial-gradient(circle at 50% 50%, rgba(${r},${g},${b},${body}) 60%, rgba(${r},${g},${b},${body + 0.08}) 100%);` +
    `box-shadow: inset ${1.3 * k}px ${1.5 * k}px ${1.2 * k}px rgba(255,255,255,0.5),` +
    ` inset ${-1 * k}px ${-1.3 * k}px ${1.8 * k}px rgba(0,0,0,0.12),` +
    ` ${0.4 * k}px ${1 * k}px ${1.2 * k}px rgba(0,0,0,0.14);`;
}

/** The UI surface a drop sits on and runs down (it moves and vanishes with it). */
const PANELS = [".hud-menu", ".settings", ".hud-dialog", ".hud-inventory", ".hud-pad", ".hud-settings", ".hud-back"];

function surfaceOf(target: Element): Element {
  // the whole panel, not the button inside it: drops run across the buttons down to the panel's edge
  for (const sel of PANELS) { const p = target.closest(sel); if (p) return p; }
  return target;
}

interface Drop {
  el: HTMLDivElement;
  host: Element;
  x: number; y: number;        // centre, relative to the host's top left
  size: number;
  runs: boolean;               // big drops run down in jerks, small ones stay
  col: [number, number, number] | null;   // water colour (null = clear)
  v: number;                   // px/s while sliding
  hold: number;                // s until the next slide
  slide: number;               // s left of the current slide
  trail: number;               // px slid since the last left-behind droplet
  age: number; life: number;   // s
  drip: number;                // s the drop bulges at the lower edge before it falls (-1: not there yet)
  fall: number;                // px/s once it has let go (0: still on the surface)
  rect: DOMRect;               // last known screen rect of the host (kept when the panel closes)
  vx: number; vy: number;      // splash: thrown outwards from the tap, quickly braked
  squash: boolean;             // the tapped drop lands flattened and bounces back
  // character: every drop runs its own way
  vmax: number; accel: number; // px/s, px/s²
  drift: number;               // px/s sideways while sliding (some run slanted)
  wobble: number;              // px/s random sideways jitter
  pause: number;               // scales the stops between runs
  trailGap: number;            // px between left-behind droplets
  aspect: number;              // width / height at rest
}

const rnd = (a: number, b: number) => a + Math.random() * (b - a);

/** Irregular outline: no two drops have the same shape. */
function blobRadius(): string {
  const p = () => Math.round(rnd(40, 60));
  return `${p()}% ${p()}% ${p()}% ${p()}% / ${p()}% ${p()}% ${p()}% ${p()}%`;
}

const drops: Drop[] = [];
let running = false;

function addDrop(host: Element, rect: DOMRect, x: number, y: number, size: number, runs: boolean, life: number,
                 vx = 0, vy = 0, squash = false, hold = 0.15 + Math.random() * 0.5,
                 col: [number, number, number] | null = tint) {
  const layer = ensureLayer();
  while (drops.length >= MAX_DROPS) { drops.shift()!.el.remove(); }
  const el = document.createElement("div");
  el.className = "wet-drop";
  el.style.cssText = dropStyle(size, size * 0.9, col);
  el.style.borderRadius = blobRadius();   // after cssText, which would reset it
  layer.appendChild(el);
  drops.push({ el, host, x, y, size, runs, col, v: 0, hold, slide: 0, trail: 0, age: 0, life, drip: -1, fall: 0,
               rect, vx, vy, squash,
               vmax: rnd(120, 420), accel: rnd(500, 1400), drift: (Math.random() < 0.35 ? rnd(-45, 45) : rnd(-8, 8)),
               wobble: rnd(6, 40), pause: rnd(0.4, 1.8), trailGap: rnd(6, 26), aspect: rnd(0.85, 1.15) });
  if (!running) { running = true; lastFrame = performance.now(); requestAnimationFrame(frame); }
}

let lastFrame = 0;
function frame(now: number) {
  const dt = Math.min(0.05, (now - lastFrame) / 1000);
  lastFrame = now;
  for (let i = drops.length - 1; i >= 0; i--) {
    const d = drops[i];
    d.age += dt;
    // the panel closed (menu action chosen): the drop stays where it was on the screen and runs on there
    if (d.host.isConnected) {
      const live = d.host.getBoundingClientRect();
      if (live.width > 0) d.rect = live;
    }
    const r = d.rect;
    if (d.age >= d.life) { d.el.remove(); drops.splice(i, 1); continue; }
    if (d.vx || d.vy) {
      const k = Math.exp(-16 * dt);
      d.x += d.vx * dt;
      d.y += d.vy * dt;
      d.vx *= k;
      d.vy *= k;
      if (Math.abs(d.vx) + Math.abs(d.vy) < 4) { d.vx = 0; d.vy = 0; }
    }
    const bottom = r.height - d.size * 0.45;          // lower edge of its surface
    if (d.fall > 0) {
      // let go: falls off the panel with gravity, stretches, fades out quickly and is gone
      d.fall += 2200 * dt;
      d.y += d.fall * dt;
      const below = d.y - bottom;
      const fallFade = Math.max(0, 1 - below / 70);
      if (fallFade <= 0 || r.top + d.y > window.innerHeight + 20) { d.el.remove(); drops.splice(i, 1); continue; }
      const w = d.size * 0.8, h = d.size * (1.2 + Math.min(1, below / 30));
      d.el.style.width = `${w}px`;
      d.el.style.height = `${h}px`;
      d.el.style.transform = `translate(${r.left + d.x - w / 2}px, ${r.top + d.y - h / 2}px)`;
      d.el.style.opacity = `${fallFade}`;
      continue;
    }
    if (d.runs && d.y >= bottom) {
      // at the edge: gathers a moment, then drips off
      if (d.drip < 0) d.drip = 0.15 + Math.random() * 0.35;
      else if ((d.drip -= dt) <= 0) d.fall = 60;
    }
    if (d.runs && d.y < bottom) {
      if (d.slide > 0) {
        // stick-slip like rain on glass: a quick run, a stop, the next run
        d.slide -= dt;
        d.v = Math.min(d.v + d.accel * dt, d.vmax);
        const dy = d.v * dt;
        d.y = Math.min(bottom, d.y + dy);
        d.x += (d.drift + (Math.random() - 0.5) * d.wobble) * dt;
        d.trail += dy;
        if (d.trail > d.trailGap * rnd(0.7, 1.3)) {
          d.trail = 0;
          if (drops.length < MAX_DROPS) addDrop(d.host, d.rect, d.x + (Math.random() - 0.5) * 2, d.y - d.size * 0.6,
                                                 1.6 + Math.random() * 1.8, false, 2.5 + Math.random() * 3,
                                                 0, 0, false, 0, d.col);
          d.size *= 0.97;                               // it loses water on the way
        }
      } else if ((d.hold -= dt) <= 0) {
        d.slide = rnd(0.05, 0.4);
        d.hold = rnd(0.05, 0.8) * d.pause;
        d.v = rnd(20, 70);
        if (Math.random() < 0.3) d.drift = -d.drift * rnd(0.3, 1);   // changes direction now and then
      }
    }
    const moving = d.slide > 0 && d.runs && d.y < bottom;
    const bulge = d.drip >= 0 ? 1.15 : 1;
    const fade = Math.min(1, (d.life - d.age) / 1.5);   // evaporates at the end
    const shrink = 0.45 + 0.55 * fade;
    const sq = d.squash ? Math.exp(-d.age * 9) * Math.cos(d.age * 26) : 0;   // lands flat, wobbles round
    const w = d.size * shrink * d.aspect * (moving ? 0.88 : 1) * (1 + 0.5 * sq);
    const h = d.size * shrink * (moving ? 1.25 : 0.9) * bulge * (1 - 0.4 * sq);
    d.el.style.width = `${w}px`;
    d.el.style.height = `${h}px`;
    d.el.style.transform = `translate(${r.left + d.x - w / 2}px, ${r.top + d.y - h / 2}px)`;
    d.el.style.opacity = `${Math.min(1, d.age / 0.08) * fade}`;
  }
  if (drops.length) requestAnimationFrame(frame);
  else running = false;
}

function spawn(target: Element, x: number, y: number, strength: number) {
  const host = surfaceOf(target);
  const r = host.getBoundingClientRect();
  const cx = x - r.left, cy = y - r.top;
  // the tap: one big drop lands flattened and sits a moment before it starts to run ...
  const size = (8 + 8 * strength) * rnd(0.7, 1.35);
  addDrop(host, r, cx, cy, size, true, rnd(6, 12), 0, 0, true, rnd(0.3, 1.1));
  // sometimes a second, smaller runner beside it
  if (Math.random() < 0.45 * strength) {
    const a = rnd(0, Math.PI * 2);
    addDrop(host, r, cx + Math.cos(a) * size * 0.9, cy + Math.sin(a) * size * 0.6, size * rnd(0.5, 0.8), true,
            rnd(5, 10), 0, 0, true, rnd(0.2, 1.4));
  }
  // ... and splashes: a ring of droplets thrown outwards, more of them the wetter the finger
  const n = Math.round(5 + 9 * strength);
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + Math.random() * 0.6;
    const speed = 90 + Math.random() * 230 * strength;
    const s = 1.5 + Math.random() * (i % 4 === 0 ? 5 : 2.5);
    addDrop(host, r, cx + Math.cos(a) * size * 0.4, cy + Math.sin(a) * size * 0.4, s, s > 5,
            2.5 + Math.random() * 3.5, Math.cos(a) * speed, Math.sin(a) * speed * 0.8);
  }
}

/**
 * Splashed in the face (plunger): drops land all over the screen - the screen itself is the wet surface
 * (the full-screen layer is their host), they run down and drip off its lower edge. strength 0..1.
 */
export function screenSplash(strength: number, color: number[] | null = null) {
  const host = ensureLayer();
  const r = host.getBoundingClientRect();
  const col: [number, number, number] | null = color && color.length >= 3 ? [color[0], color[1], color[2]] : null;
  const n = Math.round(6 + 16 * strength);
  for (let i = 0; i < n; i++) {
    // not all at once: a spray arrives over a fraction of a second
    setTimeout(() => {
      const x = rnd(0.04, 0.96) * r.width, y = rnd(0.02, 0.85) * r.height;
      const big = Math.random() < 0.35;
      const size = big ? rnd(18, 38) : rnd(5, 13);
      addDrop(host, r, x, y, size, size > 8, rnd(5, 12), 0, 0, true, rnd(0.2, 1.6), col);
      // a few droplets thrown off around the bigger ones
      if (big) for (let k = 0; k < 4; k++) {
        const a = rnd(0, Math.PI * 2), sp = rnd(80, 260);
        addDrop(host, r, x, y, rnd(1.5, 4), false, rnd(2, 4), Math.cos(a) * sp, Math.sin(a) * sp * 0.8,
                false, 0, col);
      }
    }, Math.random() * 280);
  }
  // the face is wet too: UI touches leave drops afterwards
  setWet(Math.max(level, 0.5 * strength + 0.3), col);
}

function touchAt(target: Element, x: number, y: number) {
  dry();
  if (level < MIN_LEVEL) return;
  spawn(target, x, y, level);
  audio.sfx("ui_wet_touch", 0.4 + 0.6 * level);
  level = Math.max(0, level - TOUCH_USE);
  if (!touched) { touched = true; onFirstTouch?.(); }
}

function centre(el: Element | null): [number, number] | null {
  if (!el) return null;
  const r = el.getBoundingClientRect();
  return [r.left + r.width * (0.35 + Math.random() * 0.3), r.top + r.height * (0.35 + Math.random() * 0.3)];
}

// pointer: drops where the finger / cursor touched a button
document.addEventListener("pointerdown", (e) => {
  const t = (e.target as Element | null)?.closest?.(UI);
  if (t) touchAt(t, e.clientX, e.clientY);
}, { capture: true });

// keyboard: drops on the button the key presses
document.addEventListener("keydown", (e) => {
  if (e.repeat) return;
  let el: Element | null = null;
  if (/^[1-9]$/.test(e.key)) el = document.querySelectorAll(".menu-action")[Number(e.key) - 1] ?? null;
  else if (e.key === "Enter") el = document.querySelector(".menu-action.focused, .menu-close.focused") ?? document.querySelector(".hud-dialog");
  const p = centre(el);
  if (el && p) touchAt(el, p[0], p[1]);
}, { capture: true });
