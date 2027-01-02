"""SadiqueOS original system sounds generator.

OpenKylin/UKUI sounds copy NAHI kiye: un ka package GPL-3 hai lekin
Ubuntu mein alag sounds package nahi, poora theme package lena parta
jo SadiqueOS look se takrata. Yeh sounds yahin sine harmonics se
original banayi gayi hain, soft chime style mein. Dobara banane ke
liye: python3 make_sounds.py
"""
import math, struct, sys, wave
from pathlib import Path

RATE = 44100
# name: [(frequency Hz, start s, duration s, gain)]
SOUNDS = {
    'login':              [(523.25, 0.00, 0.55, 0.50), (659.25, 0.14, 0.55, 0.45), (783.99, 0.28, 0.80, 0.50)],
    'logout':             [(783.99, 0.00, 0.50, 0.45), (659.25, 0.14, 0.50, 0.42), (523.25, 0.28, 0.75, 0.45)],
    'device-connected':   [(659.25, 0.00, 0.35, 0.45), (987.77, 0.12, 0.45, 0.45)],
    'device-disconnected':[(987.77, 0.00, 0.35, 0.42), (659.25, 0.12, 0.45, 0.42)],
    'notification':       [(880.00, 0.00, 0.45, 0.40), (1318.51, 0.10, 0.50, 0.30)],
    'error':              [(392.00, 0.00, 0.40, 0.45), (311.13, 0.16, 0.55, 0.45)],
    'screenshot':         [(1567.98, 0.00, 0.18, 0.35), (2093.00, 0.07, 0.25, 0.30)],
}

def render(notes):
    total = max(start + dur for _f, start, dur, _g in notes) + 0.05
    frames = [0.0] * int(total * RATE)
    for freq, start, dur, gain in notes:
        first = int(start * RATE)
        for i in range(int(dur * RATE)):
            t = i / RATE
            # Soft attack, exponential decay; halki harmonic warmth.
            env = min(1.0, t / 0.012) * math.exp(-3.2 * t / dur)
            sample = (math.sin(2 * math.pi * freq * t)
                      + 0.25 * math.sin(4 * math.pi * freq * t)
                      + 0.08 * math.sin(6 * math.pi * freq * t))
            frames[first + i] += gain * env * sample
    peak = max(1e-9, max(abs(s) for s in frames))
    scale = min(1.0, 0.85 / peak)
    return b''.join(struct.pack('<h', int(max(-1.0, min(1.0, s * scale)) * 32767))
                    for s in frames)

if __name__ == '__main__':
    here = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    here.mkdir(parents=True, exist_ok=True)
    for name, notes in SOUNDS.items():
        with wave.open(str(here / (name + '.wav')), 'wb') as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(RATE)
            out.writeframes(render(notes))
        print(name + '.wav')
