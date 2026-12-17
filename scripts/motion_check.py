"""Compare adjacent decoded luma frames. Low motion is a review cue, not a failure."""
import argparse
from fractions import Fraction
import hashlib
import json
import subprocess as sp

import numpy as np


def short_shots(cuts, frames, limit=3):
    """Include the edges. A stray opening frame needs only one detected cut."""
    edges = [0, *cuts, frames]
    return [{"first": a, "last": b - 1} for a, b in zip(edges, edges[1:])
            if 0 < b - a <= limit]


def measure(path):
    rate = Fraction(sp.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                     '-show_entries', 'stream=avg_frame_rate',
                                     '-of', 'csv=p=0', path], text=True).strip())
    cmd = ['ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf',
           'scale=180:320,format=gray', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-']
    prev = None
    low, near, n = [], 0, 0
    cuts = []
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        while buf := proc.stdout.read(180*320):
            if len(buf) != 180*320:
                raise ValueError("Incomplete decoded frame")
            cur = np.frombuffer(buf, np.uint8).astype(np.int16)
            if prev is not None:
                delta = float(np.abs(cur-prev).mean())
                if delta > 26:
                    cuts.append(n)
                if delta < .3:
                    low.append(n-1)
                if delta < .1:
                    near += 1
            prev = cur
            n += 1
    if proc.returncode or not n:
        raise ValueError(f"Decode failed: {path}")
    audio = hashlib.sha256()
    cmd = ['ffmpeg', '-v', 'error', '-i', path, '-map', '0:a:0?', '-vn',
           '-c:a', 'copy', '-f', 'data', '-']
    with sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.DEVNULL) as proc:
        while data := proc.stdout.read(65536):
            audio.update(data)
    return dict(file=str(path), frames=n, fps=str(rate), below_0_1=near,
                cut_candidates=cuts, short_shots=short_shots(cuts, n),
                below_0_3=len(low), pair_start_frames=low,
                audio_sha256=audio.hexdigest() if not proc.returncode else None)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('videos', nargs='+')
    print(json.dumps([measure(path) for path in p.parse_args().videos], indent=2))
