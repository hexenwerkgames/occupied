// Screenshot the running viewer from every viewpoint (dev check).
// Usage: node tools/shots.mjs [url] [outDir]
// Needs the dev server running (dotnet run) and a local Edge or Chrome.
import fs from "node:fs";
import path from "node:path";
import puppeteer from "puppeteer-core";

const url = process.argv[2] ?? "http://localhost:5094/";
const outDir = path.resolve(process.argv[3] ?? "shots");
fs.mkdirSync(outDir, { recursive: true });

const browsers = [
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
];
const executablePath = browsers.find((b) => fs.existsSync(b));
if (!executablePath) throw new Error("No Edge/Chrome found");

const browser = await puppeteer.launch({
  executablePath,
  headless: true,
  args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--window-size=1280,720"],
  defaultViewport: { width: 1280, height: 720 },
});
const page = await browser.newPage();
const logs = [];
page.on("console", (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));

page.on("requestfailed", (r) => logs.push(`[requestfailed] ${r.url()}`));
page.on("response", (r) => { if (r.status() >= 400) logs.push(`[http ${r.status()}] ${r.url()}`); });
try {
  await page.goto(url, { waitUntil: "networkidle0", timeout: 120000 });
  await page.waitForFunction(() => window.__toilet?.ready === true, { timeout: 60000 });
} catch (e) {
  console.log("Scene not ready:", e.message);
  console.log(logs.slice(0, 40).join("\n"));
  await page.screenshot({ path: path.join(outDir, "_failed.png") });
  await browser.close();
  process.exit(1);
}
const vps = await page.evaluate(() => window.__toilet.viewpoints);

const settle = (ms) => new Promise((r) => setTimeout(r, ms));
for (const vp of vps) {
  await page.evaluate((n) => window.__toilet.goTo(n), vp);
  await settle(1500);
  await page.screenshot({ path: path.join(outDir, `${vp}.png`) });
}
// Close-ups (Blender coordinates: eye, target, meshes to hide for the shot)
const closeups = {
  closeup_plunger: [[0.85, 0.35, 0.75], [1.19, 0.09, 0.15], []],
  closeup_coin_without_plunger: [[1.05, 0.25, 0.35], [1.2, 0.08, 0.0], ["Plunger_Cup", "Plunger_Stick"]],
  closeup_paper_holder: [[0.85, 0.75, 0.95], [1.0, 1.06, 0.68], []],
  closeup_sink_basin: [[0.98, 0.40, 1.2], [1.12, 0.43, 0.78], []],
};
const setEnabled = (names, on) => page.evaluate((ns, v) => {
  for (const n of ns) window.__toilet.scene.getMeshByName(n)?.setEnabled(v);
}, names, on);
for (const [name, [eye, target, hide]] of Object.entries(closeups)) {
  await setEnabled(hide, false);
  await page.evaluate((e, t) => window.__toilet.lookFrom(e, t), eye, target);
  await settle(800);
  await page.screenshot({ path: path.join(outDir, `${name}.png`) });
  await setEnabled(hide, true);
}

// Light off (only the corridor light under the door)
await page.evaluate(() => window.__toilet.goTo("VP_Center"));
await page.evaluate(() => window.__toilet.setLight(false));
await settle(800);
await page.screenshot({ path: path.join(outDir, `VP_Center_dark.png`) });
await page.evaluate(() => window.__toilet.goTo("VP_DoorGap"));
await settle(800);
await page.screenshot({ path: path.join(outDir, `VP_DoorGap_dark.png`) });

fs.writeFileSync(path.join(outDir, "console.log"), logs.join("\n"));
console.log("viewpoints:", vps.join(", "));
console.log(logs.filter((l) => /error|warn/i.test(l)).slice(0, 20).join("\n"));
await browser.close();
