"""Compare timed reveals with a speech-only SRT. This cannot verify audible speech."""
import argparse
import json
from pathlib import Path
import re


def named(name, phrase):
    if not isinstance(name, str) or not isinstance(phrase, str):
        return False
    words = re.findall(r"\w+", name.casefold())
    if not words:
        return False
    pattern = r"[\W_]+".join(map(re.escape, words))
    if name.isascii():
        pattern = r"(?<!\w)" + pattern + r"(?!\w)"
    return bool(re.search(pattern, phrase.casefold()))


def seconds(value):
    h, m, s = value.replace(",", ".").split(":")
    return int(h)*3600 + int(m)*60 + float(s)


def missing(titles, transcript):
    if not titles:
        raise ValueError("Empty product list")
    cues = []
    for block in re.split(r"\n\s*\n", transcript.strip()):
        _, timing, text = block.split("\n", 2)
        start, end = map(seconds, timing.split("-->"))
        cues.append((start, end, text))
    errors = []
    for item in titles:
        name, a, b = item["food"], item["start"], item["end"]
        speech = " ".join(t for x, y, t in cues if x < b and y > a)
        if not named(name, speech):
            errors.append(name)
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timing", type=Path)
    parser.add_argument("speech", type=Path)
    args = parser.parse_args()
    titles = json.loads(args.timing.read_text("utf-8-sig"))
    errors = missing(titles, args.speech.read_text("utf-8-sig"))
    if errors:
        raise SystemExit("揭晓时段缺少口播品名，请复听：" + ", ".join(errors))
    print(f"{len(titles)} 项文字命中，仍须闭眼实听，确认指的是成品。")
