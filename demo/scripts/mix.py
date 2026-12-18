"""Mix the filmed demo with its narration, music and sound effects into spyrig-demo.mp4.

  python3 scripts/mix.py [--preset 11] [--level 0.6]     (from demo/, after av/narrate.mjs, film.py and render.mjs)

Reads film/film.mp4 (silent), film/film.json (when each scene, key and click happens) and av/clips/<scene>.mp3. Writes
the music bed with its cues to av/mix/music.wav through scripts/music.py (run with uv, which brings numpy and scipy),
then muxes video, music and every clip at its scene's time with ffmpeg (.tools/ffmpeg: node scripts/ensure-ffmpeg.mjs
fetches it).

Cues: a soft tick on each key, a whoosh on a theme change, a click on a mouse press, a sparkle for the screensaver, a
chime at the start and the end. The music ducks under the voice (music.py).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent.parent
FFMPEG = DEMO / ".tools" / "ffmpeg"


def duration(path: Path) -> float:
    """The media's length in seconds (ffmpeg -i prints it; there is no ffprobe in .tools)."""
    err = subprocess.run([str(FFMPEG), "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


LEAD = 0.35   # a scene's words start this long after its picture


def cues(film: dict) -> list:
    out = [["whoosh" if kind == "t" else "tick", at] for at, _label, kind in film["keys"]]
    out += [["click", c[0]] for c in film["clicks"]]
    start = {s["id"]: s["at"] for s in film["scenes"]}
    out += [[name, start[sid] + after] for sid, name, after in (("intro", "chime", 0.1), ("saver", "sparkle", 0.9),
                                                                 ("outro", "chime", 0.1)) if sid in start]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--preset", default="11", help="a key of music-presets.json (default 11: pad, low keys, downtempo)")
    ap.add_argument("--level", type=float, default=0.6, help="the music's level (1 is the first cut's; default 0.6)")
    ap.add_argument("--out", default=str(DEMO / "spyrig-demo.mp4"))
    a = ap.parse_args()

    video = DEMO / "film" / "film.mp4"
    film = json.loads((DEMO / "film" / "film.json").read_text())
    clips = [(DEMO / "av" / "clips" / f"{s['id']}.mp3", s["at"] + LEAD) for s in film["scenes"]]
    missing = [str(c) for c, _ in clips if not c.exists()]
    if missing:
        sys.exit(f"missing narration clips (run node av/narrate.mjs \"$PWD/av\"): {missing}")
    secs = duration(video)

    mix = DEMO / "av" / "mix"
    mix.mkdir(parents=True, exist_ok=True)
    preset = json.loads((DEMO / "music-presets.json").read_text())[a.preset]
    job = {**preset, "ms": int(secs * 1000), "out": str(mix / "music.wav"), "level": a.level, "fxLevel": 0.6,
           "voice": [[str(c), at] for c, at in clips], "cues": cues(film), "fadeOutS": 3.0}
    spec = mix / "music.json"
    spec.write_text(json.dumps({"ffmpeg": str(FFMPEG), "jobs": [job]}, indent=1))
    subprocess.run(["uv", "run", "--with", "numpy", "--with", "scipy", str(DEMO / "scripts" / "music.py"), str(spec)],
                   check=True)

    cmd = [str(FFMPEG), "-y", "-v", "error", "-i", str(video), "-i", job["out"]]
    parts, labels = [], []
    for n, (clip, at) in enumerate(clips):
        cmd += ["-i", str(clip)]
        ms = max(0, int(at * 1000))
        parts.append(f"[{n + 2}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{n}]")
        labels.append(f"[v{n}]")
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0[voice]")
    parts.append("[1:a][voice]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100[aout]")   # streaming loudness
    cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{secs:.3f}", "-movflags", "+faststart", a.out]
    subprocess.run(cmd, check=True)
    print(f"wrote {a.out} ({secs:.1f}s, {len(clips)} narration clips, {len(job['cues'])} cues)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
