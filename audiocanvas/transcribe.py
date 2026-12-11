"""Speech to SRT: local faster-whisper (default) or any OpenAI-compatible transcription API."""
import os
import re

from . import subtitles

def _add_pip_cuda_libs():
    """Let `pip install nvidia-cublas-cu12 nvidia-cudnn-cu12` be enough for GPU transcription on Windows/Linux."""
    import glob
    import site
    dirs = []
    for sp in site.getsitepackages() + [site.getusersitepackages()]:
        dirs += glob.glob(os.path.join(sp, "nvidia", "*", "bin")) + glob.glob(os.path.join(sp, "nvidia", "*", "lib"))
    for d in dirs:
        if hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(d)
            except OSError:
                pass
        os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯]")


def _split(words, max_chars, max_dur):
    """Group word timestamps into subtitle-sized cues, preferring to break at punctuation."""
    cues, cur = [], []

    def flush():
        if cur:
            text = "".join(w[2] for w in cur).strip()
            if text:
                cues.append((cur[0][0], cur[-1][1], text))
            cur.clear()

    for w in words:
        text = "".join(x[2] for x in cur) + w[2]
        limit = int(max_chars * 0.48) if CJK.search(text) else max_chars
        if cur and (len(text.strip()) > limit or w[1] - cur[0][0] > max_dur):
            # too long: break after the last comma-like word if there is one, else here
            k = max((i for i, x in enumerate(cur) if re.search(r"[,;:、，；：]$", x[2].strip())), default=-1)
            if 0 <= k < len(cur) - 1:
                rest = cur[k + 1:]
                del cur[k + 1:]
                flush()
                cur.extend(rest)
            else:
                flush()
        cur.append(w)
        if re.search(r"[.!?。！？…]$", w[2].strip()):
            flush()
    flush()
    return cues


def with_faster_whisper(path, model="small", language=None, device="auto", max_chars=50, max_dur=7.0):
    _add_pip_cuda_libs()
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise SystemExit("Local transcription needs faster-whisper:  pip install faster-whisper")
    try:
        return _fw(WhisperModel, path, model, language, device, max_chars, max_dur)
    except RuntimeError as e:
        # A GPU is present but the CUDA libraries (cuBLAS/cuDNN) are not: fall back to the CPU.
        if device == "auto" and re.search(r"cuda|cublas|cudnn", str(e), re.I):
            print(f"  GPU not usable ({e}); falling back to CPU.\n"
                  "  For GPU speed: pip install nvidia-cublas-cu12 nvidia-cudnn-cu12==9.*", flush=True)
            return _fw(WhisperModel, path, model, language, "cpu", max_chars, max_dur)
        raise


def _fw(WhisperModel, path, model, language, device, max_chars, max_dur):
    m = WhisperModel(model, device=device, compute_type="auto")
    segs, info = m.transcribe(path, language=language, vad_filter=True, word_timestamps=True, beam_size=5)
    print(f"  language: {info.language} ({info.language_probability:.0%})", flush=True)
    cues = []
    for s in segs:
        words = [(w.start, w.end, w.word) for w in (s.words or [])]
        cues += _split(words, max_chars, max_dur) if words else [(s.start, s.end, s.text.strip())]
        print(f"  {subtitles.fmt_ts(s.end)}  {s.text.strip()[:60]}", flush=True)
    return cues


def with_openai(path, model="whisper-1", language=None, **_):
    """Uses OPENAI_API_KEY / OPENAI_BASE_URL, so any compatible server works (Groq, local servers, …)."""
    try:
        from openai import OpenAI
    except ImportError:
        raise SystemExit("API transcription needs the openai package:  pip install openai")
    if os.path.getsize(path) > 25 * 1024 * 1024:
        print("  warning: many APIs reject files over 25 MB; convert to a low-bitrate mp3 first if this fails")
    client = OpenAI()
    with open(path, "rb") as f:
        r = client.audio.transcriptions.create(model=model, file=f, language=language,
                                               response_format="verbose_json", timestamp_granularities=["segment"])
    return [(s.start, s.end, s.text.strip()) for s in r.segments]


def run(files, engine="local", model=None, language=None, out_dir=None, overwrite=False, device="auto"):
    for p in files:
        stem = os.path.splitext(os.path.basename(p))[0]
        dst = os.path.join(out_dir or os.path.dirname(os.path.abspath(p)), stem + ".srt")
        if os.path.exists(dst) and not overwrite:
            print(f"skip (exists): {dst}")
            continue
        print(f"Transcribing {p}", flush=True)
        if engine == "local":
            cues = with_faster_whisper(p, model or "small", language, device)
        else:
            cues = with_openai(p, model or "whisper-1", language)
        subtitles.write_srt(cues, dst)
        print(f"  -> {dst} ({len(cues)} cues)")
