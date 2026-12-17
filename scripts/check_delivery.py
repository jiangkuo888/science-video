"""Offline validation of a Feishu overview readback and two anonymous downloads."""
import argparse
import hashlib
import json
from pathlib import Path


def unique(items, label):
    if len(items) != 1:
        raise ValueError(f"{label} 应唯一，实际 {len(items)} 项")
    return items[0]


def digest(path):
    with Path(path).open("rb") as stream:
        if not stream.read(1):
            raise ValueError(f"空文件 {path}")
        stream.seek(0)
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(values, episode, zh, en):
    header, *rows = values

    def column(name):
        return unique([i for i, v in enumerate(header) if v == name], name)

    key, col = column("期号"), column("视频网盘链接")
    row = unique([r for r in rows if len(r) > key and r[key] == episode], episode)
    cell = row[col] if len(row) > col else None
    if not isinstance(cell, list):
        raise ValueError("缺少双语富文本链接")
    links = [x for x in cell if isinstance(x, dict) and x.get("type") == "url"]
    if len(links) != 2 or zh[0] == en[0]:
        raise ValueError("应有两个不同的定稿链接")
    hashes = []
    for language, (url, approved, downloaded) in (("中文", zh), ("英文", en)):
        link = unique([x for x in links if language in x.get("text", "")], language)
        if link.get("link") != url or not url.startswith("https://") or "/file/" not in url:
            raise ValueError(f"{language}链接与上传回执不一致或不是文件链接")
        if Path(approved).samefile(downloaded):
            raise ValueError("请提供独立下载文件")
        original = digest(approved)
        if original != digest(downloaded):
            raise ValueError(f"{language}下载文件与定稿不一致")
        hashes.append(original)
    if hashes[0] == hashes[1]:
        raise ValueError("双语定稿文件完全相同")
    return hashes


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("overview", type=Path)
    cli.add_argument("episode")
    for flag in ("--zh", "--en"):
        cli.add_argument(flag, required=True, nargs=3, metavar=("URL", "FINAL", "DOWNLOAD"))
    args = cli.parse_args()
    values = json.loads(args.overview.read_text("utf-8-sig"))["values"]
    print("链接与本地文件核对通过，SHA-256", *check(values, args.episode, args.zh, args.en))
