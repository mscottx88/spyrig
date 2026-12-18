// From an earlier demo film's engine (ensure-ffmpeg.mjs, same owner); unchanged below this line.
/**
 * Copied verbatim from apps/tutorial-demo/scripts/ensure-ffmpeg.mjs.
 *
 * Resolves an ffmpeg binary for the recorder, without making ffmpeg a
 * dependency of the workspace — a 79 MB binary has no business in a product
 * install (or in CI) just so a presentation can be exported.
 *
 * Order: $FFMPEG → system PATH → cached .tools/ffmpeg → download once.
 * The download is cached in .tools/ (gitignored).
 */
import { execFileSync, spawnSync } from 'node:child_process'
import { chmodSync, existsSync, mkdirSync, rmSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const TOOLS = resolve(dirname(fileURLToPath(import.meta.url)), '..', '.tools')
const CACHED = join(TOOLS, 'ffmpeg')
const TARBALL = 'https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz'

function works(bin) {
  try {
    return spawnSync(bin, ['-version'], { stdio: 'ignore' }).status === 0
  } catch {
    return false
  }
}

export function ensureFfmpeg({ allowDownload = true } = {}) {
  if (process.env.FFMPEG && works(process.env.FFMPEG)) return process.env.FFMPEG
  if (works('ffmpeg')) return 'ffmpeg'
  if (existsSync(CACHED) && works(CACHED)) return CACHED
  if (!allowDownload) return null

  console.log('ffmpeg not found — fetching a static build once into .tools/ …')
  mkdirSync(TOOLS, { recursive: true })
  const tar = join(TOOLS, 'ffmpeg.tar.xz')
  try {
    execFileSync('curl', ['-fsSL', '-o', tar, TARBALL], { stdio: 'inherit' })
    // the tarball nests everything under ffmpeg-<version>-amd64-static/
    execFileSync(
      'tar',
      ['-xJf', tar, '-C', TOOLS, '--strip-components=1', '--wildcards', '*/ffmpeg'],
      { stdio: 'inherit' },
    )
    chmodSync(CACHED, 0o755)
  } catch (err) {
    console.error(`could not fetch ffmpeg automatically: ${err.message}`)
    return null
  } finally {
    rmSync(tar, { force: true })
  }
  return works(CACHED) ? CACHED : null
}

// `node scripts/ensure-ffmpeg.mjs` prints the resolved path (or exits 1).
if (process.argv[1] && process.argv[1].endsWith('ensure-ffmpeg.mjs')) {
  const bin = ensureFfmpeg()
  if (!bin) {
    console.error('no ffmpeg available')
    process.exit(1)
  }
  console.log(bin)
}
