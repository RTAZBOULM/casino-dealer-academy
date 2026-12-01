"""Sons de l'application, synthétisés au premier lancement (aucun fichier externe).

Les fichiers .wav sont écrits dans assets/sounds/ avec le module standard
`wave`, puis joués avec QSoundEffect. Si le multimédia n'est pas disponible,
l'application fonctionne simplement sans son.
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

from config import SOUNDS_DIR

RATE = 44100


def _write(path: Path, samples: list[float]) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32000))
                               for s in samples))


def _card(rng: random.Random) -> list[float]:
    """Glissement de carte : bruit filtré avec enveloppe rapide."""
    n = int(RATE * 0.16)
    out, prev = [], 0.0
    for i in range(n):
        t = i / n
        env = (t / 0.08) if t < 0.08 else math.exp(-(t - 0.08) * 9)
        prev = prev * 0.55 + rng.uniform(-1, 1) * 0.45
        out.append(prev * env * 0.55)
    return out


def _chip(rng: random.Random) -> list[float]:
    """Claquement de jeton : deux clics brefs et résonants."""
    n = int(RATE * 0.12)
    out = [0.0] * n
    for start, f in ((0, 3100), (int(RATE * 0.035), 2600)):
        for i in range(start, n):
            t = (i - start) / RATE
            out[i] += math.sin(2 * math.pi * f * t) * math.exp(-t * 70) * 0.45
            out[i] += rng.uniform(-1, 1) * math.exp(-t * 200) * 0.25
    return out


def _tones(freqs, dur=0.11, gap=0.0, decay=6.0, vol=0.35) -> list[float]:
    out: list[float] = []
    for f in freqs:
        n = int(RATE * dur)
        for i in range(n):
            t = i / RATE
            env = min(1, t * 200) * math.exp(-t * decay)
            out.append((math.sin(2 * math.pi * f * t) + 0.3 * math.sin(4 * math.pi * f * t)) * env * vol)
        out.extend([0.0] * int(RATE * gap))
    return out


SOUND_BUILDERS = {
    "card": lambda r: _card(r),
    "chip": lambda r: _chip(r),
    "ok": lambda r: _tones([880, 1320], 0.12),
    "error": lambda r: _tones([220, 180], 0.16, decay=4, vol=0.3),
    "levelup": lambda r: _tones([523, 659, 784, 1046], 0.13, decay=3.5),
    "flip": lambda r: _card(r)[: int(RATE * 0.08)],
}


def ensure_sounds() -> dict[str, Path]:
    SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    paths = {}
    for name, build in SOUND_BUILDERS.items():
        p = SOUNDS_DIR / f"{name}.wav"
        if not p.exists():
            _write(p, build(rng))
        paths[name] = p
    return paths


class SoundPlayer:
    """Joue les sons générés ; silencieux si désactivé ou indisponible."""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self.effects = {}
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect
            for name, path in ensure_sounds().items():
                pool = []
                for _ in range(3):  # plusieurs instances pour superposer les sons
                    e = QSoundEffect()
                    e.setSource(QUrl.fromLocalFile(str(path)))
                    e.setVolume(0.55)
                    pool.append(e)
                self.effects[name] = [pool, 0]
        except Exception:  # pragma: no cover - multimédia absent
            self.effects = {}

    def play(self, name: str) -> None:
        if not self.enabled or name not in self.effects:
            return
        pool, i = self.effects[name]
        pool[i].play()
        self.effects[name][1] = (i + 1) % len(pool)
