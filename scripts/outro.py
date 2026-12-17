"""Attach the approved localized outro once, after the body subtitles and mix."""
from pathlib import Path

SECONDS = 3
ASSETS = Path(__file__).resolve().parents[1] / "assets" / "outro"


def finish_args(language, seconds, fps, width, audio="[0:a]anull", index=1):
    if language not in ("en-US", "zh-CN"):
        raise ValueError("Choose en-US or zh-CN for the fixed outro")
    asset = ASSETS / (language + ".mp4")
    if not asset.is_file():
        raise FileNotFoundError(f"Provide a 3-second portrait outro with audio at {asset} (see README.md)")
    fmt = "aresample=48000,aformat=channel_layouts=stereo"
    video = f"fps={fps},setsar=1,format=yuv420p"
    graph = (
        f"{audio},{fmt},apad,atrim=duration={seconds},asetpts=PTS-STARTPTS[body_a];"
        f"[0:v]trim=duration={seconds},setpts=PTS-STARTPTS,{video},ass=captions.ass[body_v];"
        f"[{index}:v]scale={width}:{width*16//9},{video},setpts=PTS-STARTPTS[tail_v];"
        f"[{index}:a]{fmt},atrim=duration={SECONDS},asetpts=PTS-STARTPTS[tail_a];"
        "[body_v][body_a][tail_v][tail_a]concat=n=2:v=1:a=1[out_v][out_a]"
    )
    return ["-i", str(asset), "-filter_complex", graph, "-map", "[out_v]", "-map", "[out_a]"]
