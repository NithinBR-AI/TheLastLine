"""Generate the four handoff sounds from scratch: Python standard library only, no samples, no licences.

Run from backend/:  python scripts/gen_sounds.py
Writes four WAV files (22.05 kHz, 16-bit, mono) to app/static/sounds/, where the app serves them.

1. switchboard.wav  when you come back to Elias: a plug click, two bursts of line burr, a second click (1.6 s)
2. conductor.wav    before the Conductor: a distant two-note train whistle (1.8 s)
3. stationmaster.wav before the Stationmaster: a three-note station chime (2.0 s)
4. her.wav          before her: about a second of platform wind (1.3 s)

Twilio plays them with <Play> before each session (app/api/inbound.py, app/voice/twiml.py). The same seed gives
the same sounds every run, up to floating-point rounding on another platform.
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

RATE = 22050
HERE = Path(__file__).resolve().parents[1] / "app" / "static" / "sounds"
TAU = 2 * math.pi


def silence(seconds: float) -> list[float]:
    return [0.0] * int(seconds * RATE)


def mix(base: list[float], add: list[float], at: float, gain: float = 1.0) -> None:
    start = int(at * RATE)
    for i, v in enumerate(add):
        if start + i < len(base):
            base[start + i] += v * gain


def lowpass(x: list[float], cutoff: float) -> list[float]:
    a = 1 - math.exp(-TAU * cutoff / RATE)
    out, y = [], 0.0
    for v in x:
        y += a * (v - y)
        out.append(y)
    return out


def fade(x: list[float], fade_in: float, fade_out: float) -> list[float]:
    n, fi, fo = len(x), int(fade_in * RATE), int(fade_out * RATE)
    for i in range(n):
        g = 1.0
        if fi and i < fi:
            g *= i / fi
        if fo and i > n - fo:
            g *= max(0.0, (n - i) / fo)
        x[i] *= g
    return x


def echo(x: list[float], delay: float, decay: float, taps: int) -> list[float]:
    out = x + [0.0] * int(delay * taps * RATE)
    for t in range(1, taps + 1):
        d, g = int(delay * t * RATE), decay ** t
        for i, v in enumerate(x):
            out[i + d] += v * g
    return out


def normalise(x: list[float], peak: float = 0.7) -> list[float]:
    m = max(abs(v) for v in x) or 1.0
    return [v * peak / m for v in x]


def write(name: str, x: list[float]) -> None:
    with wave.open(str(HERE / name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)) for v in x))
    print(f"{name}: {len(x) / RATE:.2f} s")


def click(rng: random.Random, length: float = 0.03) -> list[float]:
    n = int(length * RATE)
    return [rng.uniform(-1, 1) * math.exp(-i / (n / 6)) for i in range(n)]


def switchboard(rng: random.Random) -> list[float]:
    out = silence(1.6)
    mix(out, lowpass(click(rng), 3000), 0.0, 0.9)
    # The old UK line burr: 400 Hz and 450 Hz together, two short bursts.
    for start in (0.18, 0.78):
        burst = [0.5 * (math.sin(TAU * 400 * i / RATE) + math.sin(TAU * 450 * i / RATE)) for i in range(int(0.4 * RATE))]
        mix(out, fade(lowpass(burst, 1800), 0.02, 0.04), start, 0.35)
    mix(out, lowpass(click(rng, 0.025), 2500), 1.36, 0.8)
    return fade(out, 0.0, 0.05)


def whistle_note(rng: random.Random, freq: float, length: float) -> list[float]:
    n, out = int(length * RATE), []
    for i in range(n):
        t = i / RATE
        f = freq * (1 + 0.004 * math.sin(TAU * 5.5 * t))   # a slight wobble of steam
        tone = math.sin(TAU * f * t) + 0.35 * math.sin(TAU * 2 * f * t) + 0.2 * math.sin(TAU * 1.5 * f * t)
        out.append(0.7 * tone + 0.45 * rng.uniform(-1, 1))   # breath in the whistle
    return fade(out, 0.08, 0.15)


def conductor(rng: random.Random) -> list[float]:
    out = silence(1.5)
    mix(out, whistle_note(rng, 523.25, 0.55), 0.0)     # C5
    mix(out, whistle_note(rng, 440.0, 0.75), 0.6)      # A4, longer, falling away
    distant = lowpass(lowpass(out, 1400), 2200)        # far down the line: soft and dull
    return fade(echo(distant, 0.11, 0.35, 3), 0.0, 0.2)


def bell(freq: float, length: float) -> list[float]:
    n, out = int(length * RATE), []
    partials = ((1.0, 1.0), (2.0, 0.45), (2.76, 0.25), (5.4, 0.08))   # a struck bar, not a pure tone
    for i in range(n):
        t = i / RATE
        out.append(sum(a * math.sin(TAU * freq * m * t) * math.exp(-t * (2.2 + m)) for m, a in partials))
    return out


def stationmaster(rng: random.Random) -> list[float]:
    out = silence(2.0)
    for at, freq in ((0.0, 659.25), (0.38, 523.25), (0.76, 392.0)):   # E5, C5, G4: a falling station chime
        mix(out, bell(freq, 1.2), at, 0.9)
    return fade(lowpass(out, 4000), 0.0, 0.25)


def her(rng: random.Random) -> list[float]:
    n, out, b = int(1.3 * RATE), [], 0.0
    for i in range(n):
        b = 0.985 * b + 0.06 * rng.uniform(-1, 1)          # brown noise: low and soft
        t = i / RATE
        swell = 0.55 + 0.45 * math.sin(TAU * 0.6 * t - 1.2)  # one slow gust
        out.append(b * swell)
    return fade(lowpass(out, 900), 0.35, 0.45)


if __name__ == "__main__":
    rng = random.Random(2247)   # the 22:47
    for name, make in (("switchboard.wav", switchboard), ("conductor.wav", conductor),
                       ("stationmaster.wav", stationmaster), ("her.wav", her)):
        write(name, normalise(make(rng)))
