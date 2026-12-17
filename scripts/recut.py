"""Recut CFR 720x1280 24p originals against a locked AAC mix. No generation."""
import argparse
import json
from pathlib import Path
import subprocess as sp
import tempfile
import outro

import cv2 as cv
import numpy as np

SIZE = (720, 1280)
FPS = 24


def timeline(cuts):
    start = 0
    for end, name, first, stop, *options in cuts:
        if not (0 <= first < stop and start < end and Path(name).name == name):
            raise ValueError(f"Invalid range or filename at {start}: {name}")
        if len(options) > 1:
            raise ValueError("Expected at most one crop")
        crop = options[0] if options else None
        if crop:
            w, h, x, y = crop
            if min(w, h) <= 0 or min(x, y) < 0 or x+w > 720 or y+h > 1280:
                raise ValueError(f"Invalid crop {crop}")
        if (stop-first)/(end-start) < .7:
            print(f"Review slow motion {start/FPS:.2f}s: {stop-first} -> {end-start} frames")
        yield start, end, name, first, stop, crop
        start = end


def positions(length, count, cadence=None):
    """Optional phase correction only for measured periodic stalls within one cut."""
    times = np.linspace(0, length-1, count)
    if cadence:
        if length != count or cadence[0] != 0 or not all(
                a < b for a, b in zip(cadence, cadence[1:] + [len(cadence)])):
            raise ValueError("Cadence requires a 1x cut and ascending offsets starting at zero")
        for i in range(count-1):
            times[i] = min(length-1, i-i % len(cadence)+cadence[i % len(cadence)])
    return times


def frames(path, first, stop, crop, times):
    cap = cv.VideoCapture(str(path))
    try:
        if not cap.isOpened() or abs(cap.get(cv.CAP_PROP_FPS)-FPS) > .001:
            raise ValueError(f"Expected 24 fps source: {path}")
        if stop > cap.get(cv.CAP_PROP_FRAME_COUNT) or not cap.set(cv.CAP_PROP_POS_FRAMES, first):
            raise ValueError(f"Source range unavailable: {path} [{first},{stop})")

        def read():
            ok, frame = cap.read()
            if not ok or frame.shape[:2] != SIZE[::-1]:
                raise ValueError(f"Expected readable 720x1280 frames: {path}")
            if crop:
                w, h, x, y = crop
                return cv.resize(frame[y:y+h, x:x+w], SIZE, interpolation=cv.INTER_CUBIC)
            return frame

        def small(frame):
            return cv.cvtColor(cv.resize(frame, (360, 640)), cv.COLOR_BGR2GRAY)

        def warp(frame, flow, amount):
            offset = cv.resize(flow, SIZE)*(2*amount)
            return cv.remap(frame, grid+offset, None, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)

        dis = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_FAST)
        grid = np.indices(SIZE[::-1], dtype='float32')[::-1].transpose(1, 2, 0).copy()
        i, right = -1, read()
        for time in times:
            while i < int(time):
                left, i = right, i+1
                right = read() if i < stop-first-1 else left
                flow = None
            z = time-i
            if z < .001:
                yield left
            elif z > .999:
                yield right
            else:
                if flow is None:
                    a, b = small(left), small(right)
                    # Large jumps may be internal cuts. Never interpolate between EDL rows.
                    flow = False if cv.absdiff(a, b).mean() > 48 else (
                        dis.calc(b, a, None), dis.calc(a, b, None))
                if flow:
                    yield cv.addWeighted(warp(left, flow[0], z), 1-z,
                                         warp(right, flow[1], 1-z), z, 0)
                else:
                    yield right if z >= .5 else left
    finally:
        cap.release()


def render(root, out, language):
    cuts = json.loads((root/'cuts.json').read_text('utf-8-sig'))
    phases = root/'cadence.json'
    cadence = json.loads(phases.read_text('utf-8-sig')) if phases.exists() else {}
    rows = list(timeline(cuts))
    mix = root/'mix.m4a'
    duration = float(sp.check_output(['ffprobe', '-v', 'error', '-select_streams', 'a:0',
                                      '-show_entries', 'stream=duration', '-of', 'csv=p=0', mix]))
    if not rows or abs(duration-rows[-1][1]/FPS) > 1/FPS:
        raise ValueError("Audio and picture differ by more than one frame")
    lines = (root/'captions.ass').read_text('utf-8-sig').splitlines()
    out.mkdir(parents=True, exist_ok=True)
    outputs = ['captions.ass', 'clean.mp4', 'preview.mp4']
    if any((out/f).exists() for f in outputs+['film.mp4']):
        raise FileExistsError("Choose a fresh output directory")
    cv.setNumThreads(4)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        wd = Path(tmp)
        (wd/'captions.ass').write_text('\n'.join(
            line for line in lines if ',Food,,' not in line and not line.startswith('Style: Food,')
        )+'\n', 'utf8')
        codec = ['-c:v', 'libx264', '-preset', 'veryfast', '-c:a', 'copy', '-movflags', '+faststart']
        cmd = ['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '720x1280',
               '-r', '24', '-i', '-', '-i', mix.resolve(), '-map', '0:v', '-map', '1:a:0',
               *codec, '-crf', '14', '-pix_fmt', 'yuv420p', 'clean.mp4']
        with sp.Popen(cmd, cwd=wd, stdin=sp.PIPE) as proc:
            for start, end, name, first, stop, crop in rows:
                times = positions(stop-first, end-start, cadence.get(str(start)))
                for frame in frames(root/(name+'.mp4'), first, stop, crop, times):
                    proc.stdin.write(frame.tobytes())
        if proc.returncode:
            raise sp.CalledProcessError(proc.returncode, cmd)
        sp.run(['ffmpeg', '-v', 'error', '-i', 'clean.mp4', *outro.finish_args(language, rows[-1][1]/FPS, FPS, SIZE[0]),
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-c:a', 'aac',
                '-b:a', '224k', '-movflags', '+faststart', 'preview.mp4'], cwd=wd, check=True)
        for f in outputs:
            (wd/f).rename(out/f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--language', required=True, choices=('en-US', 'zh-CN'))
    args = parser.parse_args()
    render(args.source, args.output, args.language)
