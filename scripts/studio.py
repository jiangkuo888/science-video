"""Offline planning, one-at-a-time Hypit StoryFlow jobs, and local finishing."""
import argparse, csv, hashlib, json, re, shutil, subprocess, tempfile
import acceptance
import word_hook
import outro
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
KINDS = dict(script="text", image="image", video="video", voice="audio", music="audio")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def init(root):
    root.mkdir(parents=True, exist_ok=True)
    for f in ("episode.json", "models.json"):
        if not (root/f).exists():
            shutil.copyfile(ASSETS/f, root/f)


def caption_limit(ep):
    return 36 if ep.get("language","").lower().startswith("en") else 16


def check(ep):
    limit = caption_limit(ep)
    for k in ("title", "anchor", "mode", "look", "voice", "music", "shots"):
        require(ep.get(k), "缺少 " + k)
    require(isinstance(ep["shots"], list), "shots 应为数组")
    for i, s in enumerate(ep["shots"], 1):
        for k in ("say", "image", "motion", "check", "question", "leave"):
            require(isinstance(s.get(k), str) and s[k].strip(), f"{i} 缺少 {k}")
        if i>1:
            require(s.get("carry")==ep["shots"][i-2]["leave"],f"{i} 断链：carry 须引用上镜 leave")
            require(s.get("bridge") in ("空间","视角","时间","因果","用途","对照","语言","关系"),
                    f"{i} 请写明承接方式")
            require(str(s.get("change") or "").strip(),f"{i} 缺少具体变化 change")
            require(s["question"]!=ep["shots"][i-2]["question"],f"{i} 问题未推进")
        if i>=4 and len({x.get("bridge") for x in ep["shots"][i-3:i]})==1:
            print(f"提醒：到第 {i} 镜连续三次同一承接方式，请检查是否只是罗列")
        d = s.get("seconds")
        require(type(d) is int and 2 <= d <= 30, f"{i} seconds 需要 2–30 的整数")
        if s.get("label"):
            require(isinstance(s.get("reveal"), (int, float)) and 0 <= s["reveal"] <= d-.65,
                    f"{i} 大字需至少留 0.65 秒")
            require(len(s["label"]) <= limit//2, f"{i} 大字过长")
        if s.get("cues"):
            prev=0
            for start,stop,txt in s["cues"]:
                require(prev<=start<stop<=d and 0<len(txt)<=limit,f"{i} 字幕越界、重叠或过长")
                if s.get("product") and s.get("label") and acceptance.named(s["label"],txt):
                    raise SystemExit(f"{i} 底字幕不能提前透露或重复成品大字")
                if s.get("label") and start<s["reveal"] and s["label"] in txt:
                    print(f"提醒：镜头 {i} 的字幕在揭晓前出现答案")
                prev=stop
        elif len(short_caption(s))>limit:
            raise SystemExit(f"{i} 请在提交前用 cues 分句，每行最多 {limit} 字")
        if (len(s["say"].split()) > d*3 if limit==36 else len(re.sub(r"\W", "", s["say"])) > d*5):
            print(f"提醒：镜头 {i} 旁白较密，需试听")


def short_caption(s):
    text=s["say"].rstrip("。！？")
    if s.get("product") and s.get("label"):
        return re.sub(re.escape(s["label"])+r"[.!?。！？\s]*$", "", text, flags=re.I).rstrip(" ,，。:：—-")
    if s.get("label") and text.endswith(s["label"]):
        return re.sub(r"(就)?(叫做|叫|是)?$","",text[:-len(s["label"])]).rstrip("，。 ")
    return text


def tasks(ep, models):
    check(ep)
    def job(kind, prompt, **params):
        body = dict(models[kind])
        require(body.get("model"), "缺少模型 " + kind)
        body.update(prompt=prompt, modality=KINDS[kind])
        if params:
            body["parameters"] = {**body.get("parameters", {}), **params}
        return body
    pace = "美式英语，每秒约 2–3 个词。" if caption_limit(ep)==36 else "中文，每秒约 3.5 字。"
    yield "script", job("script", pace+"按以下草案写原创候选，保持 JSON 结构与字段，只输出 JSON。"
                        "从熟悉物体 anchor 出发，上镜 leave 必须逐字成为下镜 carry，说明衔接方式 bridge 和具体变化 change。"
                        "首秒熟悉实物，3秒内动作，5秒内首答，满30秒前至少五个独立新发现，间隔不超过8秒。"
                        "每项用真实可见的状态变化证明，静音遮字可懂。重复提问和算式拆分不计。给出可查证的 check，不虚构出处。"
                        "辨认类先线索后答案，自述类先建立关系再解释功能。首句提出贯穿全片的问题，开头只跟随同一件实物，禁止成品混剪。英文首问逐词、中文逐字，按实听时间在同一中心点依次弹出。中文先用熟悉场景解释陌生名词，口语化重写。每项成品标 product 序号和 name，成形时旁白完整说出品名并同步亮大字，结尾明确回答首问。"
                        "每项先演示过程再揭晓，口语因果完整。品名前短停，放慢并重读完整品名；大字随重音弹出回落，编号不透露总数。"
                        + json.dumps(ep, ensure_ascii=False))
    for i,s in enumerate(ep["shots"],1):
        p = f"{i:02}"
        yield p+"-image", job("image", ep["look"]+"\n"+s["image"]+"\n构图需看清："+s["leave"])
        yield p+"-video", job("video", ep["look"]+"\n首帧："+s["image"]+"\n"+s["motion"]+
                              " 最后看清："+s["leave"]+"。不生成字幕、对白或背景音乐。", duration=s["seconds"])
        if ep.get("language") == "zh-CN":
            continue
        voice = s["say"]
        if s.get("product") and models["voice"]["model"].startswith("seed-audio-"):
            voice = (ep["voice"] + " Briefly pause before the finished food name, slow down "
                     "and stress it with delighted emphasis. Say only the following once: "
                     + json.dumps(voice, ensure_ascii=False))
        yield p+"-voice", job("voice", voice)
    yield "music", job("music", ep["music"])


def plan(root, ep, jobs):
    chain=["# "+ep["title"],"从这里开始："+ep["anchor"]]
    for i,s in enumerate(ep["shots"],1):
        chain.append(f"## {i}　{s['question']}")
        if i>1:
            chain.append(f"沿用「{s['carry']}」 → {s['bridge']}变化 → {s['change']}")
        chain.extend([s["say"],"镜尾留下："+s["leave"],"核对："+s["check"]])
    (root/"chain.md").write_text("\n\n".join(chain),encoding="utf8")
    path = root/"requests"
    path.mkdir(exist_ok=True)
    for key,body in jobs.items():
        save(path/(key+".json"), body)
    with (root/"board.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["镜头","开始秒","结束秒","旁白","大字","亮字全片秒","首帧","运动","验收"])
        t=0
        for i,s in enumerate(ep["shots"],1):
            w.writerow([i,t,t+s["seconds"],s["say"],s.get("label",""),
                        t+s["reveal"] if s.get("label") else "",s["image"],s["motion"],s["check"]])
            t+=s["seconds"]
    print(f"{len(ep['shots'])} 镜 / {t} 秒 / {len(jobs)} 份候选请求，未提交。仅为草稿，须另行验收。声线指导：{ep['voice']}")


def asset(root,key):
    chosen=list((root/"media").glob(key+".*"))
    receipt=root/"jobs"/key/"result.json"
    if not chosen and receipt.exists():
        submitted=root/"jobs"/key/"submission.json"
        if submitted.exists():
            require(read(submitted)["request"]==read(root/"requests"/(key+".json")),
                    f"{key} 素材来自旧请求，请重新选片")
        chosen=[Path(x) for x in read(receipt)["files"]]
    require(len(chosen)==1 and chosen[0].is_file(), f"请在 media/ 放置一个 {key}.扩展名，或完成同名任务并选定版本")
    return chosen[0].resolve()


def send(root,jobs,key,submit,resume):
    require(key in jobs,"可用任务："+", ".join(jobs))
    cli=Path("scripts/storyflow.mjs").resolve()
    require(cli.exists(),"请从 Hypit 仓库根目录运行")
    body=jobs[key]
    dest=root/"jobs"/key
    req=root/"requests"/(key+".json")
    require(req.exists() and read(req)==body,"先重新 plan 并检查请求")
    lock=dest/"submission.json"
    cmd=["node",str(cli)]
    if resume:
        require(lock.exists(),"没有提交记录，无法恢复")
        require(read(lock)["request"]==body,"该回执属于旧请求，请从原工作版本恢复")
        token=read(lock)["key"]
        cmd+=["job","--key",token,"--wait","--modality",body["modality"]]
    else:
        require(not lock.exists() and not (dest/"result.json").exists(),"已有提交记录，请用 --resume 或创建新工作目录")
        digest=hashlib.sha256(str(dest).encode()+req.read_bytes())
        refs=[]
        if key.endswith("-video"):
            img=asset(root,key[:-5]+"image")
            refs=["--image",str(img)]
            digest.update(img.read_bytes())
        token="zhishi-"+digest.hexdigest()[:36]
        cmd+=["generate","--request-file",str(req),"--key",token]+refs
        if submit:
            dest.mkdir(parents=True,exist_ok=True)
            with lock.open("x",encoding="utf8") as f:
                json.dump(dict(key=token,request=body),f,ensure_ascii=False)
    cmd+=["--out",str(dest)]
    if submit or resume:
        subprocess.run(cmd,check=True)
        require((dest/"result.json").exists(),"尚未取得成品，检查回执，勿重复提交")
    else:
        print(subprocess.list2cmdline(cmd))


def run(*args):
    subprocess.run(["ffmpeg","-nostdin","-v","error","-n",*map(str,args)],check=True)


def duration(path,kind):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))
    track=next((x for x in data["streams"] if x["codec_type"]==kind),None)
    require(track is not None, f"{path} 缺少 {kind}")
    if kind=="video":
        require(abs(track["width"]/track["height"]-9/16)<.035,f"{path} 请先检查竖屏裁切")
    return float(track.get("duration") or data["format"]["duration"])


def timecode(t):
    cs=round(t*100)
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"


def caption(start,end,text,style):
    text=re.sub(r"[{}\\\r\n]","",text)
    return f"Dialogue: 0,{timecode(start)},{timecode(end)},{style},,0,0,0,,{text}\n"


def product_card(start, end, shot, english):
    """Keep the count separate so long names can wrap without giving away the total."""
    name = re.sub(r"[{}\\\r\n]", "", shot["label"]).strip()
    if english:
        name = name.upper()
    if len(name) > (11 if english else 5):
        splits = [k for k,c in enumerate(name) if c == " "] if english else []
        if splits or not english:
            mid = min(splits, key=lambda k: abs(k-len(name)/2)) if splits else len(name)//2
            name = name[:mid].rstrip() + r"\N" + name[mid:].lstrip()
    lines = name.split(r"\N")
    size = min(190, (1280 if english else 850)//max(1, max(map(len, lines))))
    y = 475 if len(lines)>1 else 416
    def line(text, tags):
        return f"Dialogue: 1,{timecode(start)},{timecode(end)},Answer,,0,0,0,,{{{tags}}}{text}\n"
    number = fr"\an5\pos(540,{y-(260 if len(lines)>1 else 155)})\fs67\bord6\fad(35,70)"
    style = (fr"\an5\pos(540,{y})\fs{size}\bord10\shad4\c&H49E4FF&\fad(20,70)"
             r"\fscx78\fscy78\t(0,105,\fscx108\fscy108)\t(105,195,\fscx100\fscy100)")
    return line(f"{shot['product']:02}", number) + line(name, style)


def render(root,ep,silent):
    acceptance.review(root,ep)
    require(not (root/"preview.mp4").exists(),"preview.mp4 已存在，请先归档")
    require(not (root/"film.mp4").exists(),"film.mp4 已存在，请先归档")
    fps=ep.get("fps",24)
    require(fps in (24,30),"请使用 24 或 30 fps")
    sub=(ASSETS/"base.ass").read_text(encoding="utf8")+"\n"
    t=0
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        wd=Path(tmp)
        parts=[]
        for i,s in enumerate(ep["shots"],1):
            p=f"{i:02}"
            vid=asset(root,p+"-video")
            voice=asset(root,p+"-voice")
            d=s["seconds"]
            vt=duration(vid,"video")
            at=duration(voice,"audio")
            require(vt>=d-.5/fps and .1<at<=d,f"{p} 画面 {vt:.2f}s 配音 {at:.2f}s，目标 {d}s，请改时长或重录，避免截断")
            end=t+d
            if s.get("product"):
                require("reveal" in s, f"{p} 内置渲染需填写镜内 reveal")
                sub+=product_card(t+s["reveal"],end,s,ep.get("language","").lower().startswith("en"))
            elif s.get("label"):
                sub+=caption(t+s["reveal"],end,s["label"],"Answer")
            lines=s.get("cues")
            if lines:
                prev=0
                for start,stop,txt in lines:
                    require(prev<=start<stop<=d and len(txt)<=caption_limit(ep),f"{p} 字幕越界、重叠或过长")
                    sub+=caption(t+start,t+stop,txt,"Speech")
                    prev=stop
            else:
                text=short_caption(s)
                if s.get("product"):
                    require(not acceptance.named(s["label"],text),f"{p} 请用 cues 避免提前透露或重复品名")
                reveal=s.get("reveal") if s.get("label") else None
                require(len(text)<=caption_limit(ep),f"{p} 请用 cues 分句")
                sub+=caption(t,t+(reveal or at),text,"Speech")
            part=wd/(p+".mkv")
            run("-i",vid,"-i",voice,"-map","0:v:0","-map","1:a:0","-vf",
                f"scale=1080:1920,setsar=1,fps={fps}",
                "-af","aresample=48000,apad","-t",d,"-c:v","libx264","-preset","veryfast",
                "-crf","16","-pix_fmt","yuv420p","-c:a","pcm_s16le","-ac","2",part)
            parts.append("file '"+part.name+"'")
            t=end
        (wd/"parts.txt").write_text("\n".join(parts),encoding="utf8")
        if str(ep.get("language","")).lower().startswith(("en","zh")):
            hook = ep.get("hook") or {}
            require(hook.get("fps")==fps, "请按成片帧率填写 episode.hook 和首问词界")
            sub = word_hook.apply(sub, {**hook, "language": ep["language"]})
        (wd/"captions.ass").write_text(sub,encoding="utf8")
        cmd=["ffmpeg","-nostdin","-v","error","-n","-f","concat","-safe","0","-i","parts.txt"]
        chain="[0:a]loudnorm=I=-16:TP=-2:LRA=8,aresample=48000"
        if not silent:
            music=asset(root,"music")
            require(duration(music,"audio")>=t,"配乐过短，请延长或另选")
            cmd+=["-i",str(music)]
            chain+=f"[v];[1:a]atrim=duration={t},loudnorm=I=-32:TP=-6:LRA=8,aresample=48000,afade=t=out:st={t-1}:d=1[m];[v][m]amix=inputs=2:duration=first:normalize=0"
        chain+=",alimiter=limit=0.89:level=0"
        cmd += outro.finish_args(ep.get("language", "zh-CN"), t, fps, 1080, chain, 1 if silent else 2)
        t += outro.SECONDS
        subprocess.run(cmd+[
                           "-t",str(t),"-c:v","libx264","-preset","veryfast","-crf","18","-c:a","aac",
                           "-b:a","192k","-movflags","+faststart","film.mp4"],cwd=wd,check=True)
        for kind in ("audio","video"):
            require(abs(duration(wd/"film.mp4",kind)-t)<.15,kind+" 时长异常")
        shutil.copyfile(wd/"captions.ass",root/"captions.ass")
        shutil.copyfile(wd/"film.mp4",root/"preview.mp4")
    print(root/"preview.mp4","仅供验收")


def whole_voice(ep, model):
    require(ep["language"] == "zh-CN", "整录请求用于中文")
    require(model.get("model") == "seed-audio-1.0", "请核对已确认的版本，本模板只支持 Seed Audio 1.0")
    seconds = round(sum(s["seconds"] for s in ep["shots"]))
    text = "\n".join(s["say"] for s in ep["shots"])
    return dict(model=model["model"], modality="audio",
                parameters={**model.get("parameters", {}), "duration": seconds,
                            "format": "wav", "sample_rate": "48000"},
                prompt=f"参考 @音频1 的音色。{ep['voice']} 自然连贯，提问带好奇，揭晓有惊喜。"
                       "先在动作句后换气，品名略放慢、重读，连着前导词读完。"
                       f"尽量在第{max(1,seconds-3)}秒前说完，末字完整收音，留两秒安静余量。"
                       "纯干声，无音效音乐，不复述参考，只读以下台词一次。\n"+text)


def check_order(root, ep, action, submit=False, key=None):
    if ep.get("language") != "zh-CN":
        return
    if action == "job" and submit and (key or "").endswith("-voice"):
        raise SystemExit("中文须使用全篇整录，禁止提交逐镜配音。请按 references/bilingual.md 操作")
    if action == "render" and "voice_source" in ep:
        raise SystemExit("逐镜 render 会拆分中文旁白。请按 references/bilingual.md 将原始整轨配入无字母版")
    if ep.get("production_scope") == "zh-only":
        return
    if action in ("render", "accept", "voice-plan") or (action == "job" and submit and key != "script"):
        from check_pair import check_version
        en = root.parent / "en-US"
        require((en/"film.mp4").is_file(), "先完成同集英文成片验收，再制作中文版")
        check_version(en, "en-US")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["init","plan","voice-plan","job","render","review-draft","review-plan","review-cut","accept"])
    parser.add_argument("--template",action="store_true",help="创建空白复核记录，不代表通过")
    parser.add_argument("root",type=Path)
    parser.add_argument("key",nargs="?")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--submit",action="store_true")
    group.add_argument("--resume",action="store_true")
    parser.add_argument("--no-music",action="store_true")
    a=parser.parse_args()
    root=a.root.resolve()
    if a.action=="init":
        init(root)
        (root/"media").mkdir(exist_ok=True)
        return
    ep=read(root/"episode.json")
    check_order(root,ep,a.action,a.submit,a.key)
    if a.action == "voice-plan":
        acceptance.review(root,ep,draft=True)
        path = root/"voice-request.json"
        require(not path.exists(), "请先归档上次 voice-request.json")
        save(path, whole_voice(ep,read(root/"models.json")["voice"]))
        print("已生成全篇整录请求，未提交。提交时务必附上已确认的参考音频。", path)
        return
    if a.action in ("plan","job","render"):
        jobs=dict(tasks(ep,read(root/"models.json")))
    if a.action=="plan":
        plan(root,ep,jobs)
    elif a.action in ("review-draft","review-plan","review-cut"):
        acceptance.review(root,ep,final=a.action=="review-cut",create=a.template,draft=a.action=="review-draft")
    elif a.action=="accept":
        acceptance.accept(root,ep)
    elif a.action=="job":
        if a.submit and a.key != "script":
            acceptance.review(root,ep,draft=a.key.endswith(("-image","-voice")))
        send(root,jobs,a.key,a.submit,a.resume)
    else:
        if (root/"jobs").exists():
            for key,body in jobs.items():
                if (root/"jobs"/key/"submission.json").exists():
                    require(read(root/"requests"/(key+".json"))==body,"请先 plan 更新请求")
        render(root,ep,a.no_music)


if __name__=="__main__":
    main()
