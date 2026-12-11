# AudioCanvas

**Hand your AI agent an audio file and a picture, and get back a finished video.**

You get an MP4 with:

- a talking character
- glowing spectrum bars that move with the sound
- burned-in subtitles, translated if you like
- colours picked from your picture

AudioCanvas is built to be driven by a coding agent such as Claude Code or Codex. It is a **skill** that tells the agent how to do the job, plus a fast **CLI** that does the rendering.

[中文说明](README.zh-CN.md)

![Talking host with subtitles](docs/demo_radio.jpg)

## Quick start (with an AI agent)

1. Install the CLI: `pip install "audiocanvas[transcribe] @ git+https://github.com/Gloaming02/audiocanvas"` (needs [ffmpeg](https://ffmpeg.org/download.html)).
2. Give your agent the skill. For Claude Code, copy `skills/audiocanvas/` and `skills/translate-srt/` to `~/.claude/skills/`. Any other agent can simply be pointed at this repository: it reads [`AGENTS.md`](AGENTS.md).
3. Ask it, in your own words:
   > *Make a video from episode.mp3 with cover.png. The character should talk, with Chinese subtitles.*

The agent then works through the job on your machine:

- checks the setup
- transcribes the audio
- translates the subtitles itself, with no API keys involved
- makes mouth frames with its own image editing
- shows you a preview, then renders the full video

**Add your own steps.** Because an agent runs the workflow, you can ask for anything around it: blur or cover part of the picture, cut an excerpt, add an intro/outro or a logo, use your own voice-over, or mix several works into one video. See *Custom steps* in the [skill](skills/audiocanvas/SKILL.md). To make a step part of every video, write it into the skill.

## Or run the CLI yourself

```
audiocanvas render episode.mp3 -i host_closed.png host_open.png -o episode.mp4
```

## Who it's for

Anything that is *only sound*, when the platform you publish on needs a video:

- **Podcasts and radio shows**: put them on YouTube or Bilibili with a host who talks and subtitles you can read
- **Audiobooks and story readings**
- **Radio dramas, voice dramas and ASMR**: long multi-track works, with optional translated subtitles
- **Music**: release a track as a video with a beat-reactive visualizer (`--preset music`)
- **Lectures, interviews, language-learning audio**

## What it does

| | |
|---|---|
| **Talking mouth** | Give 2–4 pictures, from mouth closed to wide open. The mouth opens and closes with the loudness of the voice. Only have one picture? See [Mouth frames from one picture](#mouth-frames-from-one-picture). |
| **Spectrum bars** | Calm, rounded, glowing bars. There's a `voice` preset for speech and a `music` preset for songs. Heights calibrate themselves for each track, so quiet and loud recordings look alike without tuning. |
| **Colours from your picture** | Bar gradient, subtitle outline and frame border are all picked from the image automatically. You can set them yourself with `--colors`. |
| **Subtitles** | `.srt`, `.ass` and `.vtt` all work. A translated `NAME.zh.srt` (or another language) next to the audio is picked up automatically. Lines wrap for CJK and Latin text. |
| **Still, mouth frames or looping video** | `-i one.png`, `-i closed.png open.png …`, or `-v loop.mp4 --pingpong`, which plays forward then backward so the loop has no seam. |
| **Many tracks, one video** | Pass several files or a folder. They are joined in order, and each track's subtitles are shifted onto the joined timeline. |
| **Fast** | Rendering runs in parallel chunks across all CPU cores and needs no GPU. On a 32-core machine a 46-second demo renders in 9 seconds. |
| **Transcription** | `audiocanvas transcribe` writes an SRT using local faster-whisper or any OpenAI-compatible API. |
| **Translation by your own agent** | No API keys and nothing is sent anywhere by this tool. Ask Claude Code, Codex or any coding agent to translate the SRTs, then check the result with `audiocanvas check-srt`. |

![Music preset over a looping video](docs/demo_music.jpg)

## Install

You need [ffmpeg](https://ffmpeg.org/download.html) on your PATH, and Python 3.9 or newer.

```
pip install "git+https://github.com/Gloaming02/audiocanvas"                                # rendering only
pip install "audiocanvas[transcribe] @ git+https://github.com/Gloaming02/audiocanvas"        # + local speech-to-text (faster-whisper)
```

Or from a clone: `pip install -e ".[transcribe]"`

**GPU for transcription (optional, NVIDIA only).** This only speeds up `transcribe`, by roughly 5–10×. Rendering always runs on the CPU.

```
pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
```

If no usable GPU is found, transcription falls back to the CPU on its own.

## The whole workflow

```bash
# 1. speech -> episode.srt  (pick a language with -l ja, or leave it out to auto-detect)
audiocanvas transcribe episode.mp3

# 2. (optional) translate: open your coding agent in that folder and paste the prompt from
audiocanvas translate-prompt --lang zh
#    it writes episode.zh.srt; then verify:
audiocanvas check-srt episode.srt episode.zh.srt

# 3. render: episode.zh.srt is picked up automatically (use --sub-lang en etc. for others)
audiocanvas render episode.mp3 -i closed.png open.png -o episode.mp4

# preview 30 s first if you like
audiocanvas render episode.mp3 -i closed.png open.png -o preview.mp4 --start 60 --duration 30
```

A folder of tracks becomes one video:

```
audiocanvas render ./tracks -i cover.png -o full.mp4
```

### Translating with Claude Code / Codex

AudioCanvas does not call any translation service itself. Your agent does the translating, in your folder, with your own account. There are two ways to set it up:

- Run `audiocanvas translate-prompt --lang zh` and paste what it prints into Claude Code or Codex. You can also simply say *"translate the SRT files here into Chinese"*.
- Or install the bundled skill: copy `skills/translate-srt/` to `~/.claude/skills/`. Then Claude Code knows the rules on its own: same cue count, same timestamps, and run `check-srt` afterwards.

`check-srt` exits with an error if the cue count or any timestamp changed, so a bad translation is caught before rendering.

## Mouth frames from one picture

The pictures must be identical except for the mouth, or the whole image would flicker while the character talks. Image editors can redraw a mouth, but they usually also change a few stray pixels elsewhere. `mouth-merge` fixes that. It finds the mouth, which is the biggest region that changed, and pastes only that region, feathered, onto your original. Everything else stays pixel-identical.

1. Make an edited copy with the mouth open. Any image editor with AI editing works: ChatGPT / Codex image generation, gpt-image, Photoshop Generative Fill, and so on. A prompt like this one: *"Edit this image: the exact same picture, identical in every detail and framing, except the mouth is open as if saying 'ah'."*
2. Merge:

```
audiocanvas mouth-merge host.png host_open.png -o frames/
audiocanvas render episode.mp3 -i frames/host_mouth0.png frames/host_mouth1.png -o episode.mp4
```

You can pass several edited copies (slightly open → wide open) to get 3–4 mouth levels.

![mouth-merge: 4 mouth levels from one picture](docs/mouth_merge.jpg)

## Options you'll use most

| Option | |
|---|---|
| `-p voice` / `-p music` | `voice` (default): a calm, linear 0–1.7 kHz band where voices live. `music`: mel-spaced bands up to 8 kHz in decibels, with balanced bands, faster fall-off and taller bars. |
| `--layout card` / `full` | `card` (default): picture framed over a blurred backdrop. `full`: picture fills the frame, with a soft shade behind bars and text. |
| `--size 1280x720` | Any size. Portrait sizes like `1080x1920` work too. |
| `--colors "#ff8cbe,#6ec3ff"` | Override the colours picked from the picture. `audiocanvas palette img.png` shows what would be picked. |
| `--wave-gain 1.3` | Taller or shorter bars. `--bars 80` changes how many there are. `--no-wave` turns them off. |
| `--font-size 56`, `--font path.ttf` | A CJK font is found automatically on Windows, macOS and Linux. |
| `--no-sub`, `-s a.srt b.srt` | Turn subtitles off, or give subtitle files explicitly, one per audio file. |
| `-j 8` | Number of parallel workers (default: CPU cores − 2). |

## How the bars work

Each bar is the mean FFT magnitude of one frequency band. The bands come from a Hann-windowed slice of audio, centred 0.15 s ahead of the current frame, so the bars move when you *hear* the sound instead of a moment later.

Heights are normalised per track: the 99th percentile maps to a fixed share of the maximum height. A gentle curve lifts quieter bands so the bars look alive, not like a few spikes.

The `voice` preset uses a narrow linear band with a long (128 ms) window. Speech then reads as a smooth, breathing shape rather than the jittery, oscilloscope-like look of a raw waveform.

## Demo

Everything in `demo/` is original and safe to reuse:

- `python demo/make_assets.py` draws the cat mascot, the starry loop video and the lo-fi track entirely from code
- the speech clip was made with the Windows text-to-speech voice
- the radio-host illustration was generated with an AI image tool for this project

```
audiocanvas render demo/assets/night_radio.wav -i demo/assets/host_closed_mouth0.png demo/assets/host_closed_mouth1.png demo/assets/host_closed_mouth2.png demo/assets/host_closed_mouth3.png -o radio.mp4
audiocanvas render demo/assets/lofi.mp3 -v demo/assets/stars_loop.mp4 --pingpong --layout full -p music -o lofi.mp4
audiocanvas render demo/assets/night_radio.wav -i demo/assets/mochi_0.png demo/assets/mochi_1.png demo/assets/mochi_2.png demo/assets/mochi_3.png -o mochi.mp4
```

## License

MIT. The demo assets are released under the same terms.
