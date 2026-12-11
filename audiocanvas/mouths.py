"""Make clean mouth frames from AI-edited copies of one picture.

Image editors (ChatGPT/Codex image generation, gpt-image, Photoshop generative fill, …) can
redraw the mouth, but they usually also change a few stray pixels elsewhere. Swapping whole
images would make the picture shimmer while the character talks. Here we find the mouth
(the biggest connected region that changed), and paste only that region, feathered, onto
the original. Everything else stays pixel-identical to the original.
"""
import os

import cv2
import numpy as np


def _write(path, img):
    ok, buf = cv2.imencode(os.path.splitext(path)[1] or ".png", img)
    if not ok:
        raise SystemExit(f"cannot encode {path}")
    buf.tofile(path)


def mouth_mask(base, edited, thresh=40, pad=0.35, feather=None):
    if base.shape != edited.shape:
        edited = cv2.resize(edited, (base.shape[1], base.shape[0]), interpolation=cv2.INTER_AREA)
    d = np.abs(base.astype(np.int16) - edited.astype(np.int16)).max(2)
    m = (d > thresh).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        raise SystemExit("The two pictures look identical: nothing to merge.")
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = stats[k, :4]
    cx, cy = x + w / 2, y + h / 2
    rw, rh = w / 2 * (1 + pad) + 4, h / 2 * (1 + pad) + 4
    mask = np.zeros(base.shape[:2], np.float32)
    cv2.ellipse(mask, (int(cx), int(cy)), (int(rw), int(rh)), 0, 0, 360, 1.0, -1)
    s = feather or max(2.0, min(rw, rh) * 0.25)
    mask = cv2.GaussianBlur(mask, (0, 0), s)
    return edited, mask[..., None], (int(cx - rw), int(cy - rh), int(2 * rw), int(2 * rh))


def merge(base_path, edited_paths, out_dir, thresh=40):
    from .visual import load_images
    imgs = load_images([base_path] + list(edited_paths))
    base = imgs[0]
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(base_path))[0]
    outs = [os.path.join(out_dir, f"{stem}_mouth0.png")]
    _write(outs[0], base)
    for i, ed in enumerate(imgs[1:], 1):
        ed, mask, box = mouth_mask(base, ed, thresh)
        res = (base * (1 - mask) + ed * mask).round().astype(np.uint8)
        p = os.path.join(out_dir, f"{stem}_mouth{i}.png")
        _write(p, res)
        outs.append(p)
        print(f"  mouth{i}: region x={box[0]} y={box[1]} w={box[2]} h={box[3]} -> {p}")
    return outs
