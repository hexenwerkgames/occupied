// Screenshots of the water effects (dev check): plunger splash, brush stir, wading and turning in the flood.
// Usage: node tools/water_shots.mjs [url] [outDir]   (dev server running)
import fs from "node:fs";
import path from "node:path";
import puppeteer from "puppeteer-core";

const url = process.argv[2] ?? "http://localhost:5094/";
const outDir = path.resolve(process.argv[3] ?? "shots_water");
fs.mkdirSync(outDir, { recursive: true });
const executablePath = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe"].find((b) => fs.existsSync(b));
const browser = await puppeteer.launch({ executablePath, headless: true,
  args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--window-size=1280,720"],
  defaultViewport: { width: 1280, height: 720 } });
const page = await browser.newPage();
const logs = [];
page.on("console", (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));
await page.goto(url, { waitUntil: "networkidle0", timeout: 120000 });
await page.waitForFunction(() => window.__toilet?.ready === true, { timeout: 60000 });
const settle = (ms) => new Promise((r) => setTimeout(r, ms));
const shot = (n) => page.screenshot({ path: path.join(outDir, `${n}.png`) });
const T = (f, ...a) => page.evaluate(f, ...a);

// toilet: lid and seat open, look into the bowl
await T(() => window.__toilet.applyVisual({ open: ["Toilet_Lid"] }, false));
await T(() => window.__toilet.lookFrom([0.65, 0.25, 1.15], [0.65, 0.8, 0.36]));
await settle(800);
await T(() => window.__toilet.applyVisual({ plunge: ["ToiletPlunger"] }, true));
for (const [i, ms] of [[0, 180], [1, 200], [2, 250], [3, 300], [4, 450], [5, 200], [6, 150], [7, 250]]) {
  await settle(ms);
  await shot(`plunge_${i}`);
}
await settle(1500);
await T(() => window.__toilet.applyVisual({ plunge: ["ToiletBrushStir"] }, true));
for (const i of [0, 1, 2]) { await settle(300); await shot(`stir_${i}`); }

// flood: room water 35 cm, walk and turn
await settle(1500);
await T(() => { window.__toilet.setLevel("Floor_Water", 1.35); window.__toilet.goTo("VP_Center"); });
await settle(2500);
await shot("flood_still");
const vps = await T(() => window.__toilet.viewpoints);
const other = vps.find((v) => v !== "VP_Center" && !/Lid|Vent|Gap/.test(v)) ?? vps[0];
await T((n) => window.__toilet.walkTo(n), other);
await settle(450);
await shot("flood_walk");
await settle(600);
await T(() => window.__toilet.turn(1));
await settle(400);
await shot("flood_turn");
await T(() => window.__toilet.pick("floor_water"));
await settle(500);
await shot("flood_reach");

fs.writeFileSync(path.join(outDir, "console.log"), logs.join("\n"));
console.log(logs.filter((l) => /error|warn|fail/i.test(l)).slice(0, 20).join("\n"));
await browser.close();
