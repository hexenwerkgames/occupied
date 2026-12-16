// Loading screen with real progress. Runs before Blazor boots and downloads the two big files (scene bundle,
// room glb) in parallel with the .NET runtime, so the wait is shorter and every byte is counted.
// Progress = bytes of runtime + bundle + room (download share) + scene preparation steps (shader compile).
// API for the app: window.toiletLoader.scene() / room() / prep(f) / done() / fail().
(() => {
  "use strict";
  // a game, not a page: no browser context menu (right click / long press), no dragging images out
  window.addEventListener("contextmenu", (e) => e.preventDefault(), { capture: true });
  window.addEventListener("dragstart", (e) => e.preventDefault(), { capture: true });
  const BOOT_BYTES = 6.5e6;   // estimate: .NET runtime + assemblies (Blazor reports only a percentage)
  const PREP_SHARE = 0.14;    // share of the bar for parsing the room and compiling shaders
  const root = document.getElementById("loader");
  const fill = root?.querySelector(".loader-fill");
  const pct = root?.querySelector(".loader-pct");

  const files = {};          // name -> { loaded, total }
  let prep = 0;              // 0..1, set by the scene
  let prepCreepFrom = -1;    // time when the shader compile started (no byte count there: eased estimate)
  let shown = 0;
  let finished = false;
  const LOCAL = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);

  function download(name, url, estimate) {
    const entry = (files[name] = { loaded: 0, total: estimate });
    const p = (async () => {
      // no-cache = revalidate: a rebuilt bundle / new export is picked up. Not enough on the local dev server:
      // its ETags come from the build manifest made at server start, so a newer export still answers
      // "304 not modified" and the browser keeps the old copy - locally always download afresh.
      const res = await fetch(url, { cache: LOCAL ? "reload" : "no-cache" });
      if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
      const len = Number(res.headers.get("content-length"));
      // with content-encoding the header counts compressed bytes, the stream gives decompressed ones
      if (len > 0 && !res.headers.get("content-encoding")) entry.total = len;
      if (!res.body) {
        const buf = new Uint8Array(await res.arrayBuffer());
        entry.loaded = entry.total = buf.byteLength;
        return buf;
      }
      const reader = res.body.getReader();
      const chunks = [];
      let n = 0;
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        chunks.push(value);
        n += value.byteLength;
        entry.loaded = n;
        if (n > entry.total * 0.98) entry.total = n * 1.02;   // estimate too small: never show "full" early
      }
      entry.loaded = entry.total = n;
      const out = new Uint8Array(n);
      let o = 0;
      for (const c of chunks) { out.set(c, o); o += c.byteLength; }
      return out;
    })();
    p.catch(() => { entry.loaded = entry.total; });   // a failed prefetch: the app falls back to its own load
    return p;
  }

  const sceneBytes = download("scene", "js/scene.js", 8.2e6);
  const roomBytes = download("room", "assets/toilet_room.glb", 9.4e6);

  function bootFraction() {
    const v = getComputedStyle(document.documentElement).getPropertyValue("--blazor-load-percentage");
    const f = parseFloat(v) / 100;
    return Number.isFinite(f) ? Math.min(1, Math.max(0, f)) : 0;
  }

  function target() {
    let loaded = bootFraction() * BOOT_BYTES, total = BOOT_BYTES;
    for (const f of Object.values(files)) { loaded += Math.min(f.loaded, f.total); total += f.total; }
    let p = prep;
    if (prepCreepFrom >= 0) {
      // shader compile: no measurable steps, ease towards (not onto) the end
      const t = (performance.now() - prepCreepFrom) / 1000;
      p = Math.max(p, prep + (0.97 - prep) * (1 - Math.exp(-t / 2.5)));
    }
    return (loaded / total) * (1 - PREP_SHARE) + p * PREP_SHARE;
  }

  function frame() {
    if (!root) return;
    const t = finished ? 1 : Math.min(0.995, target());
    // never backwards, smooth steps (chunks arrive in bursts)
    shown = Math.max(shown, shown + (t - shown) * 0.25);
    if (finished && 1 - shown < 0.002) shown = 1;
    fill.style.transform = `scaleX(${shown.toFixed(4)})`;
    pct.textContent = `${Math.floor(shown * 100)} %`;
    if (finished && shown >= 1) {
      root.classList.add("loader-hidden");
      setTimeout(() => root.remove(), 700);
      return;
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  /** The scene module from the prefetched bytes (one download, always fresh); falls back to a normal import. */
  async function scene() {
    const fallback = () => import(new URL("js/scene.js", document.baseURI).href);
    let bytes;
    try { bytes = await sceneBytes; } catch { return fallback(); }
    let code = new TextDecoder().decode(bytes);
    // the source map is resolved against the blob URL otherwise
    const map = new URL("js/scene.js.map", document.baseURI).href;
    code = code.replace(/\/\/# sourceMappingURL=\S+\s*$/, "") + `\n//# sourceMappingURL=${map}\n`;
    const url = URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
    try { return await import(url); }
    catch { return fallback(); }
    finally { URL.revokeObjectURL(url); }
  }

  window.toiletLoader = {
    scene,
    /** glb bytes, or null: the scene then loads the URL itself. */
    room: () => roomBytes.catch(() => null),
    /** Byte progress of a file the app loads itself (fallback path). */
    progress(name, loaded, total) {
      const f = files[name] ?? (files[name] = { loaded: 0, total: total || 1 });
      if (total > 0) f.total = total;
      f.loaded = loaded;
    },
    /** Scene preparation 0..1; compiling = shaders are being compiled (eased, no steps). */
    prep(f, compiling) {
      prep = Math.max(prep, f);
      if (compiling && prepCreepFrom < 0) prepCreepFrom = performance.now();
    },
    done() { finished = true; },
    fail() { root?.remove(); },
  };
})();
