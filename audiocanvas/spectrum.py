"""Spectrum bars.

Each bar is the mean FFT magnitude of one frequency band, taken from a Hann-windowed
slice of audio centred slightly *ahead* of the current frame, so the picture reacts
when you hear the sound rather than a beat later.

Heights are auto-calibrated per track: the 99th percentile of the track maps to a fixed
fraction of the maximum height, so quiet and loud recordings look alike without tuning.
"""
import numpy as np

PRESETS = {
    # Speech, ASMR, podcasts, audiobooks: a calm, linear low band where voices live.
    "voice": dict(scale="linear", fmin=0.0, fmax=1700.0, window=0.128, equalize=0.0, release=0.0, db_range=0.0, height=1.0),
    # Music: mel-spaced bands over the full range, per-band balance so bass does not dominate,
    # and a short fall-off so beats read clearly.
    "music": dict(scale="mel", fmin=50.0, fmax=8000.0, window=0.093, equalize=0.7, release=0.72, db_range=32.0,
                  height=1.7),
}

LEAD = 0.15  # seconds the picture looks ahead of the sound


def _mel(f):
    return 2595 * np.log10(1 + f / 700)


def _imel(m):
    return 700 * (10 ** (m / 2595) - 1)


def shape(v, db_range):
    """Optional decibel mapping: the calibrated level 1.0 stays 1.0, `db_range` dB below it becomes 0."""
    if not db_range:
        return v
    return np.maximum(1 + 20 * np.log10(np.maximum(v, 1e-9)) / db_range, 0)


class Spectrum:
    def __init__(self, sr, bars, scale, fmin, fmax, window, **_):
        self.sr, self.bars = sr, bars
        n = int(window * sr) // 2 * 2
        self.n = n
        self.hann = np.hanning(n).astype(np.float32)
        freqs = np.fft.rfftfreq(n, 1 / sr)
        fmax = min(fmax, sr / 2 - 1)
        if scale == "linear":
            c = np.linspace(fmin, fmax, bars)
            w = (fmax - fmin) / max(bars - 1, 1)
            lo_f, hi_f = c - w / 2, c + w / 2
        elif scale == "mel":
            e = _imel(np.linspace(_mel(fmin), _mel(fmax), bars + 1))
            lo_f, hi_f = e[:-1], e[1:]
        elif scale == "log":
            e = np.geomspace(max(fmin, 20), fmax, bars + 1)
            lo_f, hi_f = e[:-1], e[1:]
        else:
            raise ValueError(f"unknown frequency scale: {scale}")
        self.lo = np.searchsorted(freqs, lo_f)
        self.hi = np.maximum(np.searchsorted(freqs, hi_f), self.lo + 1)

    def at(self, x, center):
        """Band magnitudes for a window centred on sample index `center`."""
        n = self.n
        s = center - n // 2
        seg = np.zeros(n, np.float32)
        a, b = max(s, 0), min(s + n, len(x))
        if b > a:
            seg[a - s:b - s] = x[a:b]
        mag = np.abs(np.fft.rfft(seg * self.hann)) / (n / 4)
        cs = np.concatenate([[0], np.cumsum(mag)])
        return (cs[self.hi] - cs[self.lo]) / (self.hi - self.lo)


def calibrate(spec, x, track_ranges, equalize, samples=600):
    """Per-track gains (tracks x bars) so the track's 99th percentile maps to 1.0."""
    gains = []
    for a, b in track_ranges:
        cs = np.linspace(a + spec.n // 2, max(b - spec.n // 2, a + spec.n // 2 + 1), samples).astype(int)
        S = np.stack([spec.at(x, c) for c in cs])
        g_all = 1 / max(np.percentile(S, 99), 1e-7)
        g_bar = 1 / np.maximum(np.percentile(S, 99, axis=0), 1e-7)
        g_bar = np.minimum(g_bar, g_all * 25)  # don't blow up bands that are basically silent
        gains.append((g_all ** (1 - equalize)) * (g_bar ** equalize))
    return np.array(gains, np.float32)
