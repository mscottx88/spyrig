/**
 * Auditions, written to samples/ (gitignored):
 *
 *   npm --prefix demo run audition                      # every music preset under the film's voice
 *   npm --prefix demo run audition -- --voices          # candidate voices over one light bed
 *   VOICES=en-US-AvaNeural,en-GB-SoniaNeural … --voices # pick the candidates
 *   npm --prefix demo run audition -- --fx              # the sound effects, one per beat
 *
 * Each music audition is the same narration clip over a preset (music-presets.json),
 * ducked exactly as the film ducks it, so presets compare like for like.
 */
import { MsEdgeTTS, OUTPUT_FORMAT } from 'msedge-tts'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ensureFfmpeg } from './ensure-ffmpeg.mjs'
import { RATE, VOICE } from '../src/script.js'

const APP = join(dirname(fileURLToPath(import.meta.url)), '..')
const OUT = join(APP, 'samples')
const FF = ensureFfmpeg()
if (!FF) throw new Error('no ffmpeg (set FFMPEG=/path/to/ffmpeg)')
mkdirSync(OUT, { recursive: true })
const PRESETS = JSON.parse(readFileSync(join(APP, 'music-presets.json'), 'utf8'))
const LINE =
  'Claude Code runs agents, commands and monitors you cannot see. spyrig puts every one of them on one screen, ' +
  'live: what each is doing, what it costs, and what is waiting on you.'
const LEAD_S = 4

const seconds = (f) => {
  let err = ''
  try {
    execFileSync(FF, ['-i', f], { stdio: 'pipe' })
  } catch (e) {
    err = e.stderr.toString()
  }
  const [, h, m, s] = /Duration: (\d+):(\d+):([\d.]+)/.exec(err)
  return Number(h) * 3600 + Number(m) * 60 + Number(s)
}

async function speak(voice, file) {
  if (existsSync(file)) return
  for (let attempt = 1; ; attempt++) {
    const dir = `${file}.tmp`
    mkdirSync(dir, { recursive: true })
    try {
      const tts = new MsEdgeTTS()
      await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_96KBITRATE_MONO_MP3)
      const { audioFilePath } = await tts.toFile(dir, LINE, { rate: RATE })
      tts.close?.()
      renameSync(audioFilePath, file)
      return
    } catch (e) {
      if (attempt >= 6) throw e
      await new Promise((r) => setTimeout(r, 1500 * attempt))
    } finally {
      rmSync(dir, { recursive: true, force: true })
    }
  }
}

function render(jobs) {
  const file = join(OUT, 'jobs.json')
  writeFileSync(file, JSON.stringify({ ffmpeg: FF, jobs }))
  execFileSync(
    'uv',
    [
      'run',
      '--quiet',
      '--with',
      'numpy',
      '--with',
      'scipy',
      join(APP, 'scripts', 'music.py'),
      file,
    ],
    {
      stdio: 'inherit',
    },
  )
}

/** voice (mono, delayed to LEAD_S) over the bed → mp3 */
function mix(voice, bed, out) {
  execFileSync(FF, [
    '-v',
    'error',
    '-y',
    '-i',
    voice,
    '-i',
    bed,
    '-filter_complex',
    `[0:a]aresample=44100,pan=stereo|c0=c0|c1=c0,adelay=${LEAD_S * 1000}|${LEAD_S * 1000}[v];[v][1:a]amix=inputs=2:normalize=0:duration=longest[a]`,
    '-map',
    '[a]',
    '-c:a',
    'libmp3lame',
    '-b:a',
    '192k',
    out,
  ])
  rmSync(bed, { force: true })
  console.log(out)
}

const mode = process.argv.includes('--voices')
  ? 'voices'
  : process.argv.includes('--fx')
    ? 'fx'
    : 'music'
const bedOf = (id, voiceFile, extra = {}) => ({
  ...PRESETS[process.env.MUSIC ?? '11'],
  ...extra,
  id,
  ms: Math.round((LEAD_S + seconds(voiceFile) + 6) * 1000),
  voice: voiceFile ? [[voiceFile, LEAD_S]] : [],
  out: join(OUT, `${id}.wav`),
})

if (mode === 'music') {
  const voiceFile = join(OUT, `line-${VOICE}.mp3`)
  await speak(VOICE, voiceFile)
  const jobs = Object.entries(PRESETS).map(([, p]) => ({
    ...bedOf(`music-${p.id}`, voiceFile),
    ...p,
    id: `music-${p.id}`,
    out: join(OUT, `music-${p.id}.wav`),
  }))
  render(jobs)
  for (const j of jobs) mix(voiceFile, j.out, j.out.replace(/\.wav$/, '.mp3'))
} else if (mode === 'voices') {
  const voices = (
    process.env.VOICES ??
    'en-US-AndrewNeural,en-US-AvaNeural,en-US-EmmaNeural,en-US-BrianNeural,en-US-JennyNeural,en-GB-SoniaNeural'
  ).split(',')
  for (const v of voices) {
    const voiceFile = join(OUT, `line-${v}.mp3`)
    await speak(v, voiceFile)
    const job = bedOf(`voice-${v}`, voiceFile)
    render([job])
    mix(voiceFile, job.out, job.out.replace(/\.wav$/, '.mp3'))
  }
} else {
  const cues = [
    ['click', 1.0],
    ['tick', 2.0],
    ['pickup', 3.0],
    ['drop', 4.2],
    ['pop', 5.4],
    ['chime', 6.6],
    ['sparkle', 8.2],
  ]
  const job = {
    ...PRESETS[process.env.MUSIC ?? '11'],
    id: 'sound-effects',
    ms: 11_000,
    voice: [],
    cues,
    level: 0.6,
    out: join(OUT, 'sound-effects.wav'),
  }
  render([job])
  execFileSync(FF, [
    '-v',
    'error',
    '-y',
    '-i',
    job.out,
    '-c:a',
    'libmp3lame',
    '-b:a',
    '192k',
    job.out.replace(/\.wav$/, '.mp3'),
  ])
  rmSync(job.out, { force: true })
  console.log(job.out.replace(/\.wav$/, '.mp3'))
}
