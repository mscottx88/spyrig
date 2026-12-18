// Exact review frames via the frame-step clock (dev server up):
//   npm --prefix demo run still -- stills match=4:3000
// STEP is the 0-based scene, AT the ms into it.
import { chromium } from '@playwright/test'
import { mkdirSync } from 'node:fs'
const BASE = process.env.BASE ?? 'http://localhost:5181'
const [out, ...shots] = process.argv.slice(2)
mkdirSync(out, { recursive: true })
const b = await chromium.launch({ args: ['--hide-scrollbars'] })
for (const s of shots) {
  const [name, rest] = s.split('=')
  const [step, at] = rest.split(':').map(Number)
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } })
  const errs = []
  p.on('pageerror', (e) => errs.push(e.message))
  await p.addInitScript(() => {
    window.__frameStep = true
  })
  await p.goto(`${BASE}/?present=1&mute=1&step=${step}`, { waitUntil: 'networkidle' })
  await p.evaluate((ms) => window.__frameStepTick(ms), at)
  await p.screenshot({ path: `${out}/${name}.png` })
  if (errs.length) console.log(name, errs)
  await p.close()
}
const p = await b.newPage()
await p.goto(`${BASE}/?present=1&mute=1&paused=1`, { waitUntil: 'networkidle' })
console.log(
  await p.evaluate(() =>
    JSON.stringify({
      wall: window.__deckWall,
      total: window.__deckWall.reduce((a, b) => a + b, 0),
      fx: window.__deckFx,
    }),
  ),
)
await b.close()
