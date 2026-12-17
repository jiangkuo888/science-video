# 工具操作

完整制作时先读[中英文双版本制作](bilingual.md)，以下示例为单个语言目录，两版分别执行。

本地操作在技能根目录用 PowerShell。使用 StoryFlow 和 Hypit 专属命令时，先把 $skill、$tool 和 $w 设为绝对路径，再切换到具备对应脚本的 Hypit 仓库根目录。Python 3.10+，基础规划只需标准库，重剪依赖见 recut.md。合成需要 ffmpeg、ffprobe、libass 及中文字体。StoryFlow 使用仓库 scripts/storyflow.mjs，要求已安装项目依赖以及 Node 22.15+。本机可优先选择 Node 24。工具包可移植，外部安装时将 $skill 指向实际目录。

~~~powershell
$skill = "."
$tool = "$skill/scripts/studio.py"
$w = ".hypit/episodes/paper-v1"
python -X utf8 $tool init $w
python -X utf8 $tool plan $w
python -X utf8 $tool job $w 01-image
~~~

init 只补缺失的 episode.json、models.json 和 media 目录。修改工作副本再 plan，重建 chain.md、board.csv 和 requests。每次更改版本使用新目录，避免沿用旧任务。job 不带开关只显示命令。脚本可以直接由 Codex 创作，也可以把编剧请求交给 script 任务，审稿后手工将选定 JSON 写回 episode.json 再 plan。工具不会自动采纳模型生成的事实。

**字段**　美式英语稿使用 language 值 en-US，每行最多 36 字符，中文每行最多 16 字。anchor 是起点。shots 逐镜写 question、leave、say、image、motion、check 和整数 seconds。第二镜起写 carry、bridge、change。bridge 选空间、视角、时间、因果、用途、对照、语言、关系。label 与镜内 reveal 秒成对可选，需留足阅读时间。长句或复杂对位请填 cues，例如 [[0,1.8,"看这一滴水"],[1.9,3.6,"它要去哪儿"]]。逐条检查真声，工具不自动对齐字音。画外音、配乐、结构核对依据分别写入 voice、music 和 check，必要时另存 sources.md。

## 复核方案

先按 [验收与反例](acceptance.md) 检查，再填复核记录。下列命令的模板步骤只在首次建档时运行。

~~~powershell
python -X utf8 $tool review-draft $w --template
# 纸面复审后填写 draft-review.json
python -X utf8 $tool review-draft $w
# 备齐实际分镜图及 narration.mp3，episode.json 的 storyboards 为相对路径数组
ffmpeg -hide_banner -i "$w/narration.mp3" -af silencedetect=noise=-38dB:d=0.9 -f null -
python -X utf8 $tool review-plan $w --template
# 编导逐条填写 plan-review.json
python -X utf8 $tool review-plan $w
~~~

plan 只产生草稿。图片和人声提交需通过 review-draft。视频、配乐提交及合成需通过含二审的 review-plan。AI 视频另需先向用户申请授权。旧项目的独立脚本副本不会自动更新，使用当前技能入口。

## 生成与计费

本系列旁白先通过 review-draft。按已确认的版本和试音执行，牛奶篇沿用 seed-audio-1.0 B。新片可先试 StoryFlow 的 seed-audio-1.5。先查在线目录与适配器，核对输入模式、计费和授权。原生支持文生音频。若当前 StoryFlow 仅接入视频参考配声，须使用获准的参考视频并按其时长计费，无可用参考时说明限制，不擅自换模型或渠道。按自然语气串成连续英文段落，提示词中单独描述美式口音、角色、节奏和几处情绪转折，双引号内放完整台词，要求纯净干声。超出模型限制按意义切段。将 model、modality（audio）、prompt、parameters（仅填当前入口声明的参数）存为独立的 voice-request.json。用 node scripts/storyflow.mjs generate --request-file "$w/voice-request.json" --key $uniqueKey --out "$w/take" 提交，视频参考模式加 --video $approvedReference。使用本次唯一键。超时按原键查询。整段录制替代下文的逐镜 voice 任务，勿重复计费。按实听词界标注字幕、镜长和揭晓时刻，再做 review-plan。中文使用原始连续录音，不能剪成逐镜语音。双语项目直接提交 StoryFlow 前也必须用 check_pair.check_version 核验同集英文成片，只有用户明确单做中文时才设 production_scope 为 zh-only。禁止整段等比例硬塞进原镜长。

先在仓库根目录执行 node scripts/storyflow.mjs status 和 node scripts/storyflow.mjs model <模型ID>（替换括号内容）。models.json 是示例，逐一核对当前账号目录、时长分档、比例、图像引用、音色、音乐能力和价格。把已获授权的 voice_id 等参数写入 models.json 的 voice.parameters。episode.voice 是给导演的指导，不会自动转成服务参数。音乐用 audio 模态，需按模型填写纯音乐参数。配置不匹配时先调整，勿猜测服务会自动修正。

单镜一个首帧、一次视频、一次配音，加整片一次配乐和可选的一次外部编剧。三镜最多 11 份基础请求，变体和重试另算。仅在使用账户与支出已获授权时使用 --submit。以下命令逐个执行，每次先检查上一步。

~~~powershell
python -X utf8 $tool job $w 01-voice --submit
python -X utf8 $tool job $w 01-image --submit
python -X utf8 $tool job $w 01-video --submit
python -X utf8 $tool job $w music --submit
~~~

图生视频自动引用同编号首帧。先听配音再定时长，先审图再做视频。后续镜头相同。每项写 jobs/任务名/submission.json 和服务 result.json。请求超时用同一任务加 --resume 查询，禁止盲目重发。若请求体已改变，回到原版本查询。若模型返回多份，挑一份放入 media，优先级高于回执。可直接用本地 H3、实拍或其他授权素材替换任何环节。不要将密钥、会话、原作者的声音或参考原片打包上传。

## 本地合成和复查

准备 media/01-video.mp4、01-voice.wav，依次类推，外加 music.wav。使用其他扩展名也可，每个名称只放一份。若采用自动引用，保留 jobs 目录和回执指向的素材。每镜将从头取指定秒数，原视频音轨会被舍弃，保留的声音请先混入音轨。画面太短或旁白超过镜长会中止。逐镜配音从零秒开始，末尾补静音。整片音乐须够长。无音乐检查版可加 --no-music。

~~~powershell
python -X utf8 $tool render $w
node bin/hypit.mjs media tile "$w/preview.mp4" --frames 24 --columns 6 --cell 180 --to "$w/check.jpg"
node bin/hypit.mjs media tile "$w/preview.mp4" --at 0,0.5,1,2,3,4 --columns 3 --cell 240 --to "$w/start.jpg"
~~~

预览输出 1080×1920、默认 24fps（episode.fps 可指定 30）、H.264/AAC 和 captions.ass，已有 film.mp4 时停止。核对片头不依赖封面、前镜尾帧与下一镜首帧、揭晓时间、手机小字、安全边距、停顿和片尾收音。出现口型、折线、部件或地貌错误时回到源素材修复。

完成逐段静音遮字复看和带声复看后验收。只有 accept 通过才复制为 film.mp4。

~~~powershell
python -X utf8 $tool review-cut $w --template
# 编导按预览重新填写 cut-review.json
python -X utf8 $tool review-cut $w
python -X utf8 $tool accept $w
~~~

已锁定混音的连续长段走[原片重剪](recut.md)，跳过逐镜 render。旧项目也可使用该流程。

## 数据复盘

~~~powershell
python -X utf8 "$skill/scripts/audit.py" ".hypit/douyin/智识科普/样本.csv" --since 2026-01-01
python -X utf8 "$skill/scripts/retention.py" "$skill/assets/synthetic-retention.csv" 5 10
~~~

audit 读取项目原始 CSV，按作品链接去重。retention 示例为虚构数据，5 和 10 为转场秒。实际使用替换 CSV，每对视频等长，pair 为配对名、variant 为 A 或 B、second 为整数秒、remaining 为同一起点持续看到此时的人数。两版提供相同采样点，必须含 0、5、每个转场前 1 秒与后 2 秒以及真实片尾。工具把最后一行时间的最大值当作片尾。不能用含拖动、重播的非单调热度曲线。只比较百分点，不做显著性判定。
