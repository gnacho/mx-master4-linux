#!/usr/bin/env python3
import os, sys, time, struct

DEV = "/dev/hidraw3"
DEVICE_INDEX = 0x01
HAPTIC_FEATURE = 0x0B  # feature index 11, visto en `solaar show`
SWID = 0x02

WAVEFORMS = {
    "sharp_change": 0x00, "damp_change": 0x01, "sharp_collision": 0x02,
    "damp_collision": 0x03, "subtle_collision": 0x04, "happy": 0x05,
    "angry": 0x06, "completed": 0x07, "square": 0x08, "wave": 0x09,
    "firework": 0x0A, "mad": 0x0B, "knock": 0x0C, "jingle": 0x0D,
    "ringing": 0x0E, "whisper": 0x1B,
}

def pkt(feature, func_nibble, params=b""):
    b3 = (func_nibble << 4) | SWID
    data = bytes([feature, b3]) + params
    data = data.ljust(18, b"\x00")
    return bytes([0x11, DEVICE_INDEX]) + data

def send(fd, packet, read_reply=True):
    os.write(fd, packet)
    if not read_reply:
        return None
    # leer respuestas hasta encontrar la nuestra (feature, func matching)
    end = time.time() + 1.5
    feat = packet[2]
    fn = packet[3] >> 4
    while time.time() < end:
        r = os.read(fd, 64)
        if len(r) >= 4 and r[0] == 0x11 and r[1] == DEVICE_INDEX and r[2] == feat and (r[3] >> 4) == fn:
            return r
    return None

def main():
    if len(sys.argv) < 2 or sys.argv[1] not in WAVEFORMS:
        print("Uso: mx-haptic.py <waveform>  |  disponibles:", ", ".join(WAVEFORMS))
        sys.exit(1)
    wave = WAVEFORMS[sys.argv[1]]
    level = int(sys.argv[2]) if len(sys.argv) > 2 else 60

    fd = os.open(DEV, os.O_RDWR)
    # 1. asegurarse de que háptico está activado al nivel dado (func 2 = SetLevel)
    send(fd, pkt(HAPTIC_FEATURE, 0x02, bytes([0x01, level])))
    # 2. reproducir el waveform (func 4 = PlayWaveform)
    send(fd, pkt(HAPTIC_FEATURE, 0x04, bytes([wave])))
    os.close(fd)
    print(f"haptic: {sys.argv[1]} (0x{wave:02x}) nivel={level}")

if __name__ == "__main__":
    main()
