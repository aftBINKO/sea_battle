"""Собрать звук заставки: data/sound/splash.ogg.

    python tools/splash_sound.py

Записей здесь нет, всё считается: морзянка «ZF» эхолотом, пока плывут рожки,
бульки, всплески, аккорд под «zer0», колокольчики под буквы. Удары стоят на
отметках самой заставки (data/python/splash.py) — сдвинул там, собери заново.

Прыжок нарочно мягкий, а главный удар — приземление: первый вариант щёлкал на
вылете, и Роман его забраковал. Нужны numpy (tools/requirements.txt) и ffmpeg.
"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, ".")
from data.python.splash import (BEEPS, DUCK, END, GONE, LAND, LEAP, LETTER,  # noqa: E402
                                WORD, swim)

OUT = Path("data/sound/splash.ogg")

RATE = 48000
LENGTH = 6.4

#: Громкость: прежний звук заставки был на том же уровне
LOUDNESS = 0.062

#: Призвуки колокольчика: во сколько раз выше, громкость, затухание
BELL = ((1, 1, 0.42), (2, 0.3, 0.26), (3.01, 0.12, 0.14))

#: Ноты семи букв «Fantasy» и аккорд под «zer0»
LETTERS = (440.0, 523.25, 587.33, 698.46, 880.0, 1046.5, 1174.66)
CHORD = (73.42, 146.83, 220.0, 293.66, 349.23)

rng = np.random.default_rng(4)
dry = np.zeros((int(LENGTH * RATE), 2))
wet = np.zeros_like(dry)


def ticks(length):
    return np.arange(int(length * RATE)) / RATE


def swell(t, attack, decay):
    """Плавный подъём и затухание — без щелчка в начале"""
    up = 0.5 - 0.5 * np.cos(np.pi * np.minimum(1, t / attack))
    return up * np.exp(-np.maximum(0, t - attack) / decay)


def chirp(length, start, stop, curve=1.0):
    """Тон, который едет с одной высоты на другую"""
    t = ticks(length)
    return np.sin(2 * np.pi * np.cumsum(start + (stop - start) * (t / length) ** curve) / RATE)


def noise(length, low, high, tilt=0.0):
    """Шум в полосе частот"""
    n = int(length * RATE)
    spectrum = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / RATE)
    spectrum *= 1 / (1 + (low / np.maximum(f, 1)) ** 6) / (1 + (f / high) ** 6) \
        * (np.maximum(f, 20) / 1000) ** tilt
    out = np.fft.irfft(spectrum, n)
    return out / np.abs(out).max()


def put(signal, at, gain=1.0, pan=0.0, echo=0.0):
    """Положить звук в запись; pan — от -1 (слева) до 1 (справа)"""
    angle, i = (pan + 1) * np.pi / 4, int(at * RATE)
    both = np.column_stack([signal * np.cos(angle), signal * np.sin(angle)]) * gain * 1.414
    both = both[:max(0, len(dry) - i)]
    dry[i:i + len(both)] += both
    wet[i:i + len(both)] += both * echo


def splash(at, power, attack=0.06, top=3200):
    """Вода набегает, а не щёлкает; верх срезан. Следом падают капли"""
    t = ticks(1.2)
    put(noise(1.2, 260, top, -0.35) * swell(t, attack, 0.2), at, 0.34 * power, 0, 0.3)
    for side in (-0.5, 0.5):
        put(noise(1.2, 1400, top * 1.8, -0.3) * swell(t, attack * 2, 0.28), at + 0.03,
            0.09 * power, side, 0.35)
    put(chirp(0.5, 105, 46, 0.4) * swell(ticks(0.5), 0.022, 0.14), at, 0.5 * power)
    for _ in range(int(12 * power)):
        f = rng.uniform(700, 1500)
        put(chirp(0.04, f, f * 1.7, 0.7) * swell(ticks(0.04), 0.008, 0.011),
            at + rng.uniform(0.25, 0.85), 0.035 * power, rng.uniform(-0.8, 0.8), 0.5)


def bubbles(at, count, up, gain):
    for i in range(count):
        f = 230 + 48 * i if up else 640 - 44 * i
        put(chirp(0.065, f, f * 1.8, 0.6) * swell(ticks(0.065), 0.012, 0.02),
            at + i * 0.05 + rng.uniform(0, 0.012),
            gain * (1 if up else 1 - i / (count + 2)), (-1) ** i * 0.3, 0.35)


def compose():
    # Море дышит под всем остальным и стихает уже в меню
    t = ticks(LENGTH)
    put(noise(LENGTH, 90, 700, -0.6) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.31 * t))
        * np.minimum(1, t / 0.4) * np.clip((END + 0.9 - t) / 1.2, 0, 1), 0, 0.07)

    # Эхолот. Эхо только у последнего сигнала: с ним у каждого морзянка
    # сливалась в гул и на слух не читалась
    for at, length in BEEPS:
        t = ticks(length + 0.012)
        x, near = swim(at)
        put((np.sin(2 * np.pi * 784 * t) + 0.12 * np.sin(4 * np.pi * 784 * t))
            * np.minimum(1, t / 0.008) * np.clip((length + 0.01 - t) / 0.014, 0, 1),
            at, 0.15 * (0.7 + 0.3 * near), x * 2, 0.5 if at == BEEPS[-1][0] else 0.05)

    bubbles(DUCK, 6, True, 0.13)
    put(noise(0.5, 300, 2000) * np.sin(np.pi * ticks(0.5) / 0.5) ** 2, LEAP - 0.26, 0.13, 0, 0.2)
    splash(LEAP, 0.5, 0.11, 2400)

    splash(LAND, 0.9, 0.035)
    t = ticks(2.6)
    for f in CHORD:
        put(sum(np.sin(2 * np.pi * f * h * (1 + d) * t) / h ** 1.6
                for h in (1, 2, 3) for d in (-0.002, 0.002)) * swell(t, 0.05, 0.8), LAND, 0.085, 0, 0.4)
    t = ticks(1.6)
    for i, f in enumerate(LETTERS):
        put(sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / d) for k, a, d in BELL)
            * np.minimum(1, t / 0.004), WORD + i * LETTER, 0.1, -0.45 + 0.15 * i, 0.5)

    splash(GONE, 0.6, 0.05)
    bubbles(GONE + 0.2, 9, False, 0.1)


def master():
    """Простор, общая громкость, мягкий потолок"""
    t = ticks(1.6)
    out = dry.copy()
    for side in range(2):
        tail = noise(1.6, 150, 3500, -0.3) * np.exp(-t / 0.36)
        tail[:int(0.012 * RATE)] = 0
        tail /= np.sqrt((tail ** 2).sum())
        n = 1 << int(np.ceil(np.log2(len(out) + len(tail))))
        out[:, side] += np.fft.irfft(np.fft.rfft(wet[:, side], n) * np.fft.rfft(tail, n), n)[:len(out)] * 0.55
    out *= np.clip((LENGTH - ticks(LENGTH)) / 0.7, 0, 1)[:, None]
    out *= LOUDNESS / np.sqrt((out[:int(END * RATE)] ** 2).mean())
    loud = np.abs(out) > 0.45
    out[loud] = (np.sign(out) * (0.45 + 0.3 * np.tanh((np.abs(out) - 0.45) / 0.3)))[loud]
    return out


def main():
    compose()
    out = master()
    with tempfile.TemporaryDirectory() as folder:
        raw = Path(folder) / "splash.wav"
        with wave.open(str(raw), "wb") as file:
            file.setnchannels(2)
            file.setsampwidth(2)
            file.setframerate(RATE)
            file.writeframes((out * 32767).astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
                        "-c:a", "libvorbis", "-q:a", "6", str(OUT)], check=True)
    print(f"{OUT}: {OUT.stat().st_size // 1024} КБ, {LENGTH} с")


if __name__ == "__main__":
    main()
