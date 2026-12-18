/**
 * A STREAMING copy of a recorded film: 1920×1080 H.264 at ≤ 8 Mb/s, AAC stereo,
 * `+faststart` (the index first, so playback starts before the download ends).
 * The 2560×1440 master at crf 18 is far heavier than a streaming player
 * wants, so the recorder writes this beside it (`STREAM=0` turns it off), and
 * any existing mp4 can be converted directly:
 *
 *   npm --prefix demo run stream -- recording/spyrig.mp4
 *   node demo/scripts/stream-encode.mjs in.mp4 [out.mp4]
 *
 * The output defaults to `<in>.stream.mp4`. Chapters and the soft subtitle
 * track are carried over; captions burned into the picture stay burned in.
 * Exits 1 with a message on a missing or unreadable input.
 */
import { spawn, spawnSync } from 'node:child_process'
import { closeSync, existsSync, openSync, readSync, renameSync, rmSync, statSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { ensureFfmpeg } from './ensure-ffmpeg.mjs'

export const STREAM = { width: 1920, height: 1080, maxKbps: 8_000, audioKbps: 160 }

/** `in.mp4` → `in.stream.mp4`. */
export const streamName = (input) => input.replace(/(\.[^./\\]+)?$/, '.stream.mp4')

/** Soft-subtitle codecs that carry over as mp4 text (`mov_text`); bitmap ones are dropped. */
const TEXT_SUBS = new Set(['mov_text', 'subrip', 'srt', 'webvtt', 'ass', 'ssa', 'text'])

/**
 * What ffmpeg says about a file (no ffprobe needed): video codec, size, frame
 * rate and bitrate, audio codec, subtitle codec, chapter count, overall bitrate
 * (kb/s) and duration (ms). Null if unreadable.
 */
export function probe(ffmpeg, file) {
  const r = spawnSync(ffmpeg, ['-hide_banner', '-i', file], { encoding: 'utf8' })
  const err = r.stderr ?? ''
  const v = /Stream #\S+.*?Video: (\w+).*?, (\d{2,5})x(\d{2,5})/.exec(err)
  if (!v) return null
  const vLine = /Stream #\S+.*?Video: .*/.exec(err)?.[0] ?? ''
  const fps = /, ([\d.]+) fps/.exec(vLine)
  const vKbps = /, (\d+) kb\/s/.exec(vLine)
  const a = /Stream #\S+.*?Audio: (\w+)/.exec(err)
  const sub = /Stream #\S+.*?Subtitle: (\w+)/.exec(err)
  const d = /Duration: (\d+):(\d+):([\d.]+)/.exec(err)
  const br = /Duration:.*bitrate: (\d+) kb\/s/.exec(err)
  return {
    video: v[1],
    width: Number(v[2]),
    height: Number(v[3]),
    fps: fps ? Number(fps[1]) : null,
    videoKbps: vKbps ? Number(vKbps[1]) : null,
    audio: a?.[1] ?? null,
    subtitle: sub?.[1] ?? null,
    chapters: (err.match(/Chapter #/g) ?? []).length,
    kbps: br ? Number(br[1]) : null,
    ms: d ? Math.round(((Number(d[1]) * 60 + Number(d[2])) * 60 + Number(d[3])) * 1000) : null,
  }
}

/** True when the mp4's `moov` atom comes before its `mdat` (faststart). */
export function isFastStart(file) {
  const fd = openSync(file, 'r')
  try {
    const size = statSync(file).size
    const head = Buffer.alloc(16)
    let at = 0
    while (at + 8 <= size) {
      const n = readSync(fd, head, 0, 16, at)
      if (n < 8) return false
      let len = head.readUInt32BE(0)
      const type = head.toString('latin1', 4, 8)
      if (type === 'moov') return true
      if (type === 'mdat') return false
      if (len === 1) {
        // A 64-bit size needs the next 8 bytes too.
        if (n < 16) return false
        len = Number(head.readBigUInt64BE(8))
      }
      if (len < 8) return false
      at += len
    }
    return false
  } finally {
    closeSync(fd)
  }
}

/**
 * Encodes `input` to the streaming `output`. Resolves `{ output, probe }`;
 * rejects with a readable message on a bad input or an ffmpeg failure.
 * `progress(fraction)` is called as ffmpeg reports (`-progress pipe:1`).
 *
 * ⚠ WRITTEN ASIDE, RENAMED LAST: ffmpeg writes `<output>.part`, renamed over
 * `output` only on success and removed on failure, so a failed or stopped
 * encode never leaves a half-file under the real name.
 */
export function streamEncode({ ffmpeg, input, output = streamName(input), progress }) {
  return new Promise((done, fail) => {
    if (!existsSync(input)) return fail(new Error(`stream-encode: no such file: ${input}`))
    const src = probe(ffmpeg, input)
    if (!src) return fail(new Error(`stream-encode: not a readable video: ${input}`))
    const { width: W, height: H, maxKbps, audioKbps } = STREAM
    // A keyframe every 2 s of the SOURCE's frame rate; above 30 fps 1080p needs level 4.2.
    const fps = src.fps && src.fps > 0 ? src.fps : 30
    const gop = String(Math.max(1, Math.round(fps * 2)))
    // Text subtitles carry over as mov_text; a bitmap track cannot, so it is dropped.
    const subs = src.subtitle && TEXT_SUBS.has(src.subtitle)
    const part = `${output}.part`
    const args = [
      '-y',
      '-hide_banner',
      '-loglevel',
      'error',
      '-progress',
      'pipe:1',
      '-nostats',
      '-i',
      input,
      '-map',
      '0:v:0',
      '-map',
      '0:a?',
      ...(subs ? ['-map', '0:s:0'] : []),
      '-map_chapters',
      '0',
      // Letterboxed if the source is ever not 16:9; the film is, so a plain downscale.
      '-vf',
      `scale=${W}:${H}:force_original_aspect_ratio=decrease:flags=lanczos,` +
        `pad=${W}:${H}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p`,
      '-c:v',
      'libx264',
      '-preset',
      'slow',
      '-profile:v',
      'high',
      '-level:v',
      fps > 30 ? '4.2' : '4.1',
      // Quality-led, capped: flat neon scenes come out far under the cap.
      '-crf',
      '20',
      '-maxrate',
      `${maxKbps}k`,
      // One second of buffer: the cap holds over any second, not just on average.
      '-bufsize',
      `${maxKbps}k`,
      // A keyframe every 2 s, so a seek or an adaptive player lands quickly.
      '-g',
      gop,
      '-keyint_min',
      gop,
      '-sc_threshold',
      '0',
      '-c:a',
      'aac',
      '-b:a',
      `${audioKbps}k`,
      '-ac',
      '2',
      ...(subs ? ['-c:s', 'mov_text'] : ['-sn']),
      '-movflags',
      '+faststart',
      '-f',
      'mp4',
      part,
    ]
    const child = spawn(ffmpeg, args, { stdio: ['ignore', 'pipe', 'pipe'] })
    let pending = ''
    let stderr = ''
    child.stdout.on('data', (chunk) => {
      pending += chunk
      const lines = pending.split('\n')
      pending = lines.pop() ?? ''
      for (const line of lines) {
        const m = /^out_time_us=(\d+)/.exec(line)
        if (m && progress && src.ms) progress(Math.min(1, Number(m[1]) / 1000 / src.ms))
      }
    })
    child.stderr.on('data', (chunk) => (stderr += chunk))
    child.on('error', (err) => {
      rmSync(part, { force: true })
      fail(new Error(`stream-encode: ffmpeg did not start (${err.message})`))
    })
    child.on('close', (code) => {
      if (code !== 0) {
        rmSync(part, { force: true })
        return fail(
          new Error(`stream-encode: ffmpeg exited ${code}: ${stderr.trim().split('\n')[0] ?? ''}`),
        )
      }
      renameSync(part, output)
      done({ output, probe: probe(ffmpeg, output) })
    })
  })
}

/* ── CLI ────────────────────────────────────────────────────────────────── */

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [inArg, outArg] = process.argv.slice(2).filter((a) => a !== '--')
  if (!inArg) {
    console.error('usage: node scripts/stream-encode.mjs <in.mp4> [out.mp4]')
    process.exit(1)
  }
  const input = resolve(inArg)
  if (!existsSync(input)) {
    console.error(`stream-encode: no such file: ${input}`)
    process.exit(1)
  }
  const ffmpeg = ensureFfmpeg()
  if (!ffmpeg) {
    console.error('stream-encode: no ffmpeg — see scripts/ensure-ffmpeg.mjs')
    process.exit(1)
  }
  const output = outArg ? resolve(outArg) : streamName(input)
  const started = Date.now()
  let last = 0
  try {
    const { probe: p } = await streamEncode({
      ffmpeg,
      input,
      output,
      progress: (f) => {
        if (Date.now() - last < 30_000) return
        last = Date.now()
        const spent = Date.now() - started
        const eta = f > 0 ? Math.round((spent / f - spent) / 1000) : null
        console.log(
          `stream  ${Math.round(f * 100)}% · ${Math.round(spent / 1000)}s` +
            (eta === null
              ? ''
              : ` · ETA ${Math.floor(eta / 60)}m${String(eta % 60).padStart(2, '0')}s`),
        )
      },
    })
    console.log(
      `stream: ${output} — ${p?.width}×${p?.height} ${p?.video} + ${p?.audio ?? 'no audio'}, ` +
        `${p?.kbps ?? '?'} kb/s, faststart ${isFastStart(output) ? 'yes' : 'NO'}`,
    )
  } catch (err) {
    console.error(err.message)
    process.exit(1)
  }
}
