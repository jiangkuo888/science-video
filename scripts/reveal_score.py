"""Render the soybean episode's original instrumental arrangement at new reveal times."""

import argparse
import json
from pathlib import Path


def score_times(ep):
    t = 0
    times = [0.0]
    for shot in ep["shots"]:
        if shot.get("product"):
            offset = shot.get("reveal")
            at = shot.get("answer_at", t + offset if offset is not None else None)
            if at is None or not t <= at < t + shot["seconds"] or not at > times[-1]:
                raise ValueError("品名起音必须递增且位于镜内")
            times.append(at)
        t += shot["seconds"]
    if len(times) != 9:
        raise ValueError("这首编曲适用于八个品名，其他数量需重新安排乐句")
    return times, t


def render(times, seconds, target):
    import numpy as np
    from scipy.io.wavfile import write
    from scipy.signal import butter, sosfilt

    R = 48000
    rng = np.random.default_rng(471)
    dr, keys, low, lead = [
        np.zeros((round(seconds * R), 2), np.float32) for _ in range(4)
    ]

    def add(bus, s, x, p=0):
        i = max(0, int(s * R))
        a = bus[i : i + len(x)]
        a += x[: len(a), None] * np.sqrt([1 - p, 1 + p])

    def clock(d):
        return np.arange(int(d * R)) / R

    pi = 2 * np.pi

    def noise(t, l, h):
        x = sosfilt(
            butter(2, [l, h], fs=R, btype="bandpass", output="sos"),
            rng.standard_normal(len(t)),
        )
        return x / np.std(x)

    def kit(s, k, v):
        t = clock(0.37)
        if k == "K":
            x = np.sin(pi * (55 * t + 2.65 * (1 - np.exp(-t * 47)))) * np.exp(
                -15 * t
            ) + 0.14 * noise(t, 700, 3700) * np.exp(-400 * t)
            add(dr, s, x * v * 0.77)
        elif k == "S":
            x = (
                noise(t, 890, 8000)
                * 0.22
                * sum(
                    np.exp(-np.maximum(t - a, 0) * 41) * (t >= a)
                    for a in [0, 0.008, 0.017]
                )
            )
            add(
                dr,
                s,
                v * (x + 0.39 * np.sin(pi * 192 * t) * np.exp(-32 * t)) * 0.58,
                0.09,
            )
        else:
            add(
                dr,
                s,
                noise(t, 6600, 15200)
                * np.exp(-t * (22 if k == "O" else 78))
                * v
                * 0.111,
                rng.uniform(-0.32, 0.32),
            )

    def note(s, n, d, v, k, p=0):
        t = clock(d + 0.15)
        f = 440 * 2 ** ((n - 69) / 12)
        q = pi * f * t
        env = np.minimum(1, t * 400) * np.exp(-np.maximum(0, t - d) * 42)
        if k == "bass":
            q += 0.27 * (1 - np.exp(-t * 110))
            x = (
                np.sin(q)
                + 0.62 * np.sin(2 * q) * np.exp(-t * 5)
                + 0.31 * np.sin(3 * q) * np.exp(-t * 8)
                + 0.16 * np.sin(5 * q) * np.exp(-t * 21)
            )
            add(low, s, 0.48 * v * env * np.tanh(x * 1.3) * np.exp(-t * 2.9))
        elif k == "ep":
            x = (
                np.sin(q + 0.65 * np.sin(2 * q) * np.exp(-t * 14))
                + 0.24 * np.sin(q * 1.004)
                + 0.1 * np.sin(4.01 * q) * np.exp(-6 * t)
            )
            add(keys, s, 0.134 * v * env * x * np.exp(-t * 3), p)
        elif k == "chick":
            x = sum(np.sin(q * h) * np.exp(-t * h * 9) for h in range(1, 6))
            add(
                keys,
                s,
                v * 0.097 * env * (x + 0.3 * noise(t, 800, 4000) * np.exp(-90 * t)),
                p,
            )
        else:
            x = (
                np.sin(q)
                + 0.32 * np.sin(2 * q) * np.exp(-t * 12)
                + 0.22 * np.sin(4.017 * q) * np.exp(-t * 21)
            )
            add(lead, s, 0.205 * v * env * x * np.exp(-t * 6), p)

    ch = {
        "F": (29, [57, 60, 64, 67]),
        "G": (31, [53, 59, 62, 69]),
        "a": (33, [55, 60, 64, 71]),
        "d": (38, [53, 60, 64, 69]),
        "C": (36, [55, 59, 64, 69]),
        "e": (40, [55, 59, 62, 67]),
        "A": (33, [55, 61, 64, 70]),
    }

    sections = [
        (10, "FGC"),
        (16, "CaFG"),
        (10, "aeF"),
        (14, "dGeA"),
        (18, "dGeaG"),
        (22, "CaFedG"),
        (12, "FeA"),
        (40, "dGCaFeadGG"),
    ]
    for j, (beats, seq) in enumerate(sections):
        step = (times[j + 1] - times[j]) / beats

        def at(i, start=times[j], interval=step):
            return start + i * interval

        for i in range(beats):
            b = i % 4
            r, cs = ch[seq[i // 4]]
            sparse = (j == 0 and i < 4) or (j == 7 and i < 8)
            if i == beats - 1:
                for x, v in [(0, 0.44), (0.28, 0.26), (0.5, 0.38)]:
                    if j in [1, 4, 6, 7]:
                        kit(at(i + x), "S", v)
                continue
            if b in [0, 2] and (b == 0 or not sparse):
                kit(at(i), "K", 1 if b == 0 else 0.82)
            if b % 2 and not sparse:
                kit(at(i) + 0.009, "S", 0.81)
            if b == 1 and i % 8 == 1 and not sparse:
                kit(at(i + 0.53), "K", 0.76)
            if not sparse:
                kit(at(i), "H", 0.47)
                kit(at(i + 0.52), "O" if i % 8 == 7 else "H", 0.79)
                if j >= 4 and b in (1, 3):
                    kit(at(i + 0.78), "H", 0.36)
            if b in (0, 2):
                note(
                    at(i) + 0.006,
                    r if b == 0 else r + (7 if i % 8 == 6 else 0),
                    0.25,
                    0.94,
                    "bass",
                )
            if not sparse and b in (1, 3):
                note(at(i + 0.52), r + (12 if b == 1 else 7), 0.12, 0.66, "bass")
            if b == 0 or (b == 2 and not sparse):
                for l, n in enumerate(cs):
                    note(
                        at(i + (0 if b == 0 else 0.51)) + 0.008 * l,
                        n,
                        0.48 if b == 0 else 0.14,
                        0.79,
                        "ep",
                        (-0.43 + 0.26 * l),
                    )
            if b in (1, 3) and not sparse:
                for l, n in enumerate(cs[1:]):
                    note(
                        at(i + (0.28 if b == 1 else 0.53)) + 0.007 * l,
                        n,
                        0.077,
                        0.66,
                        "chick",
                        0.35,
                    )
            if i == 0 or (i % 8 == 4 and i < beats - 2):
                motif = (
                    [cs[2] + 12, cs[1] + 12, cs[3] + 12]
                    if i == 0
                    else [cs[1] + 12, cs[2] + 12]
                )
                for l, n in enumerate(motif):
                    note(
                        at(i + [0, 0.52, 0.78][l]),
                        n,
                        0.19,
                        [1, 0.48, 0.60][l],
                        "mallet",
                        [-0.16, 0.27, 0.03][l],
                    )
    for i, n in enumerate([60, 64, 67, 71, 74, 79]):
        note(times[-1] + 0.022 * i, n, 0.93, 1, "ep", (i - 2) * 0.2)
    for i, n in enumerate([76, 79, 84]):
        note(times[-1] + 0.145 * i, n, 0.6, 0.91, "mallet")
    note(times[-1], 36, 0.77, 1, "bass")
    kit(times[-1], "K", 1)
    for track in [keys, lead]:
        for sec, g in [(0.061, 0.12), (0.119, 0.09), (0.234, 0.13), (0.472, 0.08)]:
            n = int(R * sec)
            track[n:] += g * track[:-n, ::-1]

    def save(name, x):
        write(name, R, (np.clip(x, -0.99, 0.99) * 32767).astype(np.int16))

    # Resolve the final chord if the narration ends well before the picture.
    if seconds - times[-1] >= 3.5:
        for j, n in enumerate([67, 72, 76, 79, 84]):
            note(times[-1] + 1.08 + j * 0.23, n, 0.42, 0.86, "mallet", 0.17 * (-1) ** j)
        for n in [53, 60, 64, 67, 72]:
            note(seconds - 2.18, n, 1.5, 0.78, "ep")
        note(seconds - 2.18, 36, 1.2, 0.94, "bass")
        kit(seconds - 2.18, "K", 0.83)
        for n in [60, 64, 67, 74, 79]:
            note(seconds - 1.27, n, 1, 0.82, "ep")
        note(seconds - 1.27, 36, 0.78, 0.88, "bass")
    song = low + keys + lead + dr
    song[-24000:] *= np.linspace(1, 0, min(24000, len(song)))[:, None]
    save(target, 0.82 * np.tanh(song))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    if args.target.exists():
        parser.error("输出已存在，请换文件名")
    render(*score_times(json.loads(args.episode.read_text("utf-8-sig"))), args.target)
