import { chromium } from 'playwright';
import fs from 'node:fs';
const dir = process.argv[2];
const frames = JSON.parse(fs.readFileSync(`${dir}/frames/frames.json`, 'utf8'));
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 880 }, recordVideo: { dir: `${dir}/video`, size: { width: 1440, height: 880 } } });
const page = await ctx.newPage();
await page.goto(`file://${dir}/page.html`);
for (const f of frames) {
  await page.evaluate(({ src, key, cap }) => new Promise(res => {
    const img = document.getElementById('f');
    document.getElementById('key').textContent = key;
    document.getElementById('cap').textContent = cap;
    img.onload = () => res(); img.src = src;
  }), { src: `file://${dir}/frames/${f.file}`, key: f.key, cap: f.caption });
  await page.waitForTimeout(f.hold * 1000);
}
const video = page.video();
await ctx.close();
await browser.close();
console.log(await video.path());
