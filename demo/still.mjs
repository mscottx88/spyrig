import { chromium } from 'playwright';
import fs from 'node:fs';
const dir = process.argv[2]; const idx = process.argv.slice(3).map(Number);
const frames = JSON.parse(fs.readFileSync(`${dir}/frames/frames.json`, 'utf8'));
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1440, height: 880 } });
await p.goto(`file://${dir}/page.html`);
for (const i of idx) { const f = frames[i];
  await p.evaluate(({ src, key, cap }) => new Promise(r => { const img = document.getElementById('f');
    document.getElementById('key').textContent = key; document.getElementById('cap').textContent = cap; img.onload = r; img.src = src; }),
    { src: `file://${dir}/frames/${f.file}`, key: f.key, cap: f.caption });
  await p.screenshot({ path: `${dir}/still_${i}.png` }); }
await b.close();
