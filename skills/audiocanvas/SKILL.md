---
name: audiocanvas
description: Turn audio (podcast, audiobook, radio/voice drama, ASMR, lecture, music) into a finished MP4 with a picture or looping video, a talking mouth, spectrum bars and burned-in (optionally translated) subtitles, working locally with the AudioCanvas CLI and the agent's own tools. Use when the user says "make a video from this audio", "turn this mp3 into a video", "add subtitles and a waveform", "做个音频视频", "把音频做成视频", "加字幕和波形", "让角色对口型", or /audiocanvas.
---

# AudioCanvas: audio → finished video

You are producing a video for the user from their audio. The `audiocanvas` CLI does the heavy lifting
(rendering), but **every step below can be done with other tools**: what matters is the files each step
hands to the next. Prefer the CLI when it fits; use your own abilities (image editing, translation,
other speech recognisers) when they do the job better or the CLI can't.

## 0. Set up (once)

- `ffmpeg -version` must work. If not, tell the user how to install it for their OS and stop.
- `audiocanvas --help` must work. If not: `pip install "audiocanvas[transcribe] @ git+https://github.com/Gloaming02/audiocanvas"`
  (or `pip install -e ".[transcribe]"` from a clone).
- NVIDIA GPU and slow transcription? `pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"` (optional,
  ask first: ~1 GB). Rendering never needs a GPU.

## 1. Find out what the user wants

Ask only what you can't infer from the files they gave you:

- **Audio**: one file, several files or a folder (several are joined in order into one video).
- **Picture**: one still image, 2–4 mouth frames, or a video to loop. No picture? Offer to make one if you
  can generate images, or use any image they like (album cover, logo).
- **Subtitles**: none, original language, or translated (which language?). Music usually wants none.
- **Format**: landscape 1920x1080 (default) or portrait 1080x1920 for phone platforms.

## 2. Subtitles (skip for music / no subtitles)

Required artifact: `NAME.srt` next to `NAME.mp3` (same stem). Any SRT works: from the user, from
another tool, or:

```
audiocanvas transcribe NAME.mp3 [-l ja]          # local faster-whisper; --engine api for an OpenAI-compatible API
```

Translation: required artifact is `NAME.<lang>.srt` with **exactly the same cues and timestamps** as
`NAME.srt`; only the text changes. Translate it yourself, in context, natural and short enough to read
on screen; never merge, split or drop cues. Then always verify:

```
audiocanvas check-srt NAME.srt NAME.zh.srt       # must print OK; fix and re-run otherwise
```

Spot-check the transcript for obvious mis-hearings of names and fix them in both files.

## 3. Mouth frames (only if the character should talk)

Required artifact: 2–4 images, **same size and pixel-identical except the mouth**, ordered closed → widest.

If the user gave one picture and you can edit images:

1. Make 2–3 edited copies with only the mouth changed. Prompt per copy, e.g.
   *"Edit this image: the exact same picture, identical in every detail, pose, lighting and framing,
   except the mouth is slightly open / half open as if saying 'eh' / open as if saying 'ah'."*
   Generate them as **edits of the original**, not from scratch. Avoid exaggerated shapes.
2. Clean them up (keeps only the mouth region, so nothing else flickers):
   ```
   audiocanvas mouth-merge picture.png open1.png open2.png open3.png -o frames/
   ```
3. **Look at the results** (crop around the mouth). Drop any frame where the face, chin or outline got
   damaged, or where two levels look the same. Two good frames beat four bad ones.

If you can't edit images, render with the single still picture. The bars and subtitles still carry the video.

## 4. Preview, then render

Always render a short preview first and show it to the user (pick a stretch with speech):

```
audiocanvas render NAME.mp3 -i frames/picture_mouth0.png frames/picture_mouth1.png ... -o preview.mp4 --start 30 --duration 40
```

Useful switches: `-p music` for songs, `-v loop.mp4 --pingpong` for a looping video, `--layout full` to fill the frame,
`--size 1080x1920` for portrait, `--sub-lang en` to pick `NAME.en.srt`, `--no-sub`, `--wave-gain 1.3` for taller bars,
`--colors "#hex,#hex"` to override the colours picked from the picture. Extract a still to check the look yourself:
`ffmpeg -ss 10 -i preview.mp4 -frames:v 1 check.png`.

When the user is happy, render everything (a folder works: `audiocanvas render ./tracks -i ... -o full.mp4`).
It uses all CPU cores; long works take a while, so run it in the background and report progress.

## 5. Custom steps the user asks for

The CLI covers the common path. Anything else, build it around the CLI with ffmpeg / Python. Do it on the
*inputs* (pictures, audio, subtitles) or on the *output* MP4. Examples users ask for:

| Request | How |
|---|---|
| Cover / blur part of the picture | Draw a panel or blur onto the picture(s) before `render`. If the picture moves (a looping video, or zoom), process the frames, then re-draw subtitles and bars on top if the cover hides them. |
| Only an excerpt | Use `--start/--duration` for previews. For a finished excerpt, cut the output with `ffmpeg -ss A -t D`, with fades: `-vf fade=t=out:st=..` and `-af afade=t=out:st=..`. |
| Intro / outro, title card, logo, watermark | Render the card as an image or a short clip, normalise every part to the same size, fps and audio (48 kHz stereo AAC), then join with the concat demuxer. Overlay a logo with `overlay`. |
| Narration in another voice, or a voice-over explaining the video | Make the speech (the user's own recording, or a TTS they choose), write its SRT from known line timings, then render it like any other audio. |
| Different font, size, colours, portrait format | `--font`, `--font-size`, `--colors`, `--size 1080x1920`, `--layout full`. |
| Several works in one video, mixed loudness | Render each, normalise loudness per part (`loudnorm=I=-16`; keep quiet ASMR around -19), then join. |
| Their own house style for every video | Write it down as an extra section in this skill, or in a small wrapper script. Then the next run repeats it. |

Show the user a still or a short preview after each custom step before rendering everything.

## 6. Hand over

Tell the user where the MP4 is, its length, and what's in it (picture, mouth levels, subtitle language).
Mention anything you skipped or couldn't verify.

## Things to watch

- Content: if the picture or audio may not suit the platform the user is publishing on, ask before
  publishing-oriented steps; you can offer to crop, or to cover a region of the picture (draw on the frames
  before passing them to `render`).
- Rights: only use audio, pictures and fonts the user is allowed to publish.
- Non-ASCII paths are fine; quote them in shell commands.
