"""Bind manual editorial evidence to an exact script or cut. No media generation."""
import hashlib
import json
import math
import re
import shutil
from product_check import named


def fail(message):
    raise SystemExit("验收未通过：" + message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def blank():
    return dict(at=None, discovery="", before="", action="", after="", link="")


def evidence(obj, field, context):
    s = obj.get(field)
    normalized = re.sub(r"[\W_]+", "", s.casefold()) if isinstance(s, str) else ""
    if normalized in {"", "pass", "yes", "ok", "通过", "待定", "无", "同上", "todo"}:
        fail(f"{context} 需要具体证据 {field}")
    return normalized


def number(v):
    return type(v) in (float, int) and math.isfinite(v)


def verify(record, seconds, final=False):
    for field in ("opening_subject", "opening_motion"):
        evidence(record, field, "开头连续镜头")
    if record.get("opening_continuous") is not True or record.get("opening_cutaways") != []:
        fail("开头必须跟随同一实物至首次局部揭晓，禁止混剪、插入预告或跳景")
    for field in ("main_question", "payoff", "question_link"):
        evidence(record, field, "首尾呼应")
    q, a = record.get("question_at"), record.get("payoff_at")
    if not record["main_question"].strip().endswith(("?", "？")) or not number(q) or not 0 <= q <= 1:
        fail("首秒须开口提出全片问题")
    if not number(a) or not q < a < seconds or a < seconds - min(8, seconds / 3):
        fail("结尾须兑现全片问题")
    for field in ("audience", "opening", "contrast"):
        evidence(record, field, "首镜")
    first = record.get("recognize_at")
    change = record.get("action_at")
    if not number(first) or not 0 <= first <= 1:
        fail("首秒无法辨认实物")
    if not number(change) or not 0 <= change <= 3:
        fail("前 3 秒缺少实物变化")
    beats = record.get("beats")
    if not isinstance(beats, list) or not beats:
        fail("没有独立发现")
    last = 0
    seen = set()
    visuals = set()
    for i, b in enumerate(beats, 1):
        ctx = f"发现 {i}"
        if not isinstance(b, dict):
            fail(ctx + " 记录格式错误")
        at = b.get("at")
        if not number(at) or not last < at <= seconds:
            fail(ctx + " 时间越界或未递增")
        if i == 1 and not max(change, first) <= at <= 5:
            fail("首个答案须在可见线索之后且不晚于 5 秒")
        if at - last > 8:
            fail(ctx + " 与前一答案间隔超过 8 秒")
        fact = evidence(b, "discovery", ctx)
        visual = tuple(evidence(b, k, ctx) for k in ("before", "action", "after"))
        if i > 1:
            evidence(b, "link", ctx)
        if fact in seen or visual in visuals or visual[0] == visual[2]:
            fail(ctx + " 重复知识、重复画面或缺少状态改变")
        seen.add(fact)
        visuals.add(visual)
        last = at
    count = sum(b["at"] <= 30 for b in beats)
    minimum = 5 if seconds >= 30 else max(2, math.floor(seconds / 6))
    if count < minimum or seconds - last > 8:
        fail(f"前段仅 {count} 个发现，要求至少 {minimum} 个，末尾空档不得超过 8 秒")
    for field in ("familiar", "knowledge", "visual"):
        if record.get(field) is not True:
            fail("尚未通过编导复核 " + field)
    if final:
        evidence(record, "muted_observation", "静音遮字复看")
        evidence(record, "continuity_observation", "转场复看")
    return count


AXES = ("logic", "interest", "progression", "visuals", "pacing", "ending")


def second_pass(data):
    audit = data.get("second_pass")
    if not isinstance(audit, dict):
        fail("缺少主动二审，先复看、修改、复测")
    seen = set()
    for key in AXES:
        item = audit.get(key)
        if not isinstance(item, dict):
            fail("缺少二审项 " + key)
        for field in ("finding", "decision", "retest"):
            note = evidence(item, field, key)
            if note in seen:
                fail("二审不可复用同一句结论 " + key)
            seen.add(note)
    if audit.get("open_issues") != []:
        fail("仍有未解决的二审问题")


def check_voice_source(source, narration):
    if not source.is_file() or not narration.is_file():
        fail("缺少原始整录或混音前的 narration.wav")
    if source.samefile(narration) or not source.stat().st_size:
        fail("须保留独立的非空原始录音")
    original = digest(source)
    if original != digest(narration):
        fail("中文旁白与原始整录不同，禁止剪拼或变速，需使用完整原件")
    return original


def proof(root, ep):
    boards = ep.get("storyboards")
    if not isinstance(boards, list) or not boards:
        fail("先在 episode.storyboards 列出实际分镜图")
    files = [*boards, "narration.mp3"]
    files.extend(str(p.relative_to(root)) for p in sorted((root/"media").glob("*-voice.*")))
    result = {}
    if ep.get("language") == "zh-CN" and ("voice_source" in ep or (root/"voice-request.json").exists()):
        source = ep.get("voice_source")
        if not isinstance(source, str) or not source.strip():
            fail("voice_source 应指向本集原始录音")
        result["narration.wav"] = check_voice_source(root/source, root/"narration.wav")
    for name in files:
        path = root / name
        if not path.is_file() or not path.stat().st_size:
            fail("复审缺少 " + name)
        result[name] = digest(path)
    return result


def reveal_template(shots, draft):
    rows = []
    for i, s in enumerate(shots, 1):
        if not s.get("product"):
            continue
        row = dict(shot=i, name=s.get("name"), process="", wording="")
        if not draft:
            row.update(voice="", pause=False, slower=False, stressed=False)
        rows.append(row)
    return rows


def check_emphasis(row, context):
    evidence(row, "voice", context)
    for key in ("pause", "slower", "stressed"):
        if row.get(key) is not True:
            fail(f"{context} 须实听确认短停、放慢、重音，缺少 {key}")


def verify_reveals(data, shots, draft):
    expected = reveal_template(shots, draft)
    if not expected:
        return
    rows = data.get("reveal_checks")
    if not isinstance(rows, list) or len(rows) != len(expected):
        fail("须逐个填写成品揭晓记录 reveal_checks")
    for row, item in zip(rows, expected):
        if not isinstance(row, dict) or any(row.get(k) != item[k] for k in ("shot", "name")):
            fail(f"揭晓记录与第{item['shot']}镜品名不匹配")
        ctx = f"第{item['shot']}镜 {item['name']}"
        evidence(row, "process", ctx)
        evidence(row, "wording", ctx)
        if not draft:
            check_emphasis(row, ctx)


def verify_shots(data, shots):
    rows = data.get("shot_checks")
    if not isinstance(rows, list) or len(rows) != len(shots):
        fail("初剪复审未覆盖每一镜")
    evidence(data, "mix_check", "全片试听")
    if data.get("open_issues") != []:
        fail("初剪仍有待解决的问题")
    start, seen = 0, set()
    for i, (row, shot) in enumerate(zip(rows, shots), 1):
        end = start + shot["seconds"]
        if not isinstance(row, dict) or row.get("shot") != i or row.get("passed") is not True:
            fail(f"第{i}镜未通过")
        at = row.get("checked_at")
        if not number(at) or not start <= at < end:
            fail(f"第{i}镜复核时间越界")
        if shot.get("product"):
            name = shot.get("name") or shot.get("label")
            heard = row.get("spoken_at")
            if not named(name, row.get("spoken_quote")) or row.get("names_result") is not True:
                fail(f"第{i}镜须实听成品命名并记录原话 {name}")
            check_emphasis(row, f"第{i}镜 {name}")
            evidence(row, "title_check", f"第{i}镜 {name}")
            if row.get("prominent") is not True or row.get("synced") is not True:
                fail(f"第{i}镜须确认品名突出且与成形和起音同步")
            left = shot.get("answer_at", start + shot.get("reveal", 0))
            right = shot.get("label_end", end)
            if not all(number(t) for t in (heard, left, right)) or not (
                    start <= heard < end and left <= heard < right):
                fail(f"第{i}镜口播品名须与成形和大字重合 {name}")
        notes = tuple(evidence(row, k, f"第{i}镜") for k in ("sync","physics","continuity","retest"))
        if notes in seen or len(set(notes)) != 4:
            fail(f"第{i}镜复核证据重复")
        seen.add(notes)
        start = end


def verify_chinese(data):
    if data.get("hook_single_char") is not True or data.get("hook_fixed_center") is not True:
        fail("中文首问须在固定中心点逐字替换")
    if data.get("localized_screen") is not True:
        fail("复查中文对白、成品大字、片尾答案和画内文字")
    for key in ("hook_sync", "natural_speech", "terms_check"):
        evidence(data, key, "中文母语复审")


def review(root, ep, final=False, create=False, draft=False):
    path = root / ("cut-review.json" if final else "plan-review.json")
    binding = {"episode": digest(root / "episode.json")}
    if draft:
        path = root / "draft-review.json"
    elif not final:
        binding["materials"] = proof(root, ep)
    if final:
        cut = root / "preview.mp4"
        if not cut.is_file():
            fail("缺少 preview.mp4")
        binding["preview"] = digest(cut)
    if create:
        if path.exists():
            fail(f"{path.name} 已存在，请归档旧版后再初始化")
        data = dict(binding=binding, main_question="", question_at=None,
                    opening_subject="", opening_motion="", opening_cutaways=None,
                    opening_continuous=False,
                    payoff="", payoff_at=None, question_link="", audience="", opening="", recognize_at=None,
                    contrast="", action_at=None, beats=[blank() for _ in ep["shots"]],
                    familiar=False, knowledge=False, visual=False)
        if final:
            data.update(muted_observation="", continuity_observation="", mix_check="", open_issues=None,
                        shot_checks=[dict(shot=i, checked_at=None, sync="", physics="", continuity="",
                                          retest="", passed=False) for i in range(1,len(ep["shots"])+1)])
            for row, shot in zip(data["shot_checks"], ep["shots"]):
                if shot.get("product"):
                    row.update(spoken_at=None, spoken_quote="", names_result=False,
                               voice="", pause=False, slower=False, stressed=False,
                               prominent=False, synced=False, title_check="")
            if str(ep.get("language","")).lower().startswith("zh"):
                data.update(hook_single_char=False, hook_fixed_center=False, hook_sync="",
                            natural_speech="", terms_check="", localized_screen=False)
            elif str(ep.get("language","")).lower().startswith("en"):
                data.update(hook_single_word=False, hook_fixed_center=False, hook_sync="")
        else:
            data["reveal_checks"] = reveal_template(ep["shots"], draft)
        if not final and not draft:
            data["second_pass"] = {k: dict(finding="", decision="", retest="") for k in AXES}
            data["second_pass"]["open_issues"] = None
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        print("待编导填写", path)
        return
    if not path.exists():
        fail("缺少 " + path.name)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("binding") != binding:
        fail("稿件、分镜、配音或预览已变化，请重新验收")
    product = 0
    for i, shot in enumerate(ep["shots"],1):
        if not shot.get("product"):
            continue
        product += 1
        if type(shot["product"]) is not int or shot["product"] != product:
            fail(f"第{i}镜成品须从 1 连续编号")
        if not shot.get("name") or shot.get("label") != shot["name"]:
            fail(f"第{i}镜品名和大字必须完整且一致")
        if not named(shot["name"], shot.get("say")):
            fail(f"第{i}镜口播稿缺少完整成品名")
        if not number(shot.get("reveal")) and not number(shot.get("answer_at")):
            fail(f"第{i}镜缺少亮字时间")
    if not final:
        verify_reveals(data, ep["shots"], draft)
    count = verify(data, sum(s["seconds"] for s in ep["shots"]), final)
    if final:
        if str(ep.get("language","")).lower().startswith("zh"):
            verify_chinese(data)
        elif str(ep.get("language","")).lower().startswith("en"):
            if data.get("hook_single_word") is not True or data.get("hook_fixed_center") is not True:
                fail("英文首问须在同一中心点逐词替换")
            evidence(data, "hook_sync", "逐词重音与遮挡复查")
        verify_shots(data, ep["shots"])
    if not final and not draft:
        second_pass(data)
    print(f"{path.name} 复核记录与时序通过，前段 {count} 个发现")


def accept(root, ep):
    review(root, ep)
    review(root, ep, final=True)
    out = root / "film.mp4"
    if out.exists():
        fail("film.mp4 已存在，请归档旧版")
    with (root / "preview.mp4").open("rb") as src, out.open("xb") as dest:
        shutil.copyfileobj(src, dest)
    print(out)
