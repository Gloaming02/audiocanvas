---
name: translate-srt
description: Translate subtitle files (.srt) in a folder into another language for AudioCanvas, keeping every cue's number and timestamp unchanged, writing NAME.<lang>.srt next to each source and verifying with `audiocanvas check-srt`. Use when the user says "translate the SRT files", "把字幕翻译成中文", "翻译这些 srt", or before rendering a video with translated subtitles.
---

# Translate SRT subtitles

Default target language: Simplified Chinese (`zh`) unless the user names another. Language codes: zh, zh-tw, en, ja, ko, es, fr, de…

## Steps

1. List `*.srt` in the folder (or the files the user named). Skip files that already end in `.<lang>.srt`,
   and skip a source whose `.<lang>.srt` already exists unless the user asks to redo it.
2. For each `NAME.srt`, read the whole file first so you know the context (who is speaking, tone, recurring names).
3. Write `NAME.<lang>.srt` next to it:
   - **Same cues**: identical count, numbering and timestamp lines, copied character for character.
     Only the text lines change. Never merge, split, drop or reorder cues.
   - Natural, spoken target-language phrasing that fits on screen; translate in context, not line by line.
   - Keep names consistent across the file. Keep a cue empty if the source cue is empty.
   - Unclear or inaudible source text: translate your best guess; never invent new content.
   - For long files, write in parts if needed, but the final file must be complete.
4. Verify every file:
   `audiocanvas check-srt NAME.srt NAME.<lang>.srt`
   If it reports problems, fix them and run it again until it prints `OK`.
5. Tell the user which files were written. Rendering picks them up automatically:
   `audiocanvas render NAME.mp3 -i picture.png -o NAME.mp4` (add `--sub-lang <lang>` for languages other than zh).
