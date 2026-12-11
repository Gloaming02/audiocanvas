"""The render pipeline: audio (+ picture + subtitles) -> MP4.

Work is split into time chunks rendered by parallel worker processes, each piping raw
frames into its own ffmpeg; the chunks are then joined losslessly and muxed with the audio.
Everything that needs the whole timeline (loudness calibration, mouth levels, colours)
is computed once up front, so chunks join without visible seams.
"""
import bisect
import multiprocessing as mp
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import audio, palette, spectrum, subtitles, visual

SR = 22050          # analysis sample rate (output audio keeps the original quality)
HEIGHT_AT_P99 = 0.68  # a typical loud moment fills ~68% of the max bar height
CURVE = 0.7           # <1 lifts quieter bands so the bars feel alive, not just a few spikes


@dataclass
class Options:
    audio: list
    out: str
    images: list = field(default_factory=list)
    video: str = None
    pingpong: bool = False
    subs: list = None
    sub_lang: str = "zh"
    no_subs: bool = False
    preset: str = "voice"
    bars: int = 110
    layout: str = "card"
    size: tuple = (1920, 1080)
    fps: int = 30
    start: float = 0.0
    duration: float = None
    colors: list = None
    font: str = None
    font_size: int = None
    wave: bool = True
    wave_gain: float = 1.0
    border: bool = None
    tint: str = None
    crf: int = 18
    workers: int = 0
    keep_temp: bool = False


# ---------------------------------------------------------------- per-process renderer

_JOB = None
_R = None


def _init(job):
    global _JOB
    _JOB = job
    cv2.setNumThreads(1)


class Renderer:
    def __init__(self, J):
        self.J = J
        W, H = J["size"]
        self.fps = J["fps"]
        self.x = np.load(J["analysis"], mmap_mode="r")
        L = self.L = visual.Layout(W, H, J["layout"], J["aspect"], J["spec"]["height"])
        self.scheme = palette.Scheme(J["colors"])
        self.spec = spectrum.Spectrum(SR, J["bars"], **J["spec"])
        self.release = J["spec"]["release"]
        shade = visual.bottom_shade(L) if L.mode == "full" else None
        self.shade = shade
        self.backdrop = visual.Backdrop(W, H, J["tint"])
        if J["video"]:
            self.reader = visual.LoopReader(J["video"], J["video_n"])
            self.bases = None
        else:
            imgs = visual.load_images(J["images"])
            bg = self.backdrop.make(imgs[0]) if L.mode == "card" else None
            self.bases = [visual.compose(im, L, bg, self.scheme, J["border"], shade) for im in imgs]
        self.painter = subtitles.Painter(J["font"], J["font_size"] or L.font_size, L.sub_max_w, self.scheme.stroke)
        self.sub_starts = [s[0] for s in J["subs"]]
        self.sprite_key, self.sprite = None, None
        # waveform geometry
        u = L.u
        self.wy0 = int(L.wave_cy - L.max_half - 16 * u)
        self.wy1 = int(L.wave_cy + L.max_half + 16 * u)
        self.bx = np.round(L.cx - L.wave_w / 2 + np.arange(J["bars"]) * L.wave_w / max(J["bars"] - 1, 1)).astype(int)
        self.prev = None

    # -- pieces
    def levels(self, f):
        J = self.J
        c = int(round((f / self.fps + spectrum.LEAD) * SR))
        v = self.spec.at(self.x, c) * J["gains"][J["frame_track"][min(f, len(J["frame_track"]) - 1)]]
        v = spectrum.shape(v, J["spec"]["db_range"])
        if self.release > 0 and self.prev is not None:
            v = np.maximum(v, self.prev * self.release)
        self.prev = v
        return v

    def draw_wave(self, img, v, t):
        L = self.L
        rng = L.max_half - L.min_half
        half = np.minimum(L.min_half + HEIGHT_AT_P99 * self.J["wave_gain"] * np.power(np.maximum(v, 0), CURVE) * rng, L.max_half)
        strip = img[self.wy0:self.wy1]
        layer = np.zeros_like(strip)
        cy = int(round(L.wave_cy)) - self.wy0
        r = L.bar_w // 2
        n = len(half)
        for i in range(n):
            h = int(round(half[i]))
            col = self.scheme.at(i / n * 0.9 - t / 16.0)
            col = col + (255 - col) * min(0.25, 0.25 * (half[i] - L.min_half) / L.max_half)
            col = (int(col[2]), int(col[1]), int(col[0]))
            cv2.line(layer, (int(self.bx[i]), cy - h + r), (int(self.bx[i]), cy + h - r), col, L.bar_w, cv2.LINE_AA)
        glow = cv2.GaussianBlur(layer, (0, 0), 4 * L.u)
        strip[:] = cv2.addWeighted(strip, 1.0, glow, 0.7, 0)
        a = layer.max(2, keepdims=True).astype(np.float32) / 255
        m = a[..., 0] > 0.15
        strip[m] = (strip[m] * (1 - a[m]) + layer[m]).clip(0, 255).astype(np.uint8)

    def draw_sub(self, img, t):
        subs = self.J["subs"]
        i = bisect.bisect_right(self.sub_starts, t) - 1
        if i < 0 or not (subs[i][0] <= t < subs[i][1]) or not subs[i][2]:
            return
        if self.sprite_key != subs[i][2]:
            self.sprite_key, self.sprite = subs[i][2], self.painter.render(subs[i][2])
        subtitles.paste(img, self.sprite, self.L.W / 2, self.L.sub_y)

    def frame(self, f, v):
        t = f / self.fps
        J = self.J
        if self.bases is not None:
            img = self.bases[J["states"][f] if J["states"] is not None else 0].copy()
        else:
            content = self.reader.get(f)
            bg = self.backdrop.make(content) if self.L.mode == "card" else None
            img = visual.compose(content, self.L, bg, self.scheme, J["border"], self.shade)
        if J["wave"]:
            self.draw_wave(img, v, t)
        if J["subs"]:
            self.draw_sub(img, t)
        return img


def _render_chunk(task):
    global _R
    f0, f1, path = task
    if _R is None:
        _R = Renderer(_JOB)
    R, J = _R, _JOB
    W, H = J["size"]
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(J["fps"]),
         "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(J["crf"]), "-pix_fmt", "yuv420p",
         "-threads", str(J["x264_threads"]), path],
        stdin=subprocess.PIPE)
    # warm up the fall-off smoothing so chunk boundaries are invisible
    R.prev = None
    if R.release > 0:
        for f in range(max(0, f0 - 45), f0):
            R.levels(f)
    for f in range(f0, f1):
        v = R.levels(f) if J["wave"] else None
        enc.stdin.write(R.frame(f, v).tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on chunk {path}")
    return f1 - f0


# ---------------------------------------------------------------- orchestration

def _hms(s):
    s = int(s)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def render(o: Options):
    audio.require_ffmpeg()
    t_start = time.time()
    W, H = o.size
    fps = o.fps
    files = audio.expand_inputs(o.audio)
    tmp = tempfile.mkdtemp(prefix="audiocanvas_")
    try:
        # 1. audio analysis track (whole timeline)
        print(f"Reading {len(files)} audio file(s)…", flush=True)
        xs = [audio.decode_mono(p, SR) for p in files]
        lens = [len(x) for x in xs]
        x = np.concatenate(xs).astype(np.float32)
        del xs
        np.save(os.path.join(tmp, "a.npy"), x)
        bounds = np.concatenate([[0], np.cumsum(lens)])
        n = int(len(x) / SR * fps)
        fb = np.minimum((bounds / SR * fps).round().astype(int), n)
        track_frames = list(zip(fb[:-1], fb[1:]))
        frame_track = np.zeros(n, np.int32)
        for i, (a, b) in enumerate(track_frames):
            frame_track[a:b] = i

        # 2. subtitles (shifted onto the joined timeline)
        subs = []
        if not o.no_subs:
            for i, p in enumerate(files):
                sp = o.subs[i] if o.subs and i < len(o.subs) else subtitles.find_for(p, o.sub_lang)
                if sp:
                    off = bounds[i] / SR
                    subs += [(a + off, b + off, t) for a, b, t in subtitles.parse(sp)]
                    print(f"  subtitles: {os.path.basename(sp)}")
        subs.sort()

        # 3. picture
        if o.video:
            vw, vh, _, first = visual.video_info(o.video)
            aspect, ref = vw / vh, first
        elif o.images:
            imgs = visual.load_images(o.images)
            ref = imgs[0]
            aspect = ref.shape[1] / ref.shape[0]
        else:
            raise SystemExit("Give a picture with --image (1 still, or 2-4 mouth frames) or a loop with --video.")
        preset = dict(spectrum.PRESETS[o.preset])
        L = visual.Layout(W, H, o.layout, aspect, preset["height"])
        colors = o.colors or palette.extract(ref)
        tint = o.tint or visual.auto_tint(ref)
        border = o.border if o.border is not None else (o.layout == "card")
        video_path, video_n = None, 0
        if o.video:
            print("Preparing loop video…", flush=True)
            video_path = os.path.join(tmp, "loop.mp4")
            cw, ch = (L.cw, L.ch) if o.layout == "card" else (W, H)
            video_n = visual.prepare_loop(o.video, video_path, cw, ch, fps, o.pingpong, o.layout == "full")

        # 4. calibration and mouth levels
        spec = spectrum.Spectrum(SR, o.bars, **preset)
        gains = spectrum.calibrate(spec, x, list(zip(bounds[:-1], bounds[1:])), preset["equalize"])
        states = None
        if not o.video and len(o.images) >= 2:
            states = visual.mouth_levels(x, SR, fps, n, len(o.images), track_frames)
        del x

        f_start = int(round(o.start * fps))
        f_end = n if o.duration is None else min(n, f_start + int(round(o.duration * fps)))
        if f_end <= f_start:
            raise SystemExit("Nothing to render: --start is past the end of the audio.")
        total = f_end - f_start

        cpu = os.cpu_count() or 4
        workers = o.workers or max(1, min(cpu - 2, 28))
        chunk = int(np.clip(total / workers, 10 * fps, 60 * fps))
        tasks = []
        for i, a in enumerate(range(f_start, f_end, chunk)):
            tasks.append((a, min(a + chunk, f_end), os.path.join(tmp, f"c{i:05d}.mp4")))
        workers = min(workers, len(tasks))

        job = dict(size=(W, H), fps=fps, analysis=os.path.join(tmp, "a.npy"), layout=o.layout, aspect=aspect,
                   colors=colors, bars=o.bars, spec=preset, tint=tint, border=border, video=video_path,
                   video_n=video_n, images=o.images, font=subtitles.find_font(o.font), font_size=o.font_size,
                   subs=subs, gains=gains, frame_track=frame_track, states=states, wave=o.wave,
                   wave_gain=o.wave_gain, crf=o.crf, x264_threads=max(1, cpu // workers))
        print(f"Rendering {_hms(total / fps)} at {W}x{H}/{fps}fps with {workers} worker(s)…", flush=True)
        print("  colours: " + " ".join("#%02x%02x%02x" % c for c in colors), flush=True)

        done = 0
        if workers == 1:
            _init(job)
            for tk in tasks:
                done += _render_chunk(tk)
                print(f"  {done / total:5.1%}", flush=True)
        else:
            with mp.get_context("spawn").Pool(workers, initializer=_init, initargs=(job,)) as pool:
                for k in pool.imap_unordered(_render_chunk, tasks):
                    done += k
                    el = time.time() - t_start
                    print(f"  {done / total:5.1%}  ({done / fps / max(el, 1e-6):.1f}x realtime)", flush=True)

        # 5. join chunks and add the original audio
        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w", encoding="utf-8") as f:
            for _, _, p in tasks:
                f.write(f"file '{p.replace(os.sep, '/')}'\n")
        ins, fc = [], []
        for i, p in enumerate(files):
            ins += ["-i", p]
            fc.append(f"[{i + 1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]")
        cat = "".join(f"[a{i}]" for i in range(len(files)))
        fc.append(f"{cat}concat=n={len(files)}:v=0:a=1,atrim=start={f_start / fps}:end={f_end / fps},"
                  f"asetpts=N/SR/TB[aout]")
        os.makedirs(os.path.dirname(os.path.abspath(o.out)) or ".", exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, *ins,
                        "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", o.out], check=True)
        el = time.time() - t_start
        print(f"Done: {o.out}  ({_hms(el)} for {_hms(total / fps)} of video)")
    finally:
        if o.keep_temp:
            print("temp files kept in", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
