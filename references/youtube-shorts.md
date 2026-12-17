# 用 Playwright 发布科普 Shorts

## 发布前

1. 分清准备文案、上传草稿、定时发布、立即公开。只做用户授权的动作。核对频道名和账号标识、语言、批准版本、文件绝对路径、文件大小、时长和画幅。同名的 film.mp4 可能有多版，核听开头、查看成品大字和片尾。发布授权不含另一个语种、置顶评论或修改频道默认值。
2. 先看频道运营记录。面向美国观众时，标题用日常实物提出全片能回答的问题。简介用一处意外变化引出另一件熟悉的东西，最后留一道能从片尾找到答案的问题。避免暗示同一杯原料能同时产出所有食品。
3. 用户说 PW 时用 Playwright。用 browser_tabs 找已登录的 Studio，用 browser_snapshot 核实当前频道。查 Shorts、视频列表和已有草稿，按标题、缩略图、时长、已有视频 ID 核对。已发布就回传链接，已有上传就接着完成。中断恢复时尤其要查，避免重复发。不要把示例账号、文件或页面 ref 写死。

## 上传和验收

1. 在 Studio 选 Create → Upload videos → Select files，用 browser_file_upload 传单个绝对路径。若已停在上传窗口，沿用它。若有多个残留 File chooser，先确认都来自这次操作，用空参数逐个取消多余选择框，再取新快照。不要反复点击 Select files。
2. 看见文件名、上传百分比或详情页才算开始。记录视频 ID。若无进度，按下方排错。上传完成后对照预览、时长和片头。要求 Shorts 时核对平台生成的 /shorts/ 链接或 Studio 的 Shorts 分类。仅凭竖屏、#Shorts 或上传入口所在的 Videos 标签都不能判断。归类不符先停在草稿。
3. Details 中替换默认文件名标题，填写简介，回读两个输入框，检查换行和旧文字。展开 Show more，核对视频语言、受众、付费推广、AI use。按本片事实填写。牛奶篇面向普通观众，选非儿童专属、美国英语。写实 AI 生成的制奶场景选 Yes, AI was used。新片不得照抄上期声明，赞助情况不明时先核实。
4. Video elements 按需求设置。Checks 等待处理和版权检查完成。出现限制或版权声明时，记录具体提示和影响，先解决再发布。不要把 Upload complete、Saved as private 或生成链接当作已公开。
5. Visibility 核对目标频道、标题、视频 ID、可见性和时间。立即公开选 Public，确认已选中后点一次 Publish。按钮变灰或请求超时时先查结果，不重复点。以 Video published 对话框及同一 ID 的 Shorts 链接为成功证据。弹窗丢失时查 Studio 对应条目的公开状态。定时和草稿分别报告真实状态。回传频道、标题、链接、时长、检查结果与声明。

## 牛奶篇实际遇到的上传问题

- ChatGPT 扩展不能打开 chrome://extensions，系统文件窗口也可能被 Playwright 接管。先查 PW 的 Modal state。无需为单次上传扩大扩展权限。
- Playwright 的文件选择器也可能报 DOM.setFileInputFiles: Not allowed。若仅文件路径接口受限，且允许上传这份文件，可改用 Studio 提供的拖放区。若站点或策略禁止上传本身，停止操作。
- 约 56 MB 的文件拖放超过默认 5 秒。超时先检查是否已启动，再给 locator.drop 预留 90 秒。MCP 的 browser_drop 用 paths，Playwright 的 locator.drop 用 files。普通拖放即使调用成功，页面也可能仍停在 Drag and drop。
- 牛奶篇在普通拖放无效后，用下面的 PW 片段将拖入的单个文件交给当前上传框。只在确认没有上传进度、没有同片草稿、目标页仍是已核对频道的上传弹窗时使用。先从最新快照核实控件。运行后重新检查进度和 ID，失败时先排查，禁止循环重传。

```js
// 在 Playwright 中传入已核对的绝对路径、文件名和字节数。此函数只上传，不发布。
async function uploadOne(page, path, name, bytes) {
  if (new URL(page.url()).origin !== 'https://studio.youtube.com') throw Error('核对站点')
  const zone = page.getByRole('dialog').locator('#ytcp-uploads-dialog-file-picker')
  if (!await zone.getByText('Drag and drop video files to upload').isVisible()
      || await zone.locator('input[type=file]').count() !== 1) throw Error('重新核对上传窗口')
  const controller = await zone.evaluateHandle((el, expected) => {
    const ctl = new AbortController()
    el.addEventListener('drop', event => {
      event.preventDefault()
      event.stopImmediatePropagation()
      const files = event.dataTransfer?.files
      if (files?.length !== 1 || files[0].name !== expected.name ||
          files[0].size !== expected.bytes) return
      const input = el.querySelector('input[type=file]')
      input.files = files
      input.dispatchEvent(new Event('change', { bubbles: true }))
    }, { capture: true, once: true, signal: ctl.signal })
    return ctl
  }, { name, bytes })
  try {
    await zone.drop({ files: [path] }, { timeout: 90000 })
  } finally {
    await controller.evaluate(ctl => ctl.abort())
    await controller.dispose()
  }
}
```
