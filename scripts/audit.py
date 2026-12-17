"""Summarize the Hypit Douyin sample CSV. Never interpret likes as views."""
import csv, sys, statistics, argparse
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path)
    p.add_argument("--since",default="")
    a=p.parse_args()
    with a.csv.open(encoding="utf-8-sig",newline="") as f:
        rows={}
        for x in csv.DictReader(f):
            if x["发布日期（北京时间）"] >= a.since:
                rows[x["作品链接"].split("?")[0]]=x
    if not rows:
        sys.exit("没有样本")
    likes=[int(x["点赞"]) for x in rows.values()]
    print(f"去重 {len(rows)} 条，点赞中位数 {statistics.median(likes):g}。每百赞互动为次数比，播放未知。")
    print("|作品|发布日期|秒|赞|每百赞收藏|每百赞分享|每百赞评论|\n|---|---|---:|---:|---:|---:|---:|")
    for link,x in sorted(rows.items(),key=lambda t:-int(t[1]["点赞"])):
        n=int(x["点赞"])
        ratios=[f"{100*int(x[k])/n:.1f}" if n else "—" for k in ("收藏","分享","评论")]
        name=x["作品"].split("#")[0].replace("|","丨").strip()
        print("|"+"|".join([f"[{name}]({link})",x["发布日期（北京时间）"],x["时长秒"],str(n),*ratios])+"|")


if __name__=="__main__":
    main()
