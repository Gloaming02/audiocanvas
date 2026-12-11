"""audiocanvas command line."""
import argparse
import sys

TRANSLATE_PROMPT = """\
Translate every subtitle file named *.srt in this folder into {lang_name}.
For each NAME.srt write NAME.{lang}.srt next to it (skip files that already end in .{lang}.srt).
Rules:
- Keep every cue: same count, same numbers, same timestamps, character for character. Only the text lines change.
- Translate in context (read neighbouring cues), natural spoken {lang_name}, concise enough to read on screen.
- Keep line breaks inside a cue only if the cue is long; never merge or split cues.
- Unclear or inaudible text: translate your best guess, do not invent content.
After writing each file, run:  audiocanvas check-srt NAME.srt NAME.{lang}.srt
and fix any problem it reports.
"""

LANG_NAMES = {"zh": "Simplified Chinese", "zh-tw": "Traditional Chinese", "en": "English", "ja": "Japanese",
              "ko": "Korean", "es": "Spanish", "fr": "French", "de": "German"}


def _size(s):
    try:
        w, h = s.lower().split("x")
        return int(w) // 2 * 2, int(h) // 2 * 2
    except ValueError:
        raise argparse.ArgumentTypeError("size must look like 1920x1080")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="audiocanvas", description="Turn audio into a finished video.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render", help="audio (+ picture, subtitles) -> mp4")
    r.add_argument("audio", nargs="+", help="audio files or folders (several are joined in order)")
    r.add_argument("-o", "--out", required=True, help="output .mp4")
    g = r.add_mutually_exclusive_group(required=True)
    g.add_argument("-i", "--image", nargs="+", metavar="IMG",
                   help="one still image, or 2-4 mouth frames from closed to wide open")
    g.add_argument("-v", "--video", help="a video to loop as the picture")
    r.add_argument("--pingpong", action="store_true", help="loop the video forward then backward (seamless)")
    r.add_argument("-s", "--sub", nargs="+", help="subtitle file(s), one per audio file, in order")
    r.add_argument("--sub-lang", default="zh", help="prefer NAME.<lang>.srt next to each audio (default: zh)")
    r.add_argument("--no-sub", action="store_true", help="ignore subtitles")
    r.add_argument("-p", "--preset", choices=["voice", "music"], default="voice",
                   help="voice: speech/ASMR/podcast (default); music: full-range, beat-friendly")
    r.add_argument("--layout", choices=["card", "full"], default="card",
                   help="card: picture framed over a blurred backdrop (default); full: picture fills the frame")
    r.add_argument("--size", type=_size, default=(1920, 1080), help="WxH, e.g. 1920x1080, 1280x720, 1080x1920")
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("--start", type=float, default=0, help="preview: start at this second")
    r.add_argument("--duration", type=float, help="preview: render only this many seconds")
    r.add_argument("--colors", help="override the colours, e.g. '#ff8cbe,#b496ff,#6ec3ff'")
    r.add_argument("--bars", type=int, default=110, help="number of bars (default 110)")
    r.add_argument("--wave-gain", type=float, default=1.0, help="bar height multiplier")
    r.add_argument("--no-wave", action="store_true")
    r.add_argument("--font", help="font file for subtitles (auto-detects a CJK font)")
    r.add_argument("--font-size", type=int, help="subtitle size in px (default 64 at 1080p)")
    r.add_argument("--border", dest="border", action="store_true", default=None)
    r.add_argument("--no-border", dest="border", action="store_false")
    r.add_argument("--tint", choices=["light", "dark"], help="backdrop tint (auto from the picture)")
    r.add_argument("--crf", type=int, default=18, help="x264 quality, lower = better (default 18)")
    r.add_argument("-j", "--workers", type=int, default=0, help="parallel workers (default: CPU count - 2)")
    r.add_argument("--keep-temp", action="store_true")

    t = sub.add_parser("transcribe", help="speech -> NAME.srt next to each audio file")
    t.add_argument("audio", nargs="+")
    t.add_argument("--engine", choices=["local", "api"], default="local",
                   help="local: faster-whisper on this machine (default); api: OpenAI-compatible API "
                        "(OPENAI_API_KEY, optional OPENAI_BASE_URL)")
    t.add_argument("-m", "--model", help="local: tiny/base/small/medium/large-v3 (default small); api: whisper-1")
    t.add_argument("-l", "--language", help="e.g. ja, en, zh (default: detect)")
    t.add_argument("--device", default="auto", help="local only: auto, cpu or cuda")
    t.add_argument("--out-dir")
    t.add_argument("--overwrite", action="store_true")

    tp = sub.add_parser("translate-prompt", help="print a prompt to give your coding agent to translate the SRTs")
    tp.add_argument("--lang", default="zh")

    c = sub.add_parser("check-srt", help="check a translated SRT against its source (count + timing)")
    c.add_argument("source")
    c.add_argument("translation")

    mm = sub.add_parser("mouth-merge", help="build clean mouth frames from AI-edited copies of one picture")
    mm.add_argument("base", help="the original picture (mouth closed)")
    mm.add_argument("edited", nargs="+", help="edited copies, from slightly open to wide open")
    mm.add_argument("-o", "--out-dir", default=".")
    mm.add_argument("--threshold", type=int, default=40, help="pixel difference that counts as changed")

    pl = sub.add_parser("palette", help="show the colours that would be picked from an image")
    pl.add_argument("image")
    pl.add_argument("--swatch", help="also save a swatch PNG here")

    a = ap.parse_args(argv)

    if a.cmd == "render":
        from .render import Options, render
        from .palette import parse_colors
        render(Options(
            audio=a.audio, out=a.out, images=a.image or [], video=a.video, pingpong=a.pingpong, subs=a.sub,
            sub_lang=a.sub_lang, no_subs=a.no_sub, preset=a.preset, bars=a.bars, layout=a.layout, size=a.size,
            fps=a.fps, start=a.start, duration=a.duration, colors=parse_colors(a.colors) if a.colors else None,
            font=a.font, font_size=a.font_size, wave=not a.no_wave, wave_gain=a.wave_gain, border=a.border,
            tint=a.tint, crf=a.crf, workers=a.workers, keep_temp=a.keep_temp))
    elif a.cmd == "transcribe":
        from . import audio, transcribe
        audio.require_ffmpeg()
        transcribe.run(audio.expand_inputs(a.audio), a.engine, a.model, a.language, a.out_dir, a.overwrite, a.device)
    elif a.cmd == "translate-prompt":
        print(TRANSLATE_PROMPT.format(lang=a.lang, lang_name=LANG_NAMES.get(a.lang.lower(), a.lang)))
    elif a.cmd == "check-srt":
        from .subtitles import check
        probs = check(a.source, a.translation)
        if probs:
            print(f"{len(probs)} problem(s):")
            for p in probs[:50]:
                print("  " + p)
            sys.exit(1)
        print("OK: same cue count and timing.")
    elif a.cmd == "mouth-merge":
        from .mouths import merge
        outs = merge(a.base, a.edited, a.out_dir, a.threshold)
        print("Use them with:  audiocanvas render AUDIO -o out.mp4 -i " + " ".join(f'"{o}"' for o in outs))
    elif a.cmd == "palette":
        from . import palette, visual
        cols = palette.extract(visual.load_images([a.image])[0])
        print(" ".join("#%02x%02x%02x" % c for c in cols))
        if a.swatch:
            palette.swatch(cols, a.swatch)


if __name__ == "__main__":
    main()
