// Synthesize one mp3 per beat of script.json with edge-tts (msedge-tts, from demo/package.json) into clips/, and their
// lengths into clips/manifest.json (film.py sets each scene's length by them). IPv4 forced: no IPv6 route here.
// A " | " in a beat is a pause (`pause` seconds): its parts are spoken separately, their own edges trimmed, and joined,
// so a key's name never runs into its description. A part is synthesized again only when its words,
// the voice or the rate change.
import dns from 'node:dns'
dns.setDefaultResultOrder('ipv4first')
import { MsEdgeTTS, OUTPUT_FORMAT } from 'msedge-tts'
import { createHash } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import { readFileSync, renameSync, existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
const dir = process.argv[2], clips = join(dir, 'clips'), parts = join(clips, 'parts')
const FFMPEG = join(dirname(fileURLToPath(import.meta.url)), '..', '.tools', 'ffmpeg')
const { voice, rate, pause, beats } = JSON.parse(readFileSync(join(dir, 'script.json'), 'utf8'))
mkdirSync(parts, { recursive: true })

async function speak(text) {
  const out = join(parts, createHash('sha1').update([voice, rate, text].join('|')).digest('hex').slice(0, 16) + '.mp3')
  for (let attempt = 1; !existsSync(out); attempt++) {
    const tmp = mkdtempSync(join(dir, 'tmp-'))
    try {
      const tts = new MsEdgeTTS()
      await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_96KBITRATE_MONO_MP3)
      const { audioFilePath } = await tts.toFile(tmp, text, { rate })
      renameSync(audioFilePath, out)
      tts.close?.()
    } catch (e) {
      if (attempt >= 8) throw e   // the endpoint drops connections now and then: wait longer each time
      console.log('retry', String(e).slice(0, 60))
      await new Promise(r => setTimeout(r, 1500 * attempt))
    } finally {
      rmSync(tmp, { recursive: true, force: true })
    }
  }
  return out
}

function ffmpeg(args) {
  const r = spawnSync(FFMPEG, ['-hide_banner', ...args], { encoding: 'utf8' })
  if (r.status) throw new Error(r.stderr)
  return r.stderr
}

const manifest = {}
for (const [id, text] of Object.entries(beats)) {
  const files = []
  for (const part of text.split('|')) files.push(await speak(part.trim()))
  // each part without its own silent edges, then a pause after every part but the last
  const trim = 'silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse'
  const chain = files.map((_, n) => `[${n}:a]${trim}${n < files.length - 1 ? `,apad=pad_dur=${pause}` : ''}[p${n}]`).join(';')
  const out = join(clips, `${id}.mp3`)
  ffmpeg(['-y', ...files.flatMap(f => ['-i', f]), '-filter_complex',
    `${chain};${files.map((_, n) => `[p${n}]`).join('')}concat=n=${files.length}:v=0:a=1[a]`, '-map', '[a]', '-b:a', '96k', out])
  const [, h, m, s] = /Duration: (\d+):(\d+):([\d.]+)/.exec(ffmpeg(['-i', out, '-f', 'null', '-']))
  manifest[id] = h * 3600 + m * 60 + Number(s)
  console.log('ok', id, manifest[id].toFixed(2))
}
writeFileSync(join(clips, 'manifest.json'), JSON.stringify(manifest, null, 1))
