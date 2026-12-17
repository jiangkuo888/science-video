# 科普视频制作 · Science Video

从一件熟悉的东西出发，让每个画面留下下一问的线索。适用于 Codex 的中英文科普短视频技能，也可以单独运行 Python 工具。

例如讲大豆时，先拍泡软的黄豆被磨碎，过滤出豆浆。镜头留在热豆浆表面，观众看到薄膜被挑起来，再揭晓腐竹。回到另一锅豆浆，展示凝固和压制怎样得到豆腐。每次都交代原料、动作和结果，避免让观众误以为腐竹变成了豆腐。

## 安装

把仓库克隆到 Codex 的个人技能目录。以下命令使用 PowerShell。已有同名技能时，请另选目录试用，避免覆盖本地定制。

~~~powershell
git clone https://github.com/jiangkuo888/science-video.git "$HOME/.codex/skills/science-video"
Set-Location "$HOME/.codex/skills/science-video"
~~~

重启 Codex 后可以这样提问。

> 使用 $science-video，给我 5 个中美观众都熟悉的食物选题。每个给出开场问题、知识延伸路径和对应画面。只做选题。

## 先跑一个离线示例

在仓库根目录使用 Python 3.10 或更高版本。此步骤只用标准库，不要求登录，不调用生成服务。

~~~powershell
python -X utf8 scripts/studio.py init .hypit/demo
python -X utf8 scripts/studio.py plan .hypit/demo
~~~

[折纸示例](assets/episode.json)会生成 3 镜、15 秒的正文草稿。在 .hypit/demo 下打开 chain.md 读知识路径，用 board.csv 对照分镜，requests 目录保存待审的生成请求。修改工作副本 episode.json，再运行 plan。示例仅用于理解格式，正式制作需另做事实核查和验收。

## 按任务选择工具

| 目标 | 入口 |
| --- | --- |
| 从生活实物设计问题、分镜和视觉证据 | [技能主流程](SKILL.md) · [编导方法](references/production.md) |
| 英文先行、中文本地化、品名重读与字幕 | [双语制作](references/bilingual.md) · [大豆篇复盘](references/soy.md) |
| 检查脚本与画面逻辑、逐镜排查穿帮 | [方案二审](references/acceptance.md) · [初剪审查](references/rough-cut.md) |
| 整段原音重剪、检查卡顿和首尾帧 | [原片重剪](references/recut.md) · [命令说明](references/tools.md) |
| 封面、发布文案、平台核对与交付 | [上线准备](references/launch.md) · [六平台发布](references/publishing.md) · [云盘验收](references/drive-delivery.md) |

## 可选依赖与边界

- 重剪、运动分析与配乐需要额外依赖。建议在独立虚拟环境中执行下列命令。视频合成还需要 PATH 中的 FFmpeg、ffprobe、libass 支持和能显示字幕的字体。
- 正式合成前请自备有权使用的片尾，放入 assets/outro/en-US.mp4 和 assets/outro/zh-CN.mp4。各 3 秒、9:16、有音轨。单语只需对应文件。源码不附带频道头像、配音参考、原片或成片。
- StoryFlow 任务提交和 Hypit 媒体命令需要外部工作区、脚本及服务权限。可直接使用自备视频和音频。模型名仅作配置示例，使用前按服务实际情况调整。
- 发布、浏览器操作和飞书回填由智能体按授权执行，需要自行配置对应工具和账号。未接入飞书时可用本地表格。不要将凭据、会话、下载回执或私人运营数据提交到 Git。

~~~powershell
python -m pip install -r requirements.txt
python -X utf8 -m unittest discover -s scripts
~~~

## 许可

原创代码、文档和示例以 [MIT](LICENSE) 许可发布。第三方链接、平台服务和自行提供的素材由各自权利人与使用条款管理。
