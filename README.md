# Product Film Director · 产品宣传片导演

**一个给 Codex 用的产品视频制作 Skill。** 从真实产品出发，先把脚本和分镜做成能播放、能拖动的预演，再决定哪一镜值得精做。

*A Codex skill for product films. Plan shots, rehearse the edit in a browser, render custom visuals and check the finished cut.*

[下载 Skill](https://github.com/ianclara/product-film-director/releases/download/v1.0.0/product-film-director-1.0.0.zip) · [下载交互预演](https://github.com/ianclara/product-film-director/releases/download/v1.0.0/blue-dial.html) · [观看 1080p MP4](https://github.com/ianclara/product-film-director/releases/download/v1.0.0/blue-dial.mp4) · [制作指南](references/本地工具.md)

![八秒静音演示。一枚蓝色旋钮转向侧面，展示沟槽，最后展开为三张不同用途的产品图。](examples/blue-dial.gif)

### 一枚旋钮怎么拍八秒？

先看轮廓。点一下风格按钮，旋钮转向侧面，露出边缘的凹槽。最后拉开三张图，分别展示外形、细节和转动方向。

这段静音演示用几何投影和 Canvas 在本地绘制。打开下载的 HTML，就能拖动时间轴、切换镜头，用左右键逐帧查看。旁白和音效提示只标记落点。你可以直接查看[分镜数据](assets/example.json)和[镜头代码](assets/selection.js)。

## 在 Codex 里用

解压 [Release 中的 Skill 包](https://github.com/ianclara/product-film-director/releases/tag/v1.0.0)，把完整的 `product-film-director` 文件夹放进技能目录，例如 `~/.codex/skills/`。确认 `product-film-director/SKILL.md` 存在。打开新会话，用下面任一句开始。

> 用 $product-film-director 给我的产品做一支 20 秒发布广告。先拆两条参考片，给我看完整旁白和分镜。

> 用 $product-film-director 把分镜做成竖屏动态预演，重点演出选中、拖动、落位这三个动作。先别录音。

> 用 $product-film-director 重剪后半段。保留前半段和已确认的混音，检查新版有没有改到声音。

## 直接跑示例

无需模型账号。先下载仓库或安装包，进入包含 `SKILL.md` 的目录。生成 HTML 只用 Python 3.9+ 标准库。

```sh
python3 scripts/plan.py assets/example.json --paint assets/selection.js --out demo --require-sources
```

在浏览器打开 `demo/animatic.html`。同目录下的 `storyboard.md` 给人审阅，`timing.json` 给后续渲染和检查使用。再次生成时换一个输出目录。

<details>
<summary>导出 MP4 与检查成片</summary>

需要 Node.js 18+、Playwright、Chromium、带 libx264 的 FFmpeg 和 ffprobe。若已配置好依赖，可跳过前两行。

```sh
npm install --no-save playwright
npx playwright install chromium
node scripts/render.cjs demo/animatic.html demo/blue-dial.mp4 --picture --silent
python3 scripts/check.py demo/blue-dial.mp4 --timing demo/timing.json --match-master --audio absent --sheet demo/frames.jpg --report demo/check.json
```

`--picture` 要求每一帧都使用自定义画面，遇到默认占位或标记待核的镜头会中止。制作自己的广告时，替换分镜、素材和绘制代码。可以用 `--audio` 指定本地混音，或用 `--same-audio` 验证重剪时音轨未变。详细参数见[本地工具](references/本地工具.md)。

</details>

## 按需使用

| 想解决的问题 | 先看这里 |
| --- | --- |
| 参考片很漂亮，该学哪一段？ | [产品证据与参考片拆解](references/产品与参考片.md) |
| 文字只会淡入，转场缺少联系？ | [主体承接、文字交互和空间镜头](references/镜头与转场.md) |
| 节奏拖沓，重音没落在动作上？ | [声音设计与后期检查](references/声音与后期.md) |
| 从分镜做到本地渲染，需要哪些文件？ | [示例、数据格式与命令](references/本地工具.md) |

脚本可单独离线运行。配音、音乐、实拍和复杂 3D 镜头由创作者按需要选择工具。画面是否可信、文字能否读完、声音是否合适，仍要看完并听完实际成片。

**分享前检查素材。** HTML 预演会包含引用的图片、音频和备注。请先去除隐私信息，确认素材有权公开。`--paint` 会在浏览器执行提供的 JavaScript，只加载你已检查并信任的代码。
