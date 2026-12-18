// From an earlier demo film's engine (narration-track.mjs, same owner); unchanged below this line.
/**
 * Copied from apps/kway-demo/scripts/narration-track.mjs, plus `narrated`: the
 * set of beat ids that SHOULD have a clip, so a silent music-room beat is not
 * reported as missing.
 *
 * Adapted from apps/tutorial-demo/scripts/narration-track.mjs: the timeline's
 * zero is passed in (`zeroAt`, the moment the video capture began) instead of
 * being taken from the first log entry.
 *
 * Builds one continuous narration track for the recording, from the per-beat
 * clips and the times those beats actually appeared.
 *
 * ⚠ WHY THE RECORDING CANNOT JUST CAPTURE THE AUDIO. Playwright records video
 * with no audio track at all — there is no option for one. So the voice heard in
 * the `.mp4` is not captured, it is RECONSTRUCTED: the same clip files the
 * browser plays, laid onto silence at the offsets the page reported while it was
 * being filmed.
 *
 * ⚠ AND WHY IT USES OBSERVED TIMES, NOT THE SCRIPTED TIMELINE. This deck's 69
 * clips (en-US-GuyNeural) run about 9–10 minutes, and that much animation
 * drifts from the ideal timeline by a fraction of a percent — seconds by the
 * end, if the audio were laid out on the script. `App.tsx` logs
 * `performance.now()` as each beat appears and this places each clip at its
 * own beat's real moment, so a slow frame delays the voice with the picture
 * instead of against it.
 *
 * Assembled as raw PCM in Node rather than through an ffmpeg filter graph: the
 * clips never overlap (a beat lasts its clip plus a tail, by construction in
 * `pace.ts`), so this is a copy into a buffer — no mixing, and none of the
 * volume normalisation a 69-input `amix` would apply.
 */
import { execFileSync } from 'node:child_process'
import { existsSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

/**
 * The clip a logged beat plays: the deck's own id (`__deckClips[scene][beat]`:
 * a full-film position `sNNbNN` or a cut's variant), null on a silent beat,
 * undefined when the deck published no such beat. Only the FULL film may fall
 * back to positional ids (its scene index is its full-film index); any other
 * cut without `clips` throws, or it would play the wrong film's voice.
 */
export function clipIdFor({ clips, cut = 'full' }, { scene, beat }) {
  if (clips) return clips[scene]?.[beat]
  if (cut !== 'full')
    throw new Error(`narration: cut "${cut}" needs the deck's clip ids (__deckClips)`)
  return `s${String(scene).padStart(2, '0')}b${String(beat).padStart(2, '0')}`
}

/**
 * The shipped clips' own sample rate, kept end to end so nothing resamples.
 *
 * ⚠ FOLLOW THE ENGINE. `narrate.mjs` asks edge for 24 kHz mono output
 * (`AUDIO_24KHZ_96KBITRATE_MONO_MP3`), so the shipped mp3s are 24 kHz mono
 * (`ffmpeg -i public/narration/s00b00.mp3` confirms it). A wrong number would
 * not fail anything: ffmpeg would simply resample every clip on the way in,
 * quietly undoing what this constant is for.
 */
const RATE = 24_000
const CHANNELS = 1
const BYTES_PER_SAMPLE = 2

/**
 * One beat's clip as raw signed 16-bit PCM at RATE.
 *
 * Decoded with ffmpeg rather than a JS mp3 decoder — the binary is already a
 * requirement of this script, and a hand-rolled decoder is a liability.
 */
function pcmOf(ffmpeg, file) {
  return execFileSync(
    ffmpeg,
    ['-v', 'error', '-i', file, '-f', 's16le', '-ac', String(CHANNELS), '-ar', String(RATE), '-'],
    { maxBuffer: 1 << 28 },
  )
}

function wavHeader(dataBytes) {
  const h = Buffer.alloc(44)
  const byteRate = RATE * CHANNELS * BYTES_PER_SAMPLE
  h.write('RIFF', 0, 'ascii')
  h.writeUInt32LE(36 + dataBytes, 4)
  h.write('WAVE', 8, 'ascii')
  h.write('fmt ', 12, 'ascii')
  h.writeUInt32LE(16, 16)
  h.writeUInt16LE(1, 20) // PCM
  h.writeUInt16LE(CHANNELS, 22)
  h.writeUInt32LE(RATE, 24)
  h.writeUInt32LE(byteRate, 28)
  h.writeUInt16LE(CHANNELS * BYTES_PER_SAMPLE, 32)
  h.writeUInt16LE(8 * BYTES_PER_SAMPLE, 34)
  h.write('data', 36, 'ascii')
  h.writeUInt32LE(dataBytes, 40)
  return h
}

/**
 * `{ wav, placed, skipped, overlaps, endMs }` — writes the assembled track to
 * `outWav`. `clips` is the deck's `__deckClips` (per scene, per beat), so a
 * cut lays its own clips; without it the ids are positional (`sNNbNN`).
 *
 * `log` is `[{ scene, beat, at }]` from `window.__deckLog`, where `at` is the
 * page's `performance.now()`. `zeroAt` is the moment the video capture began,
 * on that same clock (`record.mjs` derives it from `performance.timeOrigin`),
 * so each clip lands `at - zeroAt` ms into the video and the navigation and
 * first-render lead-in stays silent, as it is on screen.
 */
export function buildNarrationTrack({
  log,
  zeroAt,
  audioDir,
  ffmpeg,
  outWav,
  narrated,
  clips,
  cut = 'full',
}) {
  if (!Array.isArray(log) || log.length === 0) return null
  if (!Number.isFinite(zeroAt)) throw new TypeError('buildNarrationTrack: zeroAt must be a number')

  const idOf = (scene, beat) => clipIdFor({ clips, cut }, { scene, beat })

  const parts = []
  const skipped = []
  for (const entry of log) {
    const id = idOf(entry.scene, entry.beat)
    if (id === null) continue // a silent beat, as the deck says
    if (id === undefined) {
      skipped.push(`scene ${entry.scene} beat ${entry.beat}`)
      continue
    }
    const file = join(audioDir, `${id}.mp3`)
    if (!existsSync(file)) {
      // A music-room beat has no clip by design; only a NARRATED beat is missing.
      if (!narrated || narrated.has(id)) skipped.push(id)
      continue
    }
    parts.push({ id, offsetMs: Math.max(0, entry.at - zeroAt), pcm: pcmOf(ffmpeg, file) })
  }
  if (parts.length === 0) return null

  const bytesPerMs = (RATE * CHANNELS * BYTES_PER_SAMPLE) / 1000
  const endByte = Math.max(...parts.map((p) => Math.round(p.offsetMs * bytesPerMs) + p.pcm.length))
  // Even sample boundary, or a half-sample tail clicks.
  const dataBytes = endByte + (endByte % (CHANNELS * BYTES_PER_SAMPLE))
  const track = Buffer.alloc(dataBytes)

  let overlaps = 0
  let writtenTo = 0
  for (const p of parts.sort((a, b) => a.offsetMs - b.offsetMs)) {
    let at = Math.round(p.offsetMs * bytesPerMs)
    at -= at % (CHANNELS * BYTES_PER_SAMPLE)
    // Should not happen — a beat lasts its clip plus a tail — but if a beat was
    // cut short (a manual skip during capture) the later clip wins rather than
    // being summed, which keeps the voice intelligible instead of doubled.
    if (at < writtenTo) overlaps++
    p.pcm.copy(track, at)
    writtenTo = at + p.pcm.length
  }

  writeFileSync(outWav, Buffer.concat([wavHeader(dataBytes), track]))
  return {
    wav: outWav,
    placed: parts.length,
    skipped,
    overlaps,
    endMs: Math.round(dataBytes / bytesPerMs),
  }
}
