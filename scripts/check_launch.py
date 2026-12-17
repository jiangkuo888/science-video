"""Compare the draft A:N rows with a Feishu valueRange, without publishing."""
import json
import sys
from pathlib import Path
from struct import unpack


def check(draft, saved):
    rows = saved["values"]
    if not draft or len(rows) != len(draft):
        raise ValueError("回读行数与计划不一致")
    seen, comments = set(), set()
    for a, b in zip(draft, rows):
        if len(a) < 14 or len(b) < 14:
            raise ValueError("缺少发布管理 A:N 字段")
        key = tuple(a[:2])
        if key in seen or (a[0], a[13]) in comments:
            raise ValueError(f"{key} 重复平台或置顶评论")
        seen.add(key)
        comments.add((a[0], a[13]))
        for i in (0, 1, 2, 3, 4, 5, 6, 8, 9, 12, 13):
            if not isinstance(a[i], str) or not a[i].strip() or a[i] != b[i]:
                raise ValueError(f"{key} {chr(65+i)} 列为空或与本地稿不一致")
        if not a[3].strip().endswith(("?", "？")):
            raise ValueError(f"{key} 标题须用问句，保留开场问题的悬念")
        image = b[7]
        if not isinstance(image, dict) or image.get("type") != "embed-image":
            raise ValueError(f"{key} 缺少飞书封面")
        with Path(a[8]).open("rb") as f:
            header = f.read(24)
        size = (image.get("width"), image.get("height"))
        if not all(size):
            raise ValueError(f"{key} 请复核封面尺寸")
        if header.startswith(b"\x89PNG"):
            w, h = unpack(">II", header[16:24])
            # Feishu also returns cached previews scaled to 1280 on the long side.
            scale = min(1, 1280 / max(w, h))
            if size not in ((w, h), (round(w * scale), round(h * scale))):
                raise ValueError(f"{key} 封面与本地原图或等比预览尺寸不符")
    print(f"{len(rows)} 条运营稿与飞书匹配，封面已嵌入。仍须审稿并核查活动和授权。")


if __name__ == "__main__":
    check(*(json.loads(Path(p).read_text("utf-8-sig")) for p in sys.argv[1:]))
