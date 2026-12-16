// Dev check: loading screen progress, start screen, intro (door handle), dialog panel.
// Usage: node tools/intro_shots.mjs [url] [outDir]   (dev server running, local Edge or Chrome)
import fs from "node:fs";
import path from "node:path";
import puppeteer from "puppeteer-core";

const url = process.argv[2] ?? "http://localhost:5094/";
const outDir = path.resolve(process.argv[3] ?? "shots_intro");
fs.mkdirSync(outDir, { recursive: true });
const executablePath = ["C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].find((b) => fs.existsSync(b));
const browser = await puppeteer.launch({
  executablePath, headless: true,
  args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--window-size=1280,720"],
  defaultViewport: { width: 1280, height: 720 },
});
const page = await browser.newPage();
page.on("console", (m) => { if (m.type() === "error" || m.type() === "warn") console.log(`[${m.type()}] ${m.text()}`); });
page.on("pageerror", (e) => console.log(`[pageerror] ${e.message}`));
const settle = (ms) => new Promise((r) => setTimeout(r, ms));

const t0 = Date.now();
await page.goto(url, { waitUntil: "domcontentloaded" });
// sample the bar while loading
const samples = [];
for (let i = 0; i < 600; i++) {
  const s = await page.evaluate(() => document.querySelector(".loader-pct")?.textContent ?? null);
  samples.push(`${((Date.now() - t0) / 1000).toFixed(1)}s ${s}`);
  if (s === null) break;
  if (i === 8) await page.screenshot({ path: path.join(outDir, "1_loading.png") });
  await settle(250);
}
console.log(samples.filter((_, i) => i % 4 === 0).join(" | "));
await page.waitForFunction(() => window.__toilet?.ready === true, { timeout: 60000 });
await settle(800);
await page.screenshot({ path: path.join(outDir, "2_start.png") });
await page.click(".start-button");
await settle(1600);
await page.screenshot({ path: path.join(outDir, "3_intro_line.png") });
await settle(2400 + 700 + 150);
await page.screenshot({ path: path.join(outDir, "4_handle_down.png") });
await settle(2000);
await page.screenshot({ path: path.join(outDir, "5_intro_end.png") });
// action menu on the door
await page.evaluate(() => window.__toilet.pick("door"));
await settle(700);
await page.screenshot({ path: path.join(outDir, "6_menu.png") });
await browser.close();
