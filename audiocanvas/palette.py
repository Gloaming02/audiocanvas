"""Pick a colour scheme from the picture, so bars, subtitles and border match it."""
import colorsys

import cv2
import numpy as np

DEFAULT = [(255, 140, 190), (180, 150, 255), (110, 195, 255), (90, 230, 170)]  # RGB pastel


def _hsv(rgb):
    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb))


def _rgb(h, s, v):
    return tuple(int(round(c * 255)) for c in colorsys.hsv_to_rgb(h, s, v))


def parse_colors(text):
    out = []
    for tok in text.replace(";", ",").split(","):
        tok = tok.strip().lstrip("#")
        if len(tok) == 6:
            out.append(tuple(int(tok[i:i + 2], 16) for i in (0, 2, 4)))
    if not out:
        raise SystemExit(f"Could not read colours from: {text!r} (use e.g. '#ff8cbe,#6ec3ff')")
    return out


def extract(img_bgr, n=5):
    """Return up to `n` vivid RGB colours that represent the image, ordered by hue."""
    h, w = img_bgr.shape[:2]
    sc = 160 / max(h, w)
    small = cv2.resize(img_bgr, (max(1, int(w * sc)), max(1, int(h * sc))), interpolation=cv2.INTER_AREA)
    px = small.reshape(-1, 3).astype(np.float32)
    k = 10
    _, labels, centers = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5),
                                    3, cv2.KMEANS_PP_CENTERS)
    frac = np.bincount(labels.ravel(), minlength=k) / len(labels)
    cands = []
    for c, f in zip(centers, frac):
        rgb = tuple(int(v) for v in c[::-1])
        hh, s, v = _hsv(rgb)
        if s < 0.18 or v < 0.25:
            continue  # greys, whites and shadows don't make good accent colours
        cands.append((np.sqrt(f) * (0.3 + s) * (0.4 + v), hh, s, v))
    cands.sort(reverse=True)
    picked = []
    for _, hh, s, v in cands:
        if all(min(abs(hh - p[0]), 1 - abs(hh - p[0])) > 0.055 for p in picked):
            picked.append((hh, s, v))
        if len(picked) == n:
            break
    if len(picked) < 2:
        return list(DEFAULT)
    # Make them glow nicely on any background: fairly saturated, bright.
    cols = [_rgb(hh, float(np.clip(s, 0.38, 0.72)), max(v, 0.92)) for hh, s, v in picked]
    return sorted(cols, key=lambda c: _hsv(c)[0])


class Scheme:
    """Colours derived from a short list of accent colours."""

    def __init__(self, colors):
        colors = [tuple(c) for c in colors]
        self.colors = colors
        # flowing gradient: there and back again, so the loop has no seam
        cyc = colors + colors[-2:0:-1] if len(colors) > 2 else colors
        self.cycle = np.array(cyc, np.float32)
        hh, s, v = _hsv(colors[0])
        self.stroke = _rgb(hh, 0.6, 0.36)      # subtitle outline: deep shade of the main hue
        self.border_outer = _rgb(hh, 0.55, 0.86)
        self.border_inner = _rgb(hh, 0.42, 0.94)

    def at(self, phase):
        p = (phase % 1.0) * len(self.cycle)
        i = int(p)
        fr = p - i
        return self.cycle[i] * (1 - fr) + self.cycle[(i + 1) % len(self.cycle)] * fr


def swatch(colors, path):
    sw = np.zeros((80, 80 * len(colors), 3), np.uint8)
    for i, c in enumerate(colors):
        sw[:, i * 80:(i + 1) * 80] = c[::-1]
    cv2.imwrite(path, sw)
