"""Layout and the picture underneath: still image, talking mouth frames, or a looping video."""
import subprocess

import cv2
import numpy as np


class Layout:
    """Where everything goes. All sizes scale with the shorter side (1080 = reference)."""

    def __init__(self, W, H, mode, aspect, wave_height=1.0):
        self.W, self.H, self.mode = W, H, mode
        u = self.u = min(W, H) / 1080
        self.sub_y = H - 105 * u
        self.max_half = 30 * u * wave_height
        self.wave_cy = self.sub_y - 83 * u - self.max_half
        self.min_half = 2.5 * u
        self.bar_w = max(2, int(round(4 * u)))
        self.font_size = int(round(64 * u))
        if mode == "card":
            top = 33 * u
            box_h = self.wave_cy - self.max_half - 22 * u - top
            box_w = W - 160 * u
            sc = min(box_w / aspect, box_h)
            self.cw, self.ch = int(round(sc * aspect)) // 2 * 2, int(round(sc)) // 2 * 2
            # If the picture doesn't fill the box's height (e.g. portrait video), keep picture, bars and
            # subtitles together as one group and centre that group vertically.
            free = max(0.0, box_h - self.ch)
            self.sub_y -= free / 2
            self.wave_cy -= free / 2
            self.cx, self.cy = W // 2, int(round(top + free / 2 + self.ch / 2))
            self.wave_w = float(np.clip(self.cw, 0.4 * W, W - 160 * u))
        elif mode == "full":
            self.cw, self.ch = W, H
            self.cx, self.cy = W // 2, H // 2
            self.wave_w = min(W - 240 * u, 1400 * u)
        else:
            raise SystemExit(f"unknown layout: {mode} (use card or full)")
        self.sub_max_w = W - 260 * u


def fit_cover(img, w, h):
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    r = cv2.resize(img, (max(w, int(round(iw * s))), max(h, int(round(ih * s)))), interpolation=cv2.INTER_AREA)
    y0, x0 = (r.shape[0] - h) // 2, (r.shape[1] - w) // 2
    return r[y0:y0 + h, x0:x0 + w]


class Backdrop:
    """Blurred, tinted copy of the content that fills the frame behind a 'card'."""

    def __init__(self, W, H, tint):
        self.W, self.H, self.tint = W, H, tint

    def make(self, content):
        small = fit_cover(content, max(8, self.W // 16), max(8, self.H // 16))
        small = cv2.GaussianBlur(small, (0, 0), 2.2)
        bg = cv2.resize(small, (self.W, self.H), interpolation=cv2.INTER_LINEAR)
        if self.tint == "light":
            return cv2.addWeighted(bg, 0.55, np.full_like(bg, 255), 0.45, 0)
        return cv2.addWeighted(bg, 0.5, np.zeros_like(bg), 0.5, 0)


def auto_tint(img):
    return "light" if cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).mean() > 110 else "dark"


def draw_border(img, L, scheme):
    u = L.u
    a, b = int(round(10 * u)), int(round(26 * u))
    cv2.rectangle(img, (a, a), (L.W - 1 - a, L.H - 1 - a), scheme.border_outer[::-1], max(2, int(round(5 * u))))
    cv2.rectangle(img, (b, b), (L.W - 1 - b, L.H - 1 - b), scheme.border_inner[::-1], max(1, int(round(2 * u))))


def bottom_shade(L):
    """Alpha ramp that darkens the bottom of a full-frame picture so bars and text stay readable."""
    y0 = int(L.wave_cy - L.max_half - 120 * L.u)
    ramp = np.clip((np.arange(y0, L.H) - y0) / max(L.H - y0, 1), 0, 1) ** 1.3 * 0.55
    return y0, ramp[:, None, None].astype(np.float32)


def compose(content, L, bg, scheme, border, shade):
    """Put one content frame into the layout (over backdrop `bg` in card mode); return the BGR frame."""
    if L.mode == "card":
        img = bg.copy()
        c = cv2.resize(content, (L.cw, L.ch), interpolation=cv2.INTER_AREA) if content.shape[1] != L.cw else content
        x0, y0 = L.cx - L.cw // 2, L.cy - L.ch // 2
        img[y0:y0 + L.ch, x0:x0 + L.cw] = c
    else:
        img = content if content.shape[:2] == (L.H, L.W) else fit_cover(content, L.W, L.H)
        img = img.copy()
        y0, ramp = shade
        img[y0:] = (img[y0:].astype(np.float32) * (1 - ramp)).astype(np.uint8)
    if border:
        draw_border(img, L, scheme)
    return img


# ---------------------------------------------------------------- looping video

def video_info(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video: {path}")
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    ok, first = cap.read()
    cap.release()
    if not ok:
        raise SystemExit(f"Cannot read video: {path}")
    return w, h, n, first


def prepare_loop(src, dst, w, h, fps, pingpong, cover):
    """Re-encode the loop at the output fps and exact content size (optionally forward+reverse)."""
    if cover:
        vf = f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    else:
        vf = f"fps={fps},scale={w}:{h},setsar=1"
    if pingpong:
        fc = f"[0:v]{vf},split[a][b];[b]reverse,trim=start_frame=1[r];[a][r]concat=n=2:v=1:a=0[v]"
        args = ["-filter_complex", fc, "-map", "[v]"]
    else:
        args = ["-vf", vf]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, *args, "-an", "-c:v", "libx264", "-preset", "fast",
                    "-crf", "14", "-g", str(fps), "-pix_fmt", "yuv420p", dst], check=True)
    cap = cv2.VideoCapture(dst)
    n = 0
    while cap.grab():
        n += 1
    cap.release()
    return n


class LoopReader:
    """Sequential frame reader that wraps around; seeks only when asked for a non-consecutive frame."""

    def __init__(self, path, n):
        self.path, self.n = path, n
        self.cap = cv2.VideoCapture(path)
        self.pos = 0
        self.last = None

    def get(self, idx):
        idx %= self.n
        if idx != self.pos:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            self.pos = idx
        ok, fr = self.cap.read()
        if not ok:  # frame count was a little off: start over
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, fr = self.cap.read()
            idx = 0
            if not ok:
                return self.last
        self.pos = idx + 1
        self.last = fr
        return fr


def load_images(paths):
    imgs = []
    for p in paths:
        im = cv2.imread(p, cv2.IMREAD_COLOR)
        if im is None:
            # cv2.imread can't handle non-ASCII paths on Windows
            data = np.fromfile(p, np.uint8)
            im = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
        if im is None:
            raise SystemExit(f"Cannot read image: {p}")
        if imgs and im.shape != imgs[0].shape:
            im = cv2.resize(im, (imgs[0].shape[1], imgs[0].shape[0]), interpolation=cv2.INTER_AREA)
        imgs.append(im)
    return imgs


def mouth_levels(x, sr, fps, n, levels, ranges_frames):
    """Per-frame mouth image index (0 = closed) from loudness, normalised per track."""
    st = np.zeros(n, np.int64)
    if levels < 2:
        return st
    edges = np.minimum((np.arange(n + 1) * sr / fps).round().astype(np.int64), len(x))
    cs = np.concatenate([[0.0], np.cumsum(np.asarray(x, np.float64) ** 2)])
    rms = np.sqrt((cs[edges[1:]] - cs[edges[:-1]]) / np.maximum(edges[1:] - edges[:-1], 1) + 1e-12)
    db = 20 * np.log10(rms)
    # Rank-based: among frames that have sound, the quietest 15% keep the mouth closed and the rest
    # are split evenly between the open shapes, so every mouth picture gets used whatever the
    # recording's loudness distribution (flat TTS, compressed podcasts, whispery ASMR, …).
    closed_share = 0.15
    th = list(closed_share + (1 - closed_share) * np.arange(levels - 1) / (levels - 1))
    for a, b in ranges_frames:
        seg = db[a:b]
        if len(seg) == 0:
            continue
        # Only frames with sound count. Pauses can be digital silence (-120 dB, e.g. TTS);
        # including them would make every spoken frame look like the loudest.
        peak = np.percentile(seg, 97)
        voiced = seg > peak - 40
        if voiced.sum() < 10:
            continue
        lvl = np.zeros(len(seg))
        v = seg[voiced]
        lvl[voiced] = (np.argsort(np.argsort(v)) + 0.5) / len(v)
        st[a:b] = np.digitize(lvl, th)
    for i in range(1, n - 1):  # drop single-frame flickers
        if st[i] != st[i - 1] and st[i] != st[i + 1]:
            st[i] = st[i - 1]
    return st
