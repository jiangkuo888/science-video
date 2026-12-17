"""Check the two approved language cuts without generating or modifying media."""
import argparse
import json
from pathlib import Path
import subprocess

from acceptance import digest, fail, review


def check_version(root, locale):
    ep = json.loads((root/"episode.json").read_text("utf-8-sig"))
    if ep.get("language") != locale:
        fail(f"{root} 应标记为 {locale}")
    review(root, ep)
    review(root, ep, final=True)
    film = root/"film.mp4"
    if not film.is_file() or digest(film) != digest(root/"preview.mp4"):
        fail(f"{locale} 成片缺失或与已验收预览不同")
    ids = [s["product"] for s in ep["shots"] if s.get("product")]
    if ids != list(range(1,len(ids)+1)):
        fail(f"{locale} 成品序号不连续")
    audio = subprocess.check_output(["ffmpeg","-v","error","-i",str(film),
                                     "-map","0:a:0","-c:a","pcm_s16le","-f","hash","-"])
    return ids, audio


def check_pair(en, zh):
    left, audio_en = check_version(en, "en-US")
    right, audio_zh = check_version(zh, "zh-CN")
    if left != right:
        fail("中英文成品序号不一致，请逐镜查漏")
    if audio_en == audio_zh:
        fail("两版音轨完全相同，请检查是否漏换配音")
    print(f"两版成片与验收预览一致，计数成品各 {len(left)} 项。语言、术语和对应关系仍须实听核对。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("en",type=Path)
    parser.add_argument("zh",type=Path)
    args = parser.parse_args()
    check_pair(args.en,args.zh)
