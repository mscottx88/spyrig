/**
 * The narration: one clip per scene (public/narration/sNNb00.mp3) with its
 * word timings, plus the manifest the deck reads (src/generated/narration.js
 * and .json). The deck keys its cursor moves and clicks to those word timings.
 *
 *   npm --prefix demo run narrate     # only scenes whose words changed
 *
 * Voice and rate are set in src/script.js. A scene may also have a `lead`: a
 * short opener in ANOTHER voice, joined in front of the main clip with a short
 * gap (for a word another voice says better; the endpoint rejects the SSML
 * <lang>/<phoneme> tags that would otherwise fix a pronunciation).
 *
 * The edge endpoint is a network service that drops connections now and then,
 * so each synthesis retries.
 */
import { MsEdgeTTS, OUTPUT_FORMAT } from 'msedge-tts'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ensureFfmpeg } from './ensure-ffmpeg.mjs'
import { RATE, SCENES, VOICE } from '../src/script.js'

const APP = join(dirname(fileURLToPath(import.meta.url)), '..')
const FF = ensureFfmpeg()
if (!FF) throw new Error('no ffmpeg (set FFMPEG=/path/to/ffmpeg)')
const OUT = join(APP, 'public', 'narration')
const MAN = join(APP, 'src', 'generated', 'narration.json')
/** silence between a lead and the main clip */
const LEAD_GAP_MS = 250
mkdirSync(OUT, { recursive: true })

const ms = (f) => {
  let err = ''
  try {
    execFileSync(FF, ['-i', f], { stdio: 'pipe' })
  } catch (e) {
    err = e.stderr.toString()
  }
  const [, h, m, s] = /Duration: (\d+):(\d+):([\d.]+)/.exec(err)
  return Math.round((Number(h) * 3600 + Number(m) * 60 + Number(s)) * 1000)
}

/** One synthesis → { file, words: [{ w, at }] } (at: ms into the clip). */
async function synth(voice, text, file) {
  for (let attempt = 1; ; attempt++) {
    const dir = `${file}.tmp`
    mkdirSync(dir, { recursive: true })
    try {
      const tts = new MsEdgeTTS()
      await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_96KBITRATE_MONO_MP3, {
        wordBoundaryEnabled: true,
      })
      const res = await tts.toFile(dir, text, { rate: RATE })
      tts.close?.()
      let words = []
      if (res.metadataFilePath && existsSync(res.metadataFilePath)) {
        const meta = JSON.parse(readFileSync(res.metadataFilePath, 'utf8'))
        words = (meta.Metadata ? [meta] : meta)
          .flatMap((m) => m.Metadata ?? [m])
          .filter((m) => m.Type === 'WordBoundary')
          .map((m) => ({ w: m.Data.text.Text, at: Math.round(m.Data.Offset / 10_000) }))
      }
      renameSync(res.audioFilePath, file)
      return { file, words }
    } catch (e) {
      if (attempt >= 8) throw e
      console.log(`retry ${voice}: ${e.message.slice(0, 70)}`)
      await new Promise((r) => setTimeout(r, 2000 * attempt))
    } finally {
      rmSync(dir, { recursive: true, force: true })
    }
  }
}

const prev = existsSync(MAN) ? JSON.parse(readFileSync(MAN, 'utf8')) : []
const rows = []
for (const [i, sc] of SCENES.entries()) {
  const id = `s${String(i).padStart(2, '0')}b00`
  const text = sc.speak ?? sc.say
  const lead = sc.lead ? `${sc.lead.voice}|${sc.lead.text}|` : ''
  const hash = createHash('sha1')
    .update(`${lead}${VOICE}|${RATE}|${text}`)
    .digest('hex')
    .slice(0, 12)
  const old = prev.find((r) => r.id === id)
  const target = join(OUT, `${id}.mp3`)
  if (old && old.hash === hash && existsSync(target)) {
    rows.push(old)
    continue
  }
  const main = await synth(VOICE, text, join(OUT, `${id}.main.mp3`))
  let words = main.words
  if (sc.lead) {
    const opener = await synth(sc.lead.voice, sc.lead.text, join(OUT, `${id}.lead.mp3`))
    const shift = ms(opener.file) + LEAD_GAP_MS
    execFileSync(FF, [
      '-v',
      'error',
      '-y',
      '-i',
      opener.file,
      '-f',
      'lavfi',
      '-t',
      String(LEAD_GAP_MS / 1000),
      '-i',
      'anullsrc=r=24000:cl=mono',
      '-i',
      main.file,
      '-filter_complex',
      '[0:a]aresample=24000,aformat=channel_layouts=mono[a];[2:a]aresample=24000,aformat=channel_layouts=mono[c];[a][1:a][c]concat=n=3:v=0:a=1[o]',
      '-map',
      '[o]',
      '-c:a',
      'libmp3lame',
      '-b:a',
      '96k',
      target,
    ])
    words = [...opener.words, ...main.words.map((w) => ({ ...w, at: w.at + shift }))]
    rmSync(opener.file, { force: true })
    rmSync(main.file, { force: true })
  } else renameSync(main.file, target)
  rows.push({ id, hash, text: sc.lead ? `${sc.lead.text} ${text}` : text, ms: ms(target), words })
  console.log(`${id} ${rows.at(-1).ms} ms, ${words.length} words${sc.lead ? ' (with lead)' : ''}`)
}
writeFileSync(MAN, JSON.stringify(rows, null, 1))
writeFileSync(
  join(APP, 'src', 'generated', 'narration.js'),
  `export const NARRATION = ${JSON.stringify(rows)}\n`,
)
