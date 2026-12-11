# Instructions for AI agents

This repository is **AudioCanvas**, a CLI that turns audio into a finished video: picture or looping video,
a talking mouth, spectrum bars, burned-in subtitles.

## If the user wants a video made

Follow [`skills/audiocanvas/SKILL.md`](skills/audiocanvas/SKILL.md). It is the complete workflow:
set up, ask, subtitles, translation, mouth frames, preview, render. Install from this checkout with
`pip install -e .` (plus `pip install -e ".[transcribe]"` for local speech-to-text).

To make it available in other folders, copy the skills into the user's skills directory. For Claude Code that is
`~/.claude/skills/`. Two skills are bundled:

- `skills/audiocanvas/`
- `skills/translate-srt/`

## If the user wants to change the code

- `audiocanvas/cli.py`: commands (`render`, `transcribe`, `translate-prompt`, `check-srt`, `mouth-merge`, `palette`)
- `audiocanvas/render.py`: pipeline. Parallel chunk rendering, then a lossless join and audio mux.
- `audiocanvas/spectrum.py`: bar analysis and presets (`voice`, `music`)
- `audiocanvas/visual.py`: layout, backdrop, looping video, mouth levels
- `audiocanvas/subtitles.py`: parse, write, check and draw subtitles
- `audiocanvas/palette.py`: colours from the picture
- `audiocanvas/mouths.py`: mouth-merge
- `audiocanvas/transcribe.py`: faster-whisper or an OpenAI-compatible API

Quick check after a change (renders 10 s of the bundled demo):

```
audiocanvas render demo/assets/night_radio.wav -i demo/assets/host_closed_mouth0.png demo/assets/host_closed_mouth1.png -o out/check.mp4 --duration 10
```

Keep the tool free of network calls except in `transcribe --engine api`. Translation is left to the user's own agent on purpose.
