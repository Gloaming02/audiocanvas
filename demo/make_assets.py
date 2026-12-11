"""Generates every demo asset from code, so the demo is 100% original and reproducible.

  python demo/make_assets.py          -> demo/assets/{mochi_0..3.png, stars_loop.mp4, lofi.wav}

The speech clip is made separately with the system TTS (see demo/README.md).
"""
import math
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
S = 2          # supersampling factor
N = 1280       # final size


def P(*xy):
    return [v * S for v in xy]


def gradient(w, h, top, bottom):
    t = np.linspace(0, 1, h)[:, None, None]
    g = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    return Image.fromarray(np.repeat(g, w, 1).astype(np.uint8), "RGB")


def star(d, cx, cy, r, fill):
    pts = []
    for k in range(8):
        a = math.pi / 4 * k - math.pi / 2
        rr = r if k % 2 == 0 else r * 0.28
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def note(d, x, y, s, col):
    d.ellipse(P(x - 22 * s, y - 15 * s, x + 22 * s, y + 15 * s), fill=col)
    d.rectangle(P(x + 14 * s, y - 95 * s, x + 22 * s, y), fill=col)
    d.polygon(P(x + 14 * s, y - 95 * s, x + 60 * s, y - 70 * s, x + 60 * s, y - 50 * s, x + 22 * s, y - 72 * s), fill=col)


def mascot(level):
    W = N * S
    INK = (78, 60, 98)
    img = gradient(W, W, (200, 186, 255), (255, 214, 200))
    # soft bokeh
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    rng = np.random.default_rng(7)
    for _ in range(18):
        x, y, r = rng.uniform(0, N), rng.uniform(0, N), rng.uniform(30, 110)
        gd.ellipse(P(x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(rng.uniform(25, 60))))
    img.paste(glow.filter(ImageFilter.GaussianBlur(12 * S)), (0, 0), glow.filter(ImageFilter.GaussianBlur(12 * S)))
    d = ImageDraw.Draw(img, "RGBA")
    for x, y, r in [(150, 170, 26), (1120, 240, 20), (1060, 520, 14), (210, 560, 16), (1150, 980, 22), (120, 1010, 14)]:
        star(d, x * S, y * S, r * S, (255, 255, 245, 230))
    note(d, 190, 400, 1.0, (126, 214, 194, 255))
    note(d, 1080, 780, 0.8, (255, 150, 190, 255))
    note(d, 1120, 160 + 260, 0.6, (160, 150, 255, 255))

    # body
    d.ellipse(P(330, 960, 950, 1420), fill=(176, 160, 240), outline=INK, width=8 * S)
    star(d, 640 * S, 1080 * S, 46 * S, (255, 236, 150, 255))
    # ears
    for sgn in (-1, 1):
        cx = 640
        outer = [(cx + sgn * 250, 500), (cx + sgn * 300, 190), (cx + sgn * 95, 360)]
        inner = [(cx + sgn * 232, 455), (cx + sgn * 270, 255), (cx + sgn * 135, 370)]
        d.polygon([(a * S, b * S) for a, b in outer], fill=(255, 246, 238), outline=INK, width=8 * S)
        d.polygon([(a * S, b * S) for a, b in inner], fill=(255, 184, 205))
    # head
    d.ellipse(P(310, 350, 970, 930), fill=(255, 246, 238), outline=INK, width=8 * S)
    # headphones
    d.arc(P(285, 215, 995, 900), 192, 348, fill=INK, width=46 * S)
    d.arc(P(291, 221, 989, 894), 193, 347, fill=(126, 214, 194), width=34 * S)
    for x0 in (262, 928):
        d.rounded_rectangle(P(x0, 540, x0 + 90, 770), radius=40 * S, fill=(126, 214, 194), outline=INK, width=8 * S)
        d.rounded_rectangle(P(x0 + 24, 585, x0 + 66, 725), radius=20 * S, fill=(255, 184, 205))
    # eyes
    for ex in (528, 752):
        d.ellipse(P(ex - 38, 575, ex + 38, 678), fill=(61, 47, 79))
        d.ellipse(P(ex - 26, 590, ex - 2, 614), fill=(255, 255, 255))
        d.ellipse(P(ex + 8, 640, ex + 20, 652), fill=(255, 255, 255))
    # blush
    for bx in (448, 832):
        d.ellipse(P(bx - 48, 702, bx + 48, 744), fill=(255, 160, 185, 150))
    # whiskers
    for sgn in (-1, 1):
        for dy, ang in ((0, 0), (22, 10)):
            x1 = 640 + sgn * 250
            d.line(P(x1, 720 + dy, x1 + sgn * 70, 712 + dy + ang), fill=INK, width=5 * S)
    # nose
    d.polygon(P(624, 690, 656, 690, 640, 708), fill=(255, 140, 170))
    # mouth
    if level == 0:
        d.arc(P(600, 694, 642, 738), 10, 170, fill=INK, width=7 * S)
        d.arc(P(638, 694, 680, 738), 10, 170, fill=INK, width=7 * S)
    else:
        w, h = [0, 50, 62, 72][level], [0, 30, 50, 70][level]
        top = 712
        box = P(640 - w / 2, top, 640 + w / 2, top + h)
        d.ellipse(box, fill=(138, 47, 69), outline=INK, width=7 * S)
        tw, th = w * 0.62, h * 0.42
        d.chord(P(640 - tw / 2, top + h - th - 6, 640 + tw / 2, top + h + th - 6), 180, 360, fill=(255, 143, 168))
        d.ellipse(box, outline=INK, width=7 * S)
    return img.resize((N, N), Image.LANCZOS)


def stars_loop(path, w=1280, h=720, fps=30, secs=6):
    """A seamless night-sky loop: twinkling stars and slowly drifting glow."""
    rng = np.random.default_rng(3)
    n = 140
    xs, ys = rng.uniform(0, w, n), rng.uniform(0, h * 0.85, n)
    rs, ph, sp = rng.uniform(1.2, 3.6, n), rng.uniform(0, 2 * np.pi, n), rng.integers(1, 4, n)
    base = np.array(gradient(w, h, (40, 34, 92), (150, 96, 160)))[..., ::-1].copy()
    import cv2
    frames = fps * secs
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", path],
                         stdin=subprocess.PIPE)
    for f in range(frames):
        t = f / frames * 2 * np.pi
        img = base.copy()
        glow = np.zeros_like(img)
        cx = int(w * (0.5 + 0.2 * np.sin(t)))
        cv2.circle(glow, (cx, int(h * 0.95)), int(h * 0.45), (170, 120, 255), -1)
        img = cv2.addWeighted(img, 1, cv2.GaussianBlur(glow, (0, 0), 90), 0.35, 0)
        layer = np.zeros_like(img)
        for x, y, r, p0, s in zip(xs, ys, rs, ph, sp):
            a = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(t * s + p0))
            cv2.circle(layer, (int(x), int(y)), max(1, int(round(r * (0.7 + 0.5 * a)))),
                       (int(235 * a), int(240 * a), int(255 * a)), -1, cv2.LINE_AA)
        img = cv2.add(img, cv2.GaussianBlur(layer, (0, 0), 1.6))
        img = cv2.add(img, cv2.GaussianBlur(layer, (0, 0), 6))
        p.stdin.write(img.tobytes())
    p.stdin.close()
    p.wait()


def lofi(path, sr=44100, bpm=82, bars=12):
    """A small lo-fi loop: Rhodes-ish chords, bass, kick/snare/hats, a pentatonic melody and vinyl hiss."""
    rng = np.random.default_rng(11)
    beat = 60 / bpm
    total = int(bars * 4 * beat * sr) + sr
    out = np.zeros(total, np.float64)
    t_of = lambda b: int(b * beat * sr)

    def tone(freq, dur, amp, harm=(1, 0.3, 0.12), decay=2.5):
        n = int(dur * sr)
        t = np.arange(n) / sr
        env = np.exp(-decay * t) * np.minimum(1, t / 0.008)
        w = sum(a * np.sin(2 * np.pi * freq * (k + 1) * t + 0.3 * np.sin(2 * np.pi * 5 * t)) for k, a in enumerate(harm))
        return amp * env * w

    def add(sig, at):
        a = t_of(at)
        b = min(total, a + len(sig))
        out[a:b] += sig[:b - a]

    midi = lambda m: 440 * 2 ** ((m - 69) / 12)
    prog = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]  # Fmaj7 Em7 Dm7 Cmaj7
    roots = [41, 40, 38, 36]
    mel = [72, 74, 76, 79, 81, 79, 76, 74]
    for bar in range(bars):
        ch, root = prog[bar % 4], roots[bar % 4]
        for hit in (0, 2.5):
            for m in ch:
                add(tone(midi(m), beat * 2.2, 0.09, decay=1.4), bar * 4 + hit + rng.uniform(0, 0.02))
        add(tone(midi(root), beat * 1.8, 0.32, harm=(1, 0.15), decay=1.2), bar * 4)
        add(tone(midi(root + 7), beat * 1.2, 0.24, harm=(1, 0.15), decay=1.8), bar * 4 + 2.5)
        for b in (0, 1.75, 2.5):  # kick
            n = int(0.35 * sr)
            t = np.arange(n) / sr
            add(0.9 * np.sin(2 * np.pi * (50 + 90 * np.exp(-28 * t)) * t) * np.exp(-9 * t), bar * 4 + b)
        for b in (1, 3):          # snare
            n = int(0.25 * sr)
            t = np.arange(n) / sr
            nz = rng.standard_normal(n)
            nz = np.convolve(nz, [1, -0.6], "same")
            add(0.32 * nz * np.exp(-18 * t) + 0.2 * np.sin(2 * np.pi * 190 * t) * np.exp(-25 * t), bar * 4 + b)
        for k in range(8):        # swung hats
            n = int(0.06 * sr)
            t = np.arange(n) / sr
            nz = np.diff(rng.standard_normal(n + 1))
            add(0.07 * nz * np.exp(-70 * t), bar * 4 + k * 0.5 + (0.08 if k % 2 else 0))
        if bar >= 4:
            for k in range(4):
                if rng.random() < 0.8:
                    m = mel[(bar * 3 + k * 2 + rng.integers(0, 3)) % len(mel)]
                    add(tone(midi(m), beat * 0.9, 0.13, harm=(1, 0.5, 0.25, 0.1), decay=3), bar * 4 + k + 0.5 * (k % 2))
    hiss = np.convolve(rng.standard_normal(total), np.ones(6) / 6, "same") * 0.012
    crackle = (rng.random(total) < 0.0004) * rng.uniform(-0.25, 0.25, total)
    out += hiss + crackle
    # gentle low-pass for warmth, then normalise and fade
    k = np.exp(-np.arange(6) / 1.2)
    out = np.convolve(out, k / k.sum(), "same")
    out /= np.abs(out).max() / 0.89
    fade = int(1.5 * sr)
    out[:fade // 3] *= np.linspace(0, 1, fade // 3)
    out[-fade:] *= np.linspace(1, 0, fade)
    pcm = (out * 32767).astype("<i2")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-", path],
                   input=pcm.tobytes(), check=True)


if __name__ == "__main__":
    import sys
    os.makedirs(OUT, exist_ok=True)
    if "--music-only" in sys.argv:
        lofi(os.path.join(OUT, "lofi.mp3"))
        raise SystemExit
    for lv in range(4):
        mascot(lv).save(os.path.join(OUT, f"mochi_{lv}.png"))
    print("mascot frames done")
    stars_loop(os.path.join(OUT, "stars_loop.mp4"))
    print("loop video done")
    lofi(os.path.join(OUT, "lofi.mp3"))
    print("music done")
