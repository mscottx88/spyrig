// From an earlier demo film's engine (frame-capture.mjs, same owner); unchanged below this line.
/**
 * Frame-stepped capture for `record.mjs` ( the real-time
 * capture was "way too choppy to enjoy").
 *
 * WHY. Playwright's `recordVideo` films in real time, and headless Chromium
 * rasterises in software: the neon acts cost several hundred ms a frame, so the
 * screencast kept ~9–15 of every 30 frames. Here time does not run on its own.
 * Each page gets a paused fake clock (`page.clock`), and every video frame is
 * "advance the clock exactly 1/FPS, let React commit, screenshot". A slow frame
 * takes longer to MAKE but cannot be dropped, so the film plays at a true FPS.
 *
 * WHY IN CHUNKS, IN PARALLEL. The deck cuts hard between scenes (one scene is
 * rendered at a time, advanced when its played time reaches `wallMs`), and a
 * scene is a pure function of its own played time. So scene N filmed from its
 * deep link (`?step=N`) is the same picture as scene N reached by playing
 * through, and a chunk that starts mid-scene only has to move the scene's
 * clock to its first frame (one `__frameStepTick`, exact). The chunks are
 * filmed by several browsers at once, each into its own segment, then joined
 * with a stream copy.
 *
 * ⚠ THE DECK'S CLOCK IS DRIVEN DIRECTLY (`__frameStepTick`, `useClock.ts`),
 * not by the fake clock's animation frames: those land on a 16 ms grid, so at
 * 60 fps the scene would step 16 ms most frames and 32 ms now and then.
 *
 * ⚠ CSS ANIMATIONS (the CRT drift and flicker, the departed static, a few app
 * pulses) run on the compositor's REAL clock, which the fake clock does not
 * touch. They are pinned to the fake clock every frame via the Web Animations
 * API (`__syncAnims`), or they would race ahead at the real speed of the
 * render.
 */
import { chromium } from '@playwright/test'
import { spawn } from 'node:child_process'
import { createHash } from 'node:crypto'
import { once } from 'node:events'
import { existsSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

/** Lead-in on the fake clock before the page loads (it may not start at 0). */
const T0 = 1_000
/**
 * Film per chunk: short enough to share the long scenes between browsers.
 * `CHUNK_MS=` overrides it for a seam test (film the same frames through
 * other chunk boundaries and compare); the fingerprint includes it.
 */
const CHUNK_MS = Number(process.env.CHUNK_MS ?? 8_000)
/** Unfilmed frames a mid-scene chunk runs before its first one (see filmChunk). */
const PRE_ROLL_MS = 1_500

/**
 * RESUMABLE. A chunk is finished when `seg-NN-FROM.mp4` AND its sidecar
 * `seg-NN-FROM.json` (frame count + beat log) both exist; the segment is filmed
 * to a `.tmp.mp4` and renamed, and the sidecar is written last, so a crash can
 * never leave a half-chunk that looks finished. A rerun skips every finished
 * chunk whose fingerprint still matches (settings + the served build + the
 * deck's own lengths), and re-films the rest. The caller removes the segments
 * once the final mp4 is made (`cleanSegments`); `RESUME=0` starts afresh.
 */
const segName = (scene, from) =>
  `seg-${String(scene).padStart(2, '0')}-${String(from).padStart(6, '0')}`

/** Removes every segment, sidecar and half-written segment in `outDir`. */
export function cleanSegments(outDir) {
  for (const f of readdirSync(outDir))
    if (/^seg-\d+-\d+(\.tmp)?\.(mp4|json)$/.test(f)) rmSync(join(outDir, f), { force: true })
}

/**
 * Films every scene of the deck at `base` into `outDir/seg-NN-FROM.mp4`.
 * Returns the beat log on ONE clock (ms from the start of the film), the
 * caption text and titles, the film's length, and the segments in order.
 */
export async function captureStepped({
  base,
  cut = 'full',
  width,
  height,
  fps,
  workers,
  burnCaptions,
  outDir,
  ffmpeg,
  crf,
  only = null,
  limitMs = null,
  resume = true,
  progressEveryMs,
  bar,
  eta,
}) {
  const dt = 1000 / fps
  // Every page films the same cut (`?cut=`, scenes.ts); `full` is the default.
  const query = (step) =>
    `${base}/?present=1&mute=1&cc=${burnCaptions ? 1 : 0}&cut=${cut}&step=${step}`

  // One plain load for the deck's own facts: scene lengths, captions, titles.
  const probe = await chromium.launch()
  const pp = await probe.newPage()
  await pp.goto(query(0), { waitUntil: 'networkidle' })
  const deck = await pp.evaluate(() => ({
    wall: window.__deckWall ?? [],
    captions: window.__deckCaptions ?? [],
    titles: window.__deckTitles ?? [],
    clips: window.__deckClips ?? null,
    music: window.__deckMusic ?? null,
    cut: window.__deckCut ?? 'full',
  }))
  await probe.close()
  const scenes = deck.wall.length
  if (!scenes) throw new Error('the deck reported no scenes (__deckWall)')
  if (deck.cut !== cut) throw new Error(`asked for cut "${cut}", the deck plays "${deck.cut}"`)
  const last = scenes - 1

  // What a finished chunk is only good for if nothing below has changed. The
  // served page names its hashed bundle, so any rebuild changes the hash.
  const build = createHash('sha1')
    .update(await (await fetch(`${base}/`)).text())
    .digest('hex')
    .slice(0, 12)
  // This file's own text is in it: a change to HOW chunks are filmed (the
  // caption bug was one) must not resume segments filmed the old way.
  const self = createHash('sha1')
    .update(readFileSync(new URL(import.meta.url)))
    .digest('hex')
  const fingerprint = createHash('sha1')
    .update(
      JSON.stringify([
        build,
        self,
        width,
        height,
        fps,
        crf,
        burnCaptions,
        CHUNK_MS,
        deck.wall,
        // Two cuts share scene numbers (seg-NN-…) but not scenes: never resume across them.
        cut,
      ]),
    )
    .digest('hex')
    .slice(0, 12)
  if (!resume) cleanSegments(outDir)
  else
    for (const f of readdirSync(outDir))
      if (/^seg-\d+-\d+\.tmp\.mp4$/.test(f)) rmSync(join(outDir, f), { force: true })

  // Every scene but the last runs exactly its wall length. The last holds until
  // the deck says it is done (`__deckDone`, after its closing hold). A sample
  // (`only` scenes, each cut at `limitMs`) films just that.
  const picked = only ?? [...deck.wall.keys()]
  const planned = deck.wall.map((ms) => Math.ceil(Math.min(ms, limitMs ?? ms) / dt))
  const totalPlanned = picked.reduce((a, i) => a + planned[i], 0)
  const per = Math.round(CHUNK_MS / dt)
  const chunks = picked.flatMap((scene) =>
    Array.from({ length: Math.ceil(planned[scene] / per) }, (_, k) => ({
      scene,
      from: k * per,
      to: Math.min(planned[scene], (k + 1) * per),
    })),
  )
  console.log(
    `stepped capture: ${picked.length} of ${scenes} scenes, ~${totalPlanned} frames at ${fps} fps ` +
      `(${(totalPlanned / fps).toFixed(0)}s), ${chunks.length} chunks, ${workers} browsers`,
  )

  let framesDone = 0
  const started = Date.now()
  let lastPrint = 0
  const tick = (scene) => {
    framesDone++
    if (Date.now() - lastPrint < progressEveryMs) return
    lastPrint = Date.now()
    const f = framesDone / totalPlanned
    const spent = Date.now() - started
    console.log(
      `capture ${bar(f)} · ${framesDone}/${totalPlanned} frames · scene ${scene + 1} · ` +
        `${(spent / 1000).toFixed(0)}s · ETA ${eta(spent / f - spent)}`,
    )
  }

  /** A finished chunk from an earlier run, or null. */
  function finished({ scene: i, from, to }) {
    const stem = join(outDir, segName(i, from))
    if (!resume || !existsSync(`${stem}.mp4`) || !existsSync(`${stem}.json`)) return null
    try {
      const meta = JSON.parse(readFileSync(`${stem}.json`, 'utf8'))
      if (meta.fingerprint !== fingerprint || meta.from !== from || meta.to !== to) return null
      return { scene: i, from, seg: `${stem}.mp4`, frames: meta.frames, log: meta.log }
    } catch {
      return null
    }
  }

  async function filmChunk(browser, { scene: i, from, to }) {
    const context = await browser.newContext({
      viewport: { width, height },
      deviceScaleFactor: 1,
    })
    await context.addInitScript(() => {
      window.__frameStep = true
      window.__syncAnims = () => {
        const now = performance.now()
        // ⚠ LOOPS RUN ON THE SCENE'S CLOCK. An infinite loop (the
        // CRT drift and flicker, the departed static, an app's pulse) is set
        // to the scene's played ms, so its phase is the same whether the scene
        // was reached by playing through or loaded mid-way for a chunk; timed
        // from when this page first saw it, every chunk restarted each loop
        // at phase 0 (a jump at every seam). One-shots keep their own start.
        const played = window.__deckPlayed
        for (const a of document.getAnimations()) {
          if (a.__t0 === undefined) a.__t0 = now
          const timing = a.effect?.getComputedTiming()
          const loops = timing?.iterations === Infinity && Number.isFinite(played)
          const t = loops ? played : now - a.__t0
          const end = timing?.endTime
          a.pause()
          // ⚠ A paused animation never fires `finish`, and framer-motion's
          // AnimatePresence (the captions) waits for an exit animation's finish
          // before it mounts the next child: pinned with pause() alone, every
          // caption after a chunk's first beat was lost. An animation that has
          // run its length is finished properly instead.
          if (Number.isFinite(end) && t >= end) {
            a.currentTime = end
            a.finish()
          } else a.currentTime = t
        }
      }
    })
    await context.clock.install({ time: 0 })
    await context.clock.pauseAt(T0)
    const page = await context.newPage()
    await page.goto(query(i), { waitUntil: 'networkidle' })
    const cdp = await context.newCDPSession(page)

    const seg = join(outDir, `${segName(i, from)}.mp4`)
    const part = join(outDir, `${segName(i, from)}.tmp.mp4`)
    const enc = spawn(
      ffmpeg,
      [
        '-y',
        '-loglevel',
        'error',
        '-f',
        'image2pipe',
        '-framerate',
        String(fps),
        '-c:v',
        'mjpeg',
        '-i',
        '-',
        '-c:v',
        'libx264',
        '-preset',
        'medium',
        '-crf',
        crf,
        '-pix_fmt',
        'yuv420p',
        '-r',
        String(fps),
        part,
      ],
      { stdio: ['pipe', 'ignore', 'inherit'] },
    )
    const encoded = once(enc, 'close')

    // React commits on its scheduler's MessageChannel tasks, which the fake
    // clock does not run; two round trips on the same channel kind let a commit
    // and its passive effects (which publish `__deck*`) land first.
    const settle = () =>
      page.evaluate(async () => {
        for (let k = 0; k < 2; k++)
          await new Promise((r) => {
            const c = new MessageChannel()
            c.port1.onmessage = () => r()
            c.port2.postMessage(0)
          })
        window.__syncAnims()
        return {
          done: window.__deckDone === true,
          scene: window.__deckScene,
          played: window.__deckPlayed,
          pn: performance.now(),
        }
      })
    const step = async (ms) => {
      await context.clock.runFor(ms)
      await page.evaluate((d) => window.__frameStepTick(d), ms)
      return settle()
    }

    await settle()
    // A chunk that starts mid-scene moves the scene's clock to its first frame,
    // and runs PRE_ROLL_MS of UNFILMED frames on the way. ⚠ The page was loaded
    // at the scene's start, so after the jump its caption is still beat 0's and
    // framer-motion's AnimatePresence (mode "wait") must fade that out before
    // the right one fades in: without the run-up, every such chunk opened with
    // ~0.5 s of the wrong caption, then no caption, every 8 s.
    let first
    if (from > 0) {
      const run = Math.min(from, Math.round(PRE_ROLL_MS / dt))
      if (from > run) await step((from - run) * dt)
      for (let k = 0; k < run; k++) await step(dt)
      first = await settle()
    } else first = await settle()
    const zero = first.pn
    const holds = i === last && !limitMs && to === planned[i]
    const cap = holds ? to - from + Math.ceil(30_000 / dt) : to - from
    let frames = 0
    for (; frames < cap; frames++) {
      const { data } = await cdp.send('Page.captureScreenshot', {
        format: 'jpeg',
        quality: 92,
        optimizeForSpeed: true,
      })
      if (!enc.stdin.write(Buffer.from(data, 'base64'))) await once(enc.stdin, 'drain')
      tick(i)
      // No step past a chunk's last frame: at a scene's end it would advance
      // the deck into the next scene, which belongs to the next chunk.
      if (frames + 1 === cap && !holds) {
        frames++
        break
      }
      const st = await step(dt)
      // The deck must be exactly where this frame says it is.
      const want = (from + frames + 1) * dt
      if (Math.abs(st.played - want) > 0.5)
        throw new Error(`scene ${i}: deck at ${st.played} ms, frame expects ${want.toFixed(1)}`)
      if (st.scene !== i)
        throw new Error(`scene ${i} advanced to ${st.scene} after ${frames} frames`)
      if (holds && st.done) {
        frames++
        break
      }
    }
    enc.stdin.end()
    const [code] = await encoded
    if (code !== 0) throw new Error(`segment ${i}: ffmpeg exited ${code}`)

    // Beat times relative to this chunk's first frame (the frame shown at
    // `zero`); shifted below by the frames filmed before it. A beat already on
    // screen when a chunk starts is logged again at 0 — the earlier chunk's
    // entry wins.
    const log = (await page.evaluate(() => window.__deckLog ?? []))
      .filter((e) => e.scene === i)
      .map((e) => ({ ...e, at: Math.max(0, e.at - zero) }))
    await context.close()
    // Finished: the segment first, its sidecar last.
    rmSync(`${seg.slice(0, -4)}.json`, { force: true })
    renameSync(part, seg)
    const sidecar = `${seg.slice(0, -4)}.json`
    writeFileSync(`${sidecar}.tmp`, JSON.stringify({ fingerprint, from, to, frames, log }))
    renameSync(`${sidecar}.tmp`, sidecar)
    return { scene: i, from, seg, frames, log }
  }

  // In film order: the browsers work through it together.
  const results = []
  const queue = []
  let resumed = 0
  for (const c of chunks) {
    const done = finished(c)
    if (done) {
      results.push(done)
      framesDone += done.frames
      resumed++
    } else queue.push(c)
  }
  if (resumed)
    console.log(
      `resuming: ${resumed} of ${chunks.length} chunks already filmed ` +
        `(${framesDone} frames), ${queue.length} to go`,
    )
  await Promise.all(
    Array.from({ length: Math.min(workers, chunks.length) }, async () => {
      if (!queue.length) return
      const browser = await chromium.launch({
        args: ['--force-device-scale-factor=1', '--hide-scrollbars'],
      })
      try {
        for (let i = queue.shift(); i !== undefined; i = queue.shift())
          results.push(await filmChunk(browser, i))
      } finally {
        await browser.close()
      }
    }),
  )
  results.sort((a, b) => a.scene - b.scene || a.from - b.from)

  // One clock for the whole film: each chunk starts where the frames before it
  // end. One entry per beat, its first appearance.
  const beatLog = []
  const seen = new Set()
  let offset = 0
  for (const r of results) {
    for (const e of r.log) {
      const key = `${e.scene}/${e.beat}`
      if (seen.has(key)) continue
      seen.add(key)
      beatLog.push({ ...e, at: offset + e.at })
    }
    offset += r.frames * dt
  }
  console.log(
    `captured ${results.reduce((a, r) => a + r.frames, 0)} frames ` +
      `(${(offset / 1000).toFixed(1)}s of film) in ${((Date.now() - started) / 1000).toFixed(0)}s`,
  )
  return {
    beatLog,
    captions: deck.captions,
    titles: deck.titles,
    clips: deck.clips,
    music: deck.music,
    endMs: offset,
    segments: results.map((r) => r.seg),
  }
}
