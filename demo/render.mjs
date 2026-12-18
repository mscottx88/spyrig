// Film film/film.cast (film.py) in xterm.js, frame by frame, into film/film.mp4 (silent; scripts/mix.py adds the sound).
//   node render.mjs                  the whole film, WORKERS (4) browsers at once
//   node render.mjs --stills 3,8.5   PNGs at those seconds into film/stills/
import { chromium } from '@playwright/test'
import { spawn, spawnSync } from 'node:child_process'
import { once } from 'node:events'
import { mkdirSync, readFileSync, writeFileSync, rmSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
const DIR = dirname(fileURLToPath(import.meta.url)), OUT = join(DIR, 'film'), FFMPEG = join(DIR, '.tools', 'ffmpeg')
const film = JSON.parse(readFileSync(join(OUT, 'film.json'), 'utf8'))
const events = readFileSync(join(OUT, 'film.cast'), 'utf8').split('\n').filter(Boolean).slice(1).map(l => JSON.parse(l))
  .filter(e => e[1] === 'o')
const FPS = film.fps, N = Math.floor(film.secs * FPS)

async function open() {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  page.on('pageerror', e => { throw e })
  await page.goto(`file://${DIR}/film.html`)
  const size = await page.evaluate(f => setup(f), film)
  if (size.w > 1900 || size.h > 985) throw new Error(`the terminal does not fit: ${JSON.stringify(size)}`)
  let i = 0
  const upTo = t => { let s = ''; while (i < events.length && events[i][0] <= t + 1e-6) s += events[i++][2]; return s }
  return { browser, page, step: t => page.evaluate(([t, o]) => show(t, o), [t, upTo(t)]), size }
}

async function segment(n, from, to) {
  const { browser, page, step } = await open(), file = join(OUT, `seg-${n}.mp4`)
  const ff = spawn(FFMPEG, ['-y', '-v', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', FPS, '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', FPS, file], { stdio: ['pipe', 'inherit', 'inherit'] })
  const done = once(ff, 'close')
  for (let f = from; f < to; f++) {
    await step(f / FPS)
    const jpg = await page.screenshot({ type: 'jpeg', quality: 96 })
    if (!ff.stdin.write(jpg)) await once(ff.stdin, 'drain')
    if ((f - from) % 300 === 0) console.log(`segment ${n}: ${f - from}/${to - from}`)
  }
  ff.stdin.end()
  const [code] = await done
  await browser.close()
  if (code) throw new Error(`ffmpeg failed on segment ${n}`)
  return file
}

const at = process.argv.indexOf('--stills')
if (at > 0) {
  mkdirSync(join(OUT, 'stills'), { recursive: true })
  const { browser, page, step, size } = await open()
  console.log(size)
  for (const t of process.argv[at + 1].split(',').map(Number).sort((a, b) => a - b)) {
    await step(t)
    await page.screenshot({ path: join(OUT, 'stills', `${String(t).padStart(6, '0')}.png`) })
  }
  await browser.close()
} else {
  const W = Number(process.env.WORKERS ?? 4)
  const files = await Promise.all([...Array(W).keys()].map(n => segment(n, Math.floor(N * n / W), Math.floor(N * (n + 1) / W))))
  writeFileSync(join(OUT, 'segs.txt'),   // names beside it: no absolute path in the tree
    files.map((_, n) => `file 'seg-${n}.mp4'`).join('\n'))
  const r = spawnSync(FFMPEG, ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', join(OUT, 'segs.txt'), '-c', 'copy', join(OUT, 'film.mp4')], { stdio: 'inherit' })
  if (r.status) process.exit(1)
  for (const f of [...files, join(OUT, 'segs.txt')]) rmSync(f)
  console.log(`film.mp4: ${N} frames at ${FPS} fps`)
}
