# spyrig demo

Sources for the spyrig demo video. Not part of the plugin; nothing here is installed.

Setup, once: `cd demo && npm install && npx playwright install chromium && node scripts/ensure-ffmpeg.mjs` (a static ffmpeg into `.tools/`); the music needs `uv`.

The film is a highlight reel recorded from the running dashboard (from `demo/`, in order):

1. `node av/narrate.mjs "$PWD/av"`: the words of `av/script.json`, one clip per scene, into `av/clips/`, with their lengths in `manifest.json`. ` | ` in a scene's words is a pause (`pause` seconds). It uses Microsoft's online voices, so it needs the network (and fails on the corporate VPN).
2. `python3 film.py`: plays `SCENES` on the real dashboard over the staged world (`stage.py`), which keeps working meanwhile, and records every frame with the dashboard's own recorder (`scripts/spyrig/record.py`, as `R` and `--record` do) into `film/film.cast`, with the scenes, keys and clicks in `film/film.json`. Nothing of this machine shows.
3. `node render.mjs`: plays the recording in xterm.js (`film.html`) and films it frame by frame at 30 fps, 1080p, into `film/film.mp4` (`--stills 3,8.5` writes PNGs at those seconds instead).
4. `python3 scripts/mix.py`: music (synthesized by `scripts/music.py`, ducking under the voice; `--preset NN` picks one of `music-presets.json`, `--level` its volume), sound effects on the keys, and the voice, muxed into `spyrig-demo.mp4`.

After changing only the words, run all four (the scenes' lengths follow the voice); after changing only the music, run step 4.

The older slideshow pipeline (`frames.py`, `page.html`, `record-av.mjs`, `record.mjs`, `still.mjs`) is still here: `scripts/tests/test_demo.py` plays its scenes against the staged world to check coverage. The film no longer uses it.

All generated output is git-ignored.
