# AudioCanvas

**把一段音频和一张图交给你的 AI 助手，拿回一个完整的视频。**

你会得到一个 MP4：

- 角色会随声音张嘴
- 发光的频谱竖条跟着声音跳动
- 字幕直接烧在画面里，可以翻译成别的语言
- 颜色自动从你的图里取

AudioCanvas 是为 Claude Code、Codex 这类 AI 编程助手设计的。它包括两部分：一个 **skill**，告诉 AI 怎么完成整件事；一个很快的 **命令行工具**，负责渲染。

[English](README.md)

![会说话的主持人 + 字幕](docs/demo_radio.jpg)

## 快速开始（交给 AI 助手）

1. 安装命令行工具：`pip install "audiocanvas[transcribe] @ git+https://github.com/Gloaming02/audiocanvas"`（需要先装 [ffmpeg](https://ffmpeg.org/download.html)）
2. 把 skill 交给你的 AI 助手。Claude Code 的话，把 `skills/audiocanvas/` 和 `skills/translate-srt/` 复制到 `~/.claude/skills/`。其他 agent 直接让它读这个仓库就行，它会读 [`AGENTS.md`](AGENTS.md)。
3. 用你自己的话跟它说：
   > 用 封面.png 把 节目.mp3 做成视频，角色要对口型，配中文字幕。

接下来它会在你的电脑上把整件事做完：

- 检查环境
- 转录音频
- 自己翻译字幕，不需要任何 API key
- 用它自己的改图能力做口型图
- 先给你看一段样片，确认后再出全片

**加入你自己的定制步骤。** 整个流程是 AI 在执行，所以流程之外的需求随便提：给画面某块打码、截一段做预告、加片头片尾或 logo、换成你自己的配音、把几部作品拼成一个视频。具体做法见 [skill](skills/audiocanvas/SKILL.md) 里的"Custom steps"一节。想让某个步骤每次都执行，就把它写进 skill 里。

## 也可以自己用命令行

```
audiocanvas render 节目.mp3 -i 闭嘴.png 张嘴.png -o 节目.mp4
```

## 适用场景

凡是"只有声音"、但发布平台要求是视频的内容都适用：

- **播客、电台节目**：传到 B 站或 YouTube，配上会说话的主持人和字幕
- **有声书、故事朗读**
- **广播剧、音声作品、ASMR**：长篇、多轨都能处理，还可以加翻译字幕
- **音乐**：给歌做一个跟着节拍跳动的可视化视频（`--preset music`）
- **讲座、访谈、语言学习音频**

## 功能

| | |
|---|---|
| **对口型** | 给 2～4 张图（从闭嘴到张大），按人声的音量自动切换。只有一张图也可以，见[一张图生成口型](#一张图生成口型) |
| **频谱竖条** | 圆头、渐变、带柔光，分 `voice`（人声）和 `music`（音乐）两种预设。每轨自动校准高度，大声和小声的录音出来效果一致，不用调参数 |
| **颜色跟着图走** | 竖条渐变、字幕描边、边框颜色都从图里自动提取，也可以用 `--colors` 手动指定 |
| **字幕** | 支持 `.srt` / `.ass` / `.vtt`；音频旁边有 `名字.zh.srt` 会自动选用；中英文都能自动换行 |
| **静图 / 口型图 / 循环视频** | `-i 一张.png`、`-i 闭嘴.png 张嘴.png …`，或 `-v 循环.mp4 --pingpong`（正放加倒放，循环处没有接缝） |
| **多轨合成一个视频** | 传多个文件或一个文件夹，按顺序拼接，每轨的字幕自动对齐到拼接后的时间轴 |
| **快** | 分块并行，用满 CPU 多核，不需要显卡。32 核机器上，46 秒的 demo 只要 9 秒就渲染完 |
| **转录** | `audiocanvas transcribe` 用本地 faster-whisper，或任何兼容 OpenAI 的接口生成 SRT |
| **用你自己的 agent 翻译** | 本工具不需要任何 API key，也不会把内容发到任何地方。让 Claude Code / Codex 之类的 agent 翻译 SRT，再用 `audiocanvas check-srt` 校验 |

![音乐预设 + 循环视频](docs/demo_music.jpg)

## 安装

需要 [ffmpeg](https://ffmpeg.org/download.html)（要能在命令行里直接运行）和 Python 3.9 以上。

```
pip install "git+https://github.com/Gloaming02/audiocanvas"                                # 只渲染
pip install "audiocanvas[transcribe] @ git+https://github.com/Gloaming02/audiocanvas"        # 加上本地语音转文字（faster-whisper）
```

也可以克隆后安装：`pip install -e ".[transcribe]"`

**用显卡转录（可选，仅限 NVIDIA）**：只会加快 `transcribe` 这一步，大约快 5～10 倍；渲染始终用 CPU。

```
pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
```

找不到可用的显卡时，会自动改用 CPU。

## 完整流程

```bash
# 1. 语音 -> 节目.srt（可以用 -l ja 指定语言，不写就自动识别）
audiocanvas transcribe 节目.mp3

# 2.（可选）翻译：在这个文件夹里打开你的 agent，把下面命令打印出的提示词贴给它
audiocanvas translate-prompt --lang zh
#    它会写出 节目.zh.srt，然后校验：
audiocanvas check-srt 节目.srt 节目.zh.srt

# 3. 渲染：自动使用 节目.zh.srt（其他语言用 --sub-lang en 等）
audiocanvas render 节目.mp3 -i 闭嘴.png 张嘴.png -o 节目.mp4

# 想先看看效果，可以只渲染 30 秒
audiocanvas render 节目.mp3 -i 闭嘴.png 张嘴.png -o 预览.mp4 --start 60 --duration 30
```

一个文件夹里的多轨音频合成一个视频：

```
audiocanvas render ./tracks -i 封面.png -o 全篇.mp4
```

### 用 Claude Code / Codex 翻译

AudioCanvas 自己不调用任何翻译服务。翻译由你的 agent 在你的文件夹里、用你自己的账号完成。有两种用法：

- 运行 `audiocanvas translate-prompt --lang zh`，把打印出来的内容贴给 Claude Code 或 Codex。也可以直接说"把这里的 SRT 翻译成中文"。
- 或者安装附带的 skill：把 `skills/translate-srt/` 复制到 `~/.claude/skills/`。之后 Claude Code 自己就知道规则：条数不变、时间轴不变、翻完运行 `check-srt`。

如果条数或任何一条时间轴变了，`check-srt` 会报错，在渲染之前就能发现翻错的地方。

## 一张图生成口型

几张口型图除了嘴以外必须完全一样，否则角色一说话整张图都会闪。AI 改图能重画嘴巴，但通常也会顺带改动别处的一些像素。`mouth-merge` 就是解决这个问题的：它找出变化最大的区域（也就是嘴），只把这一块羽化后贴回原图，其余像素完全不动。

1. 用任何支持 AI 改图的工具做一张张嘴版本，比如 ChatGPT / Codex 的图像生成、gpt-image、Photoshop 创成式填充。提示词可以这样写："Edit this image: the exact same picture, identical in every detail and framing, except the mouth is open as if saying 'ah'."
2. 合成：

```
audiocanvas mouth-merge 角色.png 角色_张嘴.png -o frames/
audiocanvas render 节目.mp3 -i frames/角色_mouth0.png frames/角色_mouth1.png -o 节目.mp4
```

传入多张改图（微张、半张、大张），就能得到 3～4 档口型。

![mouth-merge：一张图生成的 4 档口型](docs/mouth_merge.jpg)

## 常用参数

| 参数 | |
|---|---|
| `-p voice` / `-p music` | `voice`（默认）：只看 0～1.7 kHz 的人声频段，线性分布，起伏平稳。`music`：mel 频段到 8 kHz，按分贝显示，各频段自动平衡，回落更快，竖条更高 |
| `--layout card` / `full` | `card`（默认）：图片居中，背后是模糊的底图，带边框。`full`：画面铺满，底部加一层渐暗，保证字幕看得清 |
| `--size 1280x720` | 任意尺寸，竖屏 `1080x1920` 也可以 |
| `--colors "#ff8cbe,#6ec3ff"` | 手动指定颜色。`audiocanvas palette 图.png` 可以先看看自动取的是哪些颜色 |
| `--wave-gain 1.3` | 调竖条高度；`--bars 80` 调竖条数量；`--no-wave` 关闭竖条 |
| `--font-size 56`、`--font 字体.ttf` | Windows、macOS、Linux 上会自动找到中文字体 |
| `--no-sub`、`-s a.srt b.srt` | 关闭字幕，或者按音频顺序手动指定字幕文件 |
| `-j 8` | 并行进程数（默认是 CPU 核数减 2） |

## Demo

`demo/` 里的素材全部是原创的，可以随便用：

- `python demo/make_assets.py` 用代码画出猫咪角色、生成星空循环视频、合成 lo-fi 音乐
- 语音是 Windows 自带的 TTS 读的
- 电台主持人的插画是为本项目用 AI 生成的

## 许可证

MIT，demo 素材也一样。
