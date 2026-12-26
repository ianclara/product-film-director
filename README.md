# Product Film Director · 产品宣传片导演

**一套从创意策划到成片交付的通用 Agent Skill，附可独立运行的本地视频工具。**

给它产品资料、素材和喜欢的参考片，先找出值得展示的卖点，再把操作、文字、运镜和声音排成一支能播放的动态分镜。你可以先在浏览器里看完整节奏，确定哪些镜头值得精做，再进入制作和导出。

*A portable Agent Skill for product films. Break down references, storyboard the product story, preview the timing, render custom shots and check the final cut. The local tools also run without an AI account.*

[下载 Skill](https://github.com/ianclara/product-film-director/releases/download/v1.0.0/product-film-director-1.0.0.zip) · [阅读制作流程](SKILL.md) · [下载交互预演](https://github.com/ianclara/product-film-director/releases/download/v1.0.0/blue-dial.html) · [下载 1080p 示例](https://github.com/ianclara/product-film-director/releases/download/v1.0.0/blue-dial.mp4)

## 从产品到成片

| 阶段 | 要解决的问题 | 交付内容 |
| --- | --- | --- |
| 产品研究 | 谁会用它？哪个真实结果最有说服力？ | 核实过的卖点、素材清单、还需补充的画面 |
| [参考片拆解](references/产品与参考片.md) | 开场为什么吸引人？镜头间的视线怎么衔接？ | 可定位的参考片段、可借鉴的动作和原创方向 |
| 脚本与分镜 | 每一镜给观众什么新信息？ | 完整旁白、屏显文字、画面动作、摄影机路径和切点 |
| 动态预演 | 关掉声音能看懂操作吗？结果出现后有时间读吗？ | 可拖动、可跳镜、可逐帧查看的 HTML 预演 |
| [镜头制作](references/镜头与转场.md) | 产品交互、实物结构和关键文字分别怎么拍？ | 按项目设计的界面动效、文字转场、3D 运镜或实拍方案 |
| [声音与交付](references/声音与后期.md) | 配音、音乐、音效如何配合动作？重剪改到了哪些轨道？ | 声音时间点、MP4、抽帧图及技术检查报告 |

可以单独使用其中一个阶段。比如给软件拍发布广告，重点可能是一次选择如何改变结果。给硬件做短片，重点可能是从侧面看清材料与结构。给已有广告改版，可以保留混音，只重剪后半段。

## 三种用法

### 1. 在支持 Agent Skills 的工具里使用

解压 [Skill 安装包](https://github.com/ianclara/product-film-director/releases/tag/v1.0.0)，按所用工具的方式导入完整的 `product-film-director` 文件夹，保留根目录下的 `SKILL.md` 及其相对路径。工具识别后，选择这个 Skill，直接说明这次要做到哪一步。

> 为这款录音剪辑工具做一支 20 秒发布广告。先分析我给的参考片，展示从一段录音到一段精剪片段的过程。先给我完整脚本和分镜。

> 把分镜做成 9∶16 的动态预演。选中一段声音后，让原波形移动到新位置。先看动作是否流畅，暂时不录旁白。

> 保留原片的混音，把最后几秒改成产品成果展示。导出后检查音轨和上一版是否一致。

### 2. 在其他 AI 助手或制作团队中使用

从 [SKILL.md](SKILL.md) 开始，把当前阶段的指南、产品简报和可用素材交给助手或团队。镜头表、参考片拆解和审片清单都能单独使用。若工具只支持文字，可先完成策划与分镜，把渲染交给本地脚本或现有剪辑工程。

### 3. 直接在本机运行

生成示例预演只需 Python 3.9+ 标准库。进入解压后包含 `SKILL.md` 的目录，运行以下命令。

```sh
python3 scripts/plan.py assets/example.json --paint assets/selection.js --out demo --require-sources
```

用浏览器打开 `demo/animatic.html`。空格控制播放，左右键逐帧查看，点击镜号跳转。同步生成的 `storyboard.md` 用于审稿，`timing.json` 用于渲染和复核。再次生成时换用新的输出目录。

<details>
<summary>导出 MP4 与检查成片</summary>

需要 Node.js 18+、Playwright、Chromium、带 libx264 的 FFmpeg 和 ffprobe。若已配置好依赖，可跳过前两行。

```sh
npm install --no-save playwright
npx playwright install chromium
node scripts/render.cjs demo/animatic.html demo/film.mp4 --picture --silent
python3 scripts/check.py demo/film.mp4 --timing demo/timing.json --match-master --audio absent --sheet demo/frames.jpg --report demo/check.json
```

`--picture` 要求每一帧都有自定义画面，遇到默认占位或标记待核的镜头会中止。改用自己的分镜、素材和镜头代码后，可以用 `--audio` 指定混音，或用 `--same-audio` 验证重剪时原音轨未变。详见[数据格式、绘制接口与命令](references/本地工具.md)。

</details>

## 示例与素材

下面的 8 秒静音示例演示了如何从产品全貌切到结构特写，再把几张图组合成一组视觉方案。对照[分镜数据](assets/example.json)与[绘制代码](assets/selection.js)，可以逐镜修改动作和节拍。

![从产品全貌到局部特写，再展开三种版式的动态分镜示例](examples/blue-dial.gif)

制作正式广告时，按项目选择配音、音乐、实拍、Three.js 或 Blender 等工具。示例不需要模型账号。技术检查能验证帧数和音轨，画面是否可信、文字能否读完、声音是否合适，仍需看完并听完实际成片。

**分享前检查素材。** HTML 预演会内嵌引用的图片、音频和备注。请先去除隐私信息，确认素材有权公开。`--paint` 会在浏览器执行提供的 JavaScript，只加载你检查过且信任的代码。
