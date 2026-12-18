"""Light music for the Reports how-to, synthesised from code: no samples, nothing licensed.

  uv run --with numpy --with scipy scripts/music.py JOB.json

Deliberately NOT the all-hands palette (detuned saw pads, square arps, 80s kit).
Here: plucked strings, mallets, an FM electric piano, a glockenspiel, finger
bass, shaker and snaps, a short melody, and a convolution reverb for air.

A job: {id, comp, lead, groove, bass, prog, bpm, swing, key (MIDI tonic), ms, seed, voice: [[mp3, at_s], ...],
level, fadeInS, fadeOutS, out}. The music ducks under the voice placements.
"""
import json
import subprocess
import sys
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44_100


def t_of(sec):
    return np.arange(max(1, int(sec * SR))) / SR


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def lp(x, f):
    return sosfilt(butter(2, min(f, SR / 2 - 200), 'low', fs=SR, output='sos'), x)


def hp(x, f):
    return sosfilt(butter(2, f, 'high', fs=SR, output='sos'), x)


def bp(x, lo, hi):
    return sosfilt(butter(2, [lo, min(hi, SR / 2 - 200)], 'band', fs=SR, output='sos'), x)


def place(buf, x, at, gain=1.0):
    i = int(round(at * SR))
    if i < 0:
        x, i = x[-i:], 0
    j = min(len(buf), i + len(x))
    if j > i:
        buf[i:j] += gain * x[: j - i]


def rms(x):
    return float(np.sqrt(np.mean(x**2))) if len(x) else 0.0


# ── instruments ──────────────────────────────────────────────────────────────


class Band:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)

    def noise(self, n):
        return self.rng.standard_normal(n)

    def pluck(self, m, sec=1.6, bright=1.0):
        """Nylon-ish string: harmonics that die faster the higher they are."""
        t = t_of(sec)
        f = hz(m)
        x = np.zeros_like(t)
        for k in range(1, 14):
            if f * k > 9_000:
                break
            amp = (1 / k**1.15) * (np.sin(np.pi * k * 0.23) ** 2 + 0.05)
            x += amp * np.sin(2 * np.pi * f * k * t + self.rng.random()) * np.exp(-t * (2.2 + 0.9 * k**1.6 / bright))
        x[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
        return x * 0.6

    def mallet(self, m, sec=1.2, kind='kalimba'):
        """Kalimba or marimba: a few inharmonic partials and a soft click."""
        t = t_of(sec)
        f = hz(m)
        partials = {'kalimba': ((1, 1.0, 3.2), (5.9, 0.25, 14), (12.1, 0.08, 30)),
                    'marimba': ((1, 1.0, 4.5), (3.93, 0.35, 12), (9.24, 0.06, 28))}[kind]
        x = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d) for r, a, d in partials)
        click = bp(self.noise(int(0.006 * SR)), 1_500, 6_000) * 0.15
        x[: len(click)] += click
        x[: int(0.001 * SR)] *= np.linspace(0, 1, int(0.001 * SR))
        return x * 0.55

    def glock(self, m, sec=1.8):
        t = t_of(sec)
        f = hz(m)
        x = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d)
                for r, a, d in ((1, 1.0, 2.0), (2.76, 0.4, 5), (5.40, 0.18, 9), (8.93, 0.07, 16)))
        x[: int(0.001 * SR)] *= np.linspace(0, 1, int(0.001 * SR))
        return x * 0.35

    def epiano(self, m, sec=1.6):
        """Two-operator FM electric piano with a short tine."""
        t = t_of(sec)
        f = hz(m)
        index = 1.6 * np.exp(-t * 6) + 0.25
        body = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * f * t))
        tine = 0.12 * np.sin(2 * np.pi * f * 14 * t) * np.exp(-t * 30)
        env = np.exp(-t * 1.3) * np.minimum(1, t / 0.004)
        rel = int(0.08 * SR)
        env[-rel:] *= np.linspace(1, 0, rel)
        return (body + tine) * env * 0.4

    def bass(self, m, sec):
        t = t_of(sec)
        f = hz(m)
        x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
        env = np.exp(-t * 2.5) * np.minimum(1, t / 0.008)
        rel = min(len(t) - 1, int(0.05 * SR))
        env[-rel:] *= np.linspace(1, 0, rel)
        return x * env * 0.7

    def shaker(self, accent=1.0):
        t = t_of(0.09)
        env = np.sin(np.pi * np.minimum(1, t / 0.09)) ** 2
        return hp(self.noise(len(t)), 6_000) * env * 0.12 * accent

    def snap(self):
        t = t_of(0.12)
        return bp(self.noise(len(t)), 1_800, 4_500) * np.exp(-t * 55) * 0.5

    def soft_kick(self):
        t = t_of(0.35)
        f = 48 + 60 * np.exp(-t * 35)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 0.6

    def warm_pad(self, notes, sec, cutoff=900):
        """Soft triangle-ish pad, low register, slow swell (no saws)."""
        t = t_of(sec)
        x = np.zeros_like(t)
        for m in notes:
            for det in (-0.06, 0.07):
                f = hz(m + det)
                ph = self.rng.random()
                x += np.sin(2 * np.pi * f * t + ph) + 0.3 * np.sin(2 * np.pi * 2 * f * t + ph) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
        x = lp(x, cutoff)
        env = np.minimum(1, t / 0.9) * np.minimum(1, (sec - t) / 0.9)
        return x * env / (len(notes) * 2) * 0.9

    def deep_kick(self):
        t = t_of(0.7)
        f = 42 + 70 * np.exp(-t * 30)
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5)
        beater = lp(self.noise(len(t)), 1_200) * np.exp(-t * 120) * 0.15
        return (body + beater) * 0.8

    def tom(self, m):
        t = t_of(0.9)
        f0 = hz(m)
        f = f0 * (1 + 0.35 * np.exp(-t * 25))
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5)
        skin = lp(self.noise(len(t)), 900) * np.exp(-t * 40) * 0.2
        return (body + skin) * 0.6

    def soft_snare(self):
        t = t_of(0.45)
        body = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 18) * 0.5
        noise = lp(bp(self.noise(len(t)), 300, 6_000), 3_800) * np.exp(-t * 11) * 0.6
        return (body + noise) * 0.55

    def rim(self):
        t = t_of(0.08)
        return (np.sin(2 * np.pi * 820 * t) * 0.6 + bp(self.noise(len(t)), 1_000, 3_000) * 0.4) * np.exp(-t * 70) * 0.4

    def _metal(self, n):
        t = np.arange(n) / SR
        x = sum(np.sign(np.sin(2 * np.pi * f * t + self.rng.random() * 6.28)) for f in (205.3, 304.4, 369.6, 522.7, 540.0, 800.0))
        return x / 6

    def ride(self, accent=1.0):
        n = int(1.6 * SR)
        t = np.arange(n) / SR
        x = hp(bp(self._metal(n), 3_000, 9_000), 2_500)
        ping = np.sin(2 * np.pi * 3_100 * t) * np.exp(-t * 9) * 0.15
        return (x * np.exp(-t * 2.8) * 0.18 + ping) * accent * 0.5

    def soft_hat(self, open_=False):
        n = int((0.35 if open_ else 0.09) * SR)
        t = np.arange(n) / SR
        x = hp(self._metal(n) * 0.6 + self.noise(n) * 0.4, 7_000)
        return x * np.exp(-t * (9 if open_ else 45)) * 0.16

    def swell(self, sec):
        """A reversed-cymbal swell into a downbeat, quiet."""
        n = int(sec * SR)
        t = np.arange(n) / SR
        x = hp(self._metal(n) * 0.5 + self.noise(n) * 0.5, 4_000)
        return x * (t / sec) ** 2.5 * 0.12

    def brush(self):
        t = t_of(0.22)
        return lp(hp(self.noise(len(t)), 1_500), 7_000) * np.exp(-t * 14) * 0.18


# ── harmony and melody ───────────────────────────────────────────────────────

# Roman numerals as (semitones above the tonic, chord tones above the root).
MAJ7, MIN7, ADD9, DOM7, MAJ, MIN = (0, 4, 7, 11), (0, 3, 7, 10), (0, 4, 7, 14), (0, 4, 7, 10), (0, 4, 7), (0, 3, 7)
PROGS = {
    'pop': [(0, MAJ), (7, MAJ), (9, MIN), (5, MAJ)],                  # I V vi IV
    'lift': [(0, ADD9), (9, MIN7), (5, MAJ7), (7, MAJ)],              # I vi IV V
    'lounge': [(2, MIN7), (7, DOM7), (0, MAJ7), (9, MIN7)],           # ii V I vi
    'sunny': [(5, MAJ7), (7, MAJ), (4, MIN7), (9, MIN7)],             # IV V iii vi
}
PENTA = (0, 2, 4, 7, 9)


def scale_notes(key, lo, hi):
    return [n for n in range(lo, hi + 1) if (n - key) % 12 in PENTA]


def motif(rng, steps):
    """A two-bar rhythm on an eighth grid: which eighths sound, and for how long."""
    pats = [
        [0, 3, 4, 6], [0, 2, 3, 6], [0, 1.5, 3, 4, 6], [0, 2, 4, 5, 6], [0, 3, 5, 6],
    ]
    p = pats[rng.integers(len(pats))]
    return [s for s in p if s < steps]


def melody(rng, key, chords, bars, beat, lo, hi):
    """Pentatonic, chord-tone-leaning, phrased A A' B A' in four-bar units."""
    notes = scale_notes(key, lo, hi)
    out = []
    phrases = {}
    for b in range(bars):
        unit = (b // 2) % 4  # A A' B A'
        tag = 'B' if unit == 2 else 'A'
        root, tones = chords[(b // 2) % len(chords)]
        if b % 2 == 1:
            continue
        if tag not in phrases:
            rhythm = [x for x in motif(rng, 8)] + [8 + x for x in motif(rng, 8)][:3]
            start = notes[len(notes) // 2 + rng.integers(-2, 3)]
            contour = np.cumsum(rng.choice([-2, -1, 1, 1, 2], len(rhythm)))
            phrases[tag] = (rhythm, start, contour)
        rhythm, start, contour = phrases[tag]
        vary = unit == 1 or unit == 3
        for k, s in enumerate(rhythm):
            idx = notes.index(start) + int(contour[k]) + (1 if vary and k == len(rhythm) - 1 else 0)
            idx = int(np.clip(idx, 0, len(notes) - 1))
            n = notes[idx]
            # land the first note of each bar on a chord tone
            if s in (0, 8):
                ct = [key + root + i + 12 * o for i in tones for o in range(-2, 4)]
                n = min(ct, key=lambda c: (abs(c - n), c))
                n = int(np.clip(n, lo, hi))
            out.append((b * 4 * beat + s * beat / 2, n))
    return out


# ── the styles ───────────────────────────────────────────────────────────────


def reverb(x, rng, sec=1.8, decay=3.2, lowcut=4_500):
    t = t_of(sec)
    ir = lp(rng.standard_normal(len(t)), lowcut) * np.exp(-t * decay)
    ir[: int(0.012 * SR)] = 0  # pre-delay
    ir /= np.sqrt(np.sum(ir**2)) + 1e-9
    return fftconvolve(x, ir)[: len(x)]


COMPS = ('marimba', 'guitar', 'keys', 'pizz', 'kalimba', 'pad', 'lowkeys', 'lowguitar')
LEADS = ('glock', 'kalimba', 'keys', 'guitar', 'marimba', 'none', 'lowkeys', 'lowguitar', 'lowmarimba')
GROOVES = ('shaker', 'folk', 'brushes', 'none', 'lofi', 'downtempo', 'halftime', 'toms', 'ridebeat')
BASSES = ('finger', 'walking', 'pedal', 'none')


def arrange(job):
    """Layers chosen independently: comp (the chords), lead (the melody),
    groove (percussion), bass, plus prog, key and tempo."""
    band = Band(job['seed'])
    rng = np.random.default_rng(job['seed'] + 11)
    comp, lead_kind, groove, bass_kind = job['comp'], job['lead'], job['groove'], job['bass']
    beat = 60 / job['bpm']
    bar = 4 * beat
    total = job['ms'] / 1000
    n = int(total * SR) + 3 * SR
    key = job['key']
    chords = PROGS[job.get('prog', 'pop')]
    bars = int(total / bar) + 2
    L, R = np.zeros(n), np.zeros(n)
    wetL, wetR = np.zeros(n), np.zeros(n)
    swing = job.get('swing', 0.0) * beat

    def put(x, at, gain, pan=0.0, wet=0.3):
        gl, gr = gain * np.sqrt(0.5 * (1 - pan)), gain * np.sqrt(0.5 * (1 + pan))
        place(L, x, at, gl)
        place(R, x, at, gr)
        place(wetL, x, at, gl * wet)
        place(wetR, x, at, gr * wet)

    def sw(k):  # swing the off-eighths
        return swing if (k * 2) % 2 == 1 else 0.0

    for b in range(bars):
        root, tones = chords[(b // 2) % len(chords)]
        at = b * bar
        r = key + root
        while r > key + 7:
            r -= 12
        voicing = [r + 12 + i for i in tones]

        # ── comp ──
        if comp == 'marimba':
            for k in range(4):
                for v in voicing[:3]:
                    put(band.mallet(v, 0.6, 'marimba'), at + k * beat + beat / 2 + swing, 0.16, -0.3, 0.25)
        elif comp == 'guitar':
            pick = [voicing[0], voicing[2] + 12, voicing[1] + 12, voicing[2] + 12,
                    voicing[0] + 12, voicing[2] + 12, voicing[1] + 12, voicing[2] + 12]
            for k, m in enumerate(pick):
                put(band.pluck(m, 1.6), at + k * beat / 2 + (swing if k % 2 else 0), 0.21 if k % 4 == 0 else 0.14,
                    -0.25 + 0.1 * (k % 2), 0.3)
        elif comp == 'keys':
            for k, d in ((0, 1.4), (1.5, 0.4), (2.5, 1.2)):
                for v in voicing:
                    put(band.epiano(v, d * beat + 0.4), at + k * beat + (swing if k % 1 else 0), 0.13, -0.2, 0.35)
        elif comp == 'pizz':
            for k in range(4):
                for v in voicing[:3]:
                    put(band.pluck(v, 0.5, bright=0.6), at + k * beat, 0.11, -0.35, 0.45)
        elif comp == 'kalimba':
            seq = [voicing[0] + 12, voicing[2] + 12, voicing[1] + 12, voicing[2] + 12]
            for k in range(8):
                put(band.mallet(seq[k % 4], 0.9), at + k * beat / 2 + (swing if k % 2 else 0), 0.14, -0.35, 0.4)

        elif comp == 'pad':
            if b % 2 == 0:
                put(band.warm_pad([v - 12 for v in voicing], 2 * bar + 0.9, job.get('padCut', 900)), at, 0.55, 0, 0.5)
        elif comp == 'lowkeys':
            for k, d in ((0, 1.6), (2.5, 1.3)):
                for v in voicing:
                    put(band.epiano(v - 12, d * beat + 0.5), at + k * beat, 0.16, -0.15, 0.45)
        elif comp == 'lowguitar':
            pick = [voicing[0] - 12, voicing[2], voicing[1], voicing[2], voicing[0], voicing[2], voicing[1], voicing[2]]
            for k, m in enumerate(pick):
                put(band.pluck(m, 2.0, bright=0.7), at + k * beat / 2 + (swing if k % 2 else 0), 0.24 if k % 4 == 0 else 0.17,
                    -0.25 + 0.1 * (k % 2), 0.4)
        if job.get('pad') and comp != 'pad' and b % 2 == 0:
            put(band.warm_pad([v - 12 for v in voicing], 2 * bar + 0.9, job.get('padCut', 800)), at, 0.4 * job['pad'], 0, 0.5)

        # ── bass ──
        if bass_kind == 'finger':
            for k, d in ((0, 1.5), (2.5, 0.5), (3, 1)):
                put(band.bass(r - 12, d * beat * 0.9), at + k * beat, 0.5, 0, 0.05)
        elif bass_kind == 'walking':
            for k, m in enumerate([r - 12, r - 5, r, r - 3]):
                put(band.bass(m, beat * 0.85), at + k * beat, 0.45, 0, 0.05)
        elif bass_kind == 'pedal':
            put(band.bass(r - 12, beat * 3.6), at, 0.42, 0, 0.1)

        # ── groove ── (enters on bar 2, so each piece opens gently)
        if b >= 2:
            if groove == 'shaker':
                for k in range(16):
                    put(band.shaker(1.0 if k % 2 else 0.6), at + k * beat / 4, 1.0, 0.35, 0.15)
                for k in (1, 3):
                    put(band.snap(), at + k * beat, 0.6, -0.15, 0.45)
            elif groove == 'folk':
                for k in (0, 2.5):
                    put(band.soft_kick(), at + k * beat, 0.55, 0, 0.05)
                for k in (1, 3):
                    put(band.snap(), at + k * beat, 0.55, 0.2, 0.5)
                for k in range(8):
                    put(band.shaker(0.8), at + k * beat / 2 + beat / 4, 0.8, 0.4, 0.15)
            elif groove == 'brushes':
                for k in range(4):
                    put(band.brush(), at + k * beat, 0.9 if k % 2 else 0.6, 0.3, 0.3)
                    put(band.brush(), at + k * beat + beat / 2 + swing, 0.4, 0.3, 0.3)
            elif groove == 'lofi':
                for k in (0, 1.75, 2.5):
                    put(band.soft_kick(), at + k * beat, 0.5, 0, 0.05)
                for k in (1, 3):
                    put(band.brush(), at + k * beat, 1.0, -0.1, 0.4)
                    put(band.snap(), at + k * beat, 0.25, -0.1, 0.6)
                for k in range(8):
                    put(band.shaker(0.6), at + k * beat / 2 + (swing if k % 2 else 0), 0.7, 0.4, 0.1)

        if b >= 2 and groove in ('downtempo', 'halftime', 'toms', 'ridebeat'):
            dw = job.get('drumWet', 0.55)
            if b % 4 == 0 and b >= 4:
                put(band.swell(bar * 0.9), at - bar * 0.9, 0.9, 0.2, 0.3)
            if groove == 'downtempo':
                for k in (0, 1.75, 2.5):
                    put(band.deep_kick(), at + k * beat, 0.75, 0, 0.12)
                for k in (1, 3):
                    put(band.soft_snare(), at + k * beat, 0.5, -0.05, dw)
                for k in range(8):
                    put(band.soft_hat(k == 7), at + k * beat / 2 + (swing if k % 2 else 0), 0.7 if k % 2 else 0.45, 0.35, 0.2)
            elif groove == 'halftime':
                put(band.deep_kick(), at, 0.8, 0, 0.12)
                put(band.deep_kick(), at + 2.75 * beat, 0.55, 0, 0.12)
                put(band.soft_snare(), at + 2 * beat, 0.6, 0, dw + 0.15)
                for k in range(4):
                    put(band.ride(1.0 if k % 2 == 0 else 0.7), at + k * beat, 0.8, 0.3, 0.3)
            elif groove == 'toms':
                put(band.deep_kick(), at, 0.75, 0, 0.12)
                put(band.deep_kick(), at + 2.5 * beat, 0.5, 0, 0.12)
                for k, m in ((1.5, 45), (3, 41), (3.5, 38)):
                    put(band.tom(m), at + k * beat, 0.5, -0.25 if m > 40 else 0.25, dw)
                put(band.rim(), at + 1 * beat, 0.45, -0.2, dw)
                for k in range(4):
                    put(band.ride(0.8), at + k * beat + beat / 2, 0.55, 0.35, 0.3)
            elif groove == 'ridebeat':
                for k in (0, 2):
                    put(band.deep_kick(), at + k * beat, 0.6, 0, 0.12)
                put(band.rim(), at + 3 * beat, 0.4, -0.2, dw)
                for k in range(8):
                    put(band.ride(1.0 if k % 2 == 0 else 0.55), at + k * beat / 2 + (swing if k % 2 else 0), 0.6, 0.3, 0.3)
                if b % 2 == 1:
                    put(band.tom(43), at + 3.5 * beat, 0.35, -0.2, dw)

    # ── lead ──
    if lead_kind != 'none':
        hi_lead = lead_kind in ('glock', 'kalimba')
        lo, hi = (key + 19, key + 31) if not hi_lead else (key + 19, key + 34)
        for when, m in melody(rng, key, chords, bars, beat, lo, hi):
            if when < 2 * bar:
                continue
            when += swing if (when / (beat / 2)) % 2 >= 1 else 0
            if lead_kind == 'glock':
                put(band.glock(m + 12, 1.6), when, 0.18, 0.15, 0.55)
            elif lead_kind == 'kalimba':
                put(band.mallet(m + 12, 1.2), when, 0.24, 0.2, 0.45)
            elif lead_kind == 'keys':
                put(band.epiano(m, 0.9), when, 0.22, 0.25, 0.4)
            elif lead_kind == 'guitar':
                put(band.pluck(m, 1.4, bright=1.4), when, 0.3, 0.25, 0.35)
            elif lead_kind == 'marimba':
                put(band.mallet(m, 1.0, 'marimba'), when, 0.3, 0.25, 0.4)
            elif lead_kind == 'lowkeys':
                put(band.epiano(m - 12, 1.2), when, 0.26, 0.2, 0.45)
            elif lead_kind == 'lowguitar':
                put(band.pluck(m - 12, 1.8, bright=0.9), when, 0.34, 0.2, 0.4)
            elif lead_kind == 'lowmarimba':
                put(band.mallet(m - 12, 1.3, 'marimba'), when, 0.36, 0.2, 0.45)

    wl = reverb(wetL, np.random.default_rng(1), sec=job.get('room', 3.2), decay=job.get('decay', 2.2))
    wr = reverb(wetR, np.random.default_rng(2), sec=job.get('room', 3.2), decay=job.get('decay', 2.2))
    out = np.stack([L + wl, R + wr], axis=1)
    out = np.stack([hp(out[:, 0], 40), hp(out[:, 1], 40)], axis=1)
    return out[: int(total * SR)]


# ── sound effects (light; placed on on-screen events, never ducked) ─────────


def sfx(name, rng):
    def env(t, d):
        return np.exp(-t * d)
    if name == 'click':  # a mouse button: bright tick + small body
        t = t_of(0.06)
        x = hp(rng.standard_normal(len(t)), 3_000) * env(t, 260) * 0.5
        x += np.sin(2 * np.pi * 1_900 * t) * env(t, 180) * 0.35 + np.sin(2 * np.pi * 420 * t) * env(t, 90) * 0.3
        return x * 0.55
    if name == 'tick':  # a checkbox: lighter, higher
        t = t_of(0.05)
        return (np.sin(2 * np.pi * 2_600 * t) * env(t, 150) + hp(rng.standard_normal(len(t)), 5_000) * env(t, 400) * 0.4) * 0.35
    if name in ('pickup', 'drop'):  # a soft wooden pop, rising or falling
        t = t_of(0.16)
        f0, f1 = (500, 900) if name == 'pickup' else (800, 380)
        f = f0 + (f1 - f0) * np.minimum(1, t / 0.08)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(t, 32) * 0.45
    if name == 'whoosh':  # a page change: soft filtered air
        t = t_of(0.55)
        sweep = np.sin(np.pi * np.minimum(1, t / 0.55)) ** 2
        return bp(rng.standard_normal(len(t)), 500, 3_500) * sweep * 0.09
    if name == 'pop':  # a panel appears
        t = t_of(0.18)
        f = 380 + 700 * np.minimum(1, t / 0.05)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(t, 26) * 0.35
    if name == 'chime':  # success: two glockenspiel notes, a fifth apart
        out = np.zeros(int(1.6 * SR))
        b = Band(5)
        place(out, b.glock(84, 1.4), 0, 0.9)
        place(out, b.glock(91, 1.4), 0.11, 0.9)
        return out
    if name == 'sparkle':  # the finale: a quick rising glock run
        out = np.zeros(int(2.0 * SR))
        b = Band(6)
        for k, m in enumerate((79, 84, 88, 91, 96)):
            place(out, b.glock(m, 1.4), k * 0.07, 0.7)
        return out
    raise ValueError(f'unknown sfx {name}')


SFX_GAIN = {'click': 0.5, 'tick': 0.45, 'pickup': 0.4, 'drop': 0.45, 'whoosh': 0.6, 'pop': 0.45, 'chime': 0.35, 'sparkle': 0.3}


def effects(job, n):
    rng = np.random.default_rng(99)
    L, R = np.zeros(n), np.zeros(n)
    for name, at, *rest in job.get('cues', []):
        pan = rest[0] if rest else 0.0
        x = sfx(name, rng) * SFX_GAIN[name] * job.get('fxLevel', 1.0)
        place(L, x, at, np.sqrt(0.5 * (1 - pan)))
        place(R, x, at, np.sqrt(0.5 * (1 + pan)))
    return np.stack([L, R], axis=1)


# ── ducking, edges, output ───────────────────────────────────────────────────


def decode(ffmpeg, path):
    raw = subprocess.run([ffmpeg, '-v', 'error', '-i', path, '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, '<i2').astype(float) / 32_768


def duck_gain(voice, depth=0.3, attack=0.04, release=0.6):
    hop = SR // 100
    frames = len(voice) // hop + 1
    env = np.array([np.mean(np.abs(voice[i * hop:(i + 1) * hop])) if i * hop < len(voice) else 0 for i in range(frames)])
    speaking = env > 0.012
    # hold through the short gaps between words, so the music does not pump
    hold = 0
    for i in range(frames):
        if speaking[i]:
            hold = 25
        elif hold > 0:
            speaking[i] = True
            hold -= 1
    g = np.empty(frames)
    cur = 1.0
    a, r = 0.01 / attack, 0.01 / release
    for i, s in enumerate(speaking):
        target = depth if s else 1.0
        cur += (target - cur) * min(1.0, a if target < cur else r)
        g[i] = cur
    return np.interp(np.arange(len(voice)), np.arange(frames) * hop, g)


BED_RMS = 0.07


def render(job, ffmpeg):
    music = arrange(job)
    mono = music.mean(axis=1)
    music *= BED_RMS * job.get('level', 1.0) / max(1e-9, rms(mono))
    voice = np.zeros(len(music))
    for path, at in job.get('voice', []):
        place(voice, decode(ffmpeg, path), at)
    music *= duck_gain(voice)[:, None]
    fin, fout = int(job.get('fadeInS', 1.0) * SR), int(job.get('fadeOutS', 2.5) * SR)
    music[:fin] *= np.linspace(0, 1, fin)[:, None]
    music[-fout:] *= np.linspace(1, 0, fout)[:, None]
    music = music + effects(job, len(music))
    music = np.clip(music, -1, 1)
    with wave.open(job['out'], 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((music * 32_767).astype('<i2').tobytes())


if __name__ == '__main__':
    spec = json.load(open(sys.argv[1]))
    for job in spec['jobs']:
        render(job, spec['ffmpeg'])
        print(f"rendered {job['id']} ({job['ms'] / 1000:.1f}s)", flush=True)
