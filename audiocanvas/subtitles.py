"""Reading, writing, checking and drawing subtitles."""
import glob
import os
import re

import cv2
import numpy as np

FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/NotoSansSC-VF.ttf",
    "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
]


def find_font(user=None):
    if user:
        if not os.path.isfile(user):
            raise SystemExit(f"Font not found: {user}")
        return user
    for p in FONT_CANDIDATES:
        if os.path.isfile(p):
            return p
    for pat in ("/usr/share/fonts/**/*CJK*.tt[cf]", "/usr/share/fonts/**/*.ttf"):
        hits = glob.glob(pat, recursive=True)
        if hits:
            return hits[0]
    return None


# ---------------------------------------------------------------- parse / write

def _ts(s):
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    sec = float(parts[-1])
    if len(parts) > 1:
        sec += int(parts[-2]) * 60
    if len(parts) > 2:
        sec += int(parts[-3]) * 3600
    return sec


def parse(path):
    """.srt / .vtt / .ass -> sorted [(start, end, text)]"""
    txt = open(path, encoding="utf-8-sig", errors="ignore").read()
    subs = []
    if path.lower().endswith((".ass", ".ssa")):
        for line in txt.splitlines():
            if line.startswith("Dialogue:"):
                p = line.split(",", 9)
                t = re.sub(r"\{.*?\}", "", p[9]).replace("\\N", "\n").replace("\\n", "\n")
                subs.append((_ts(p[1]), _ts(p[2]), t.strip()))
    else:
        for blk in re.split(r"\n\s*\n", txt.replace("\r", "").strip()):
            ls = blk.strip().splitlines()
            for i, line in enumerate(ls):
                if "-->" in line:
                    a, b = line.split("-->")
                    t = re.sub(r"<.*?>", "", "\n".join(ls[i + 1:]))
                    subs.append((_ts(a), _ts(b.split()[0]), t.strip()))
                    break
    return sorted(subs)


def fmt_ts(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(subs, path):
    with open(path, "w", encoding="utf-8") as f:
        for i, (a, b, t) in enumerate(subs, 1):
            f.write(f"{i}\n{fmt_ts(a)} --> {fmt_ts(b)}\n{t}\n\n")


def find_for(audio_path, lang=None):
    """Subtitle next to the audio: name.<lang>.srt first, then name.srt / .ass / .vtt."""
    stem = os.path.splitext(audio_path)[0]
    cands = []
    if lang:
        cands += [f"{stem}.{lang}{e}" for e in (".srt", ".ass", ".vtt")]
    cands += [stem + e for e in (".srt", ".ass", ".vtt")]
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def check(src, dst):
    """Problems found when comparing a translation against its source (empty list = OK)."""
    a, b = parse(src), parse(dst)
    probs = []
    if len(a) != len(b):
        probs.append(f"cue count differs: source {len(a)}, translation {len(b)}")
    for i, (x, y) in enumerate(zip(a, b), 1):
        if abs(x[0] - y[0]) > 0.002 or abs(x[1] - y[1]) > 0.002:
            probs.append(f"cue {i}: timing changed ({fmt_ts(x[0])} --> {fmt_ts(x[1])} vs {fmt_ts(y[0])} --> {fmt_ts(y[1])})")
        if x[2].strip() and not y[2].strip():
            probs.append(f"cue {i}: translation is empty")
    return probs


# ---------------------------------------------------------------- drawing

class Painter:
    """Draws one subtitle line as a BGRA sprite: white text, coloured outline, soft shadow."""

    def __init__(self, font_path, size, max_width, stroke_rgb, fill_rgb=(255, 255, 255)):
        from PIL import ImageFont
        self.size = size
        self.font = ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()
        self.max_width = max_width
        self.stroke = tuple(stroke_rgb)
        self.fill = tuple(fill_rgb)

    def _wrap(self, text):
        lines = self._greedy(text, self.max_width)
        if len(lines) > 1:
            # balance the lines so the last one isn't a lonely word or two
            total = sum(self.font.getlength(l) for l in lines)
            w = total / len(lines) * 1.08
            for _ in range(12):
                bal = self._greedy(text, w)
                if len(bal) <= len(lines):
                    return bal
                w *= 1.04
        return lines

    def _greedy(self, text, max_width):
        lines = []
        for para in text.split("\n"):
            # wrap on spaces for Latin text, per character for CJK
            tokens = re.findall(r"\S+\s*|\s+", para) if re.search(r"[A-Za-z]", para) else list(para)
            cur = ""
            for tok in tokens:
                if self.font.getlength((cur + tok).rstrip()) > max_width and cur.strip():
                    lines.append(cur.rstrip())
                    cur = tok.lstrip()
                else:
                    cur += tok
            lines.append(cur.rstrip())
        return [l for l in lines if l] or [""]

    def render(self, text):
        from PIL import Image, ImageDraw, ImageFilter
        lines = self._wrap(text)
        fs = self.size
        lh = int(fs * 1.3)
        pad = fs // 2
        w = int(max(self.font.getlength(l) for l in lines)) + 2 * pad
        h = lh * len(lines) + 2 * pad
        sw = max(3, fs // 14)

        def draw(fill, stroke_w, stroke_fill, dy=0):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            for i, l in enumerate(lines):
                d.text((w / 2, pad + i * lh + lh / 2 + dy), l, font=self.font, anchor="mm", fill=fill,
                       stroke_width=stroke_w, stroke_fill=stroke_fill)
            return im

        sh = tuple(int(c * 0.35) for c in self.stroke) + (110,)
        shadow = draw(sh, sw * 2, sh, dy=max(2, fs // 20)).filter(ImageFilter.GaussianBlur(max(2, fs // 16)))
        im = Image.alpha_composite(shadow, draw(self.fill + (255,), sw, self.stroke + (255,)))
        return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGBA2BGRA)


def paste(img, spr, cx, cy):
    H, W = img.shape[:2]
    h, w = spr.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, W), min(y0 + h, H)
    if xa >= xb or ya >= yb:
        return
    s = spr[ya - y0:yb - y0, xa - x0:xb - x0]
    al = s[..., 3:4].astype(np.float32) / 255
    roi = img[ya:yb, xa:xb]
    roi[:] = (roi * (1 - al) + s[..., :3] * al).astype(np.uint8)
