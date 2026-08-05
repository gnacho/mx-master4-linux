#!/usr/bin/env python3
"""Reproduce un waveform háptico en el Logitech MX Master 4.

Usa la librería `logitech_receiver` (la misma que usa Solaar) para localizar
el ratón y reproducir la vibración por la feature HAPTIC. No necesita conocer
el hidraw ni el device index a mano.

Requisito: tener Solaar instalado (la librería viene con él).

Uso:  mx-haptic.py <waveform> [level] [device_index]
Ej.:  mx-haptic.py wave
      mx-haptic.py knock 60
"""
import sys

from logitech_receiver import base, receiver
from logitech_receiver.hidpp20_constants import SupportedFeature as C

HAPTIC_FEATURE = C.HAPTIC

WAVEFORMS = {
    "sharp_change": 0x00, "damp_change": 0x01, "sharp_collision": 0x02,
    "damp_collision": 0x03, "subtle_collision": 0x04, "happy": 0x05,
    "angry": 0x06, "completed": 0x07, "square": 0x08, "wave": 0x09,
    "firework": 0x0A, "mad": 0x0B, "knock": 0x0C, "jingle": 0x0D,
    "ringing": 0x0E, "whisper": 0x1B,
}


def find_mx4():
    """Devuelve el device MX Master 4 de cualquier receiver, o None.
    NO cierra el receiver: el device se usa justo después y el proceso termina."""
    for info in base.receivers():
        r = receiver.create_receiver(base, info)
        if not r:
            continue
        for d in r:
            if d.online and "MX Master 4" in str(d.name):
                return d
    return None


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in WAVEFORMS:
        print("Uso: mx-haptic.py <waveform> [level]  |  disponibles:", ", ".join(WAVEFORMS))
        sys.exit(1)
    wave = WAVEFORMS[sys.argv[1]]
    level = int(sys.argv[2]) if len(sys.argv) > 2 else 60

    d = find_mx4()
    if d is None:
        print("ERROR: no encuentro el MX Master 4 conectado.", file=sys.stderr)
        sys.exit(1)

    # 1. asegurarse de que el háptico está activado al nivel dado (SetLevel fn 0x20)
    d.feature_request(HAPTIC_FEATURE, 0x20, 0x01, level)
    # 2. reproducir el waveform (PlayWaveform fn 0x40)
    d.feature_request(HAPTIC_FEATURE, 0x40, wave)
    print(f"haptic: {sys.argv[1]} (0x{wave:02x}) nivel={level} en {d.name}")


if __name__ == "__main__":
    main()
