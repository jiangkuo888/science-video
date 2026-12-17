"""Replace opening speech cues with a fixed-center, frame-timed English or Chinese question."""
import json
import re
import sys
from pathlib import Path


def apply(ass, hook):
    zh = hook.get("language", "en").lower().startswith("zh")
    if zh:
        question = re.sub(r"[，、,\s]", "", hook["question"])
        if not re.fullmatch(r"[\u3400-\u9fff]+[？?]", question):
            raise ValueError("中文首问用汉字，数字写成读音，末尾保留问号")
        words = list(question[:-1])
        words[-1] += "？"
    else:
        words = hook["question"].upper().split()
    frames, fps = hook["frames"], hook["fps"]
    if (not words or not words[-1].endswith(("?", "？")) or len(frames) != len(words)+1
            or fps not in (24, 30) or frames[0] != 0 or any(type(f) != int for f in frames)
            or any(b-a < 2 for a,b in zip(frames,frames[1:])) or re.search(r"[{}\\]",hook["question"])):
        raise ValueError("首问需从第 0 帧开始，每字或每词至少两帧，末尾另填退场帧")
    width, height = [int(re.search(r"PlayRes"+axis+r":\s*(\d+)",ass)[1]) for axis in "XY"]
    scale = width/720
    style = "Reveal" if "Style: Reveal," in ass else "Answer"
    highlights = {w.upper().rstrip("?？") for w in hook.get("emphasis", [])}
    keep = []
    for line in ass.splitlines():
        if line.startswith("Dialogue:"):
            _, start, end, kind, actor, *_ = line.split(",", 5)
            def sec(t):
                h,m,s = t.split(":")
                return int(h)*3600+int(m)*60+float(s)
            if sec(start) < (round(frames[-1]/fps*100)/100 if zh else frames[-1]/fps) - .001:
                if kind not in ("Speech","VO") and actor != "Hook":
                    raise ValueError("首问与其他图层重叠，请复核")
                if sec(end) > frames[-1]/fps+.01:
                    raise ValueError("请先按问句边界拆分字幕")
                continue
        keep.append(line)
    def stamp(f):
        cs = round(f/fps*100) if zh else f*100//fps
        return f"0:{cs//6000:02}:{cs//100%60:02}.{cs%100:02}"
    for word, a, b in zip(words,frames,frames[1:]):
        gold = word.rstrip("?？") in highlights
        size = round(min(134 if gold else 110, 909/len(word))*scale)
        peak = 115 if gold else 106
        t = 70 if b-a > 4 else 40
        color = r"\1c&H47DBFF&" if gold else ""
        anim = fr"\fscx88\fscy88\t(0,{t},0.65,\fscx{peak}\fscy{peak})\t({t},{min(215,(b-a)*960//fps)},1.45,\fscx100\fscy100)"
        tags = fr"\an5\pos({width//2},{height//2})\fnImpact\b0\fs{size}\bord{4*scale:g}\shad{3*scale:g}\fsp1{color}{anim}"
        if zh:
            size = round((170 if gold else 142)*scale)
            peak = 114 if gold else 106
            anim = fr"\fscx85\fscy85\t(0,60,\fscx{peak}\fscy{peak})\t(60,155,\fscx100\fscy100)"
            tags = fr"\an5\pos({width//2},{height//2})\fnMicrosoft YaHei\b1\fs{size}\bord{5*scale:g}\shad{4*scale:g}{color}{anim}"
        keep.append(f"Dialogue: 3,{stamp(a)},{stamp(b)},{style},Hook,0,0,0,,{{{tags}}}{word}")
    return "\n".join(keep)+"\n"


if __name__ == "__main__":
    src, spec, out = map(Path, sys.argv[1:])
    result = apply(src.read_text("utf-8-sig"), json.loads(spec.read_text("utf-8-sig")))
    with out.open("x",encoding="utf8") as f:
        f.write(result)
