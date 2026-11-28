"""NFR1 imperceptibility and capacity metrics (Ch3 Table 3.12)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from rapidfuzz.distance import Levenshtein
from scipy.ndimage import uniform_filter

from leaktrace.canonical import canonicalise

_FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
          "C:/Windows/Fonts/arial.ttf"]


def _render(text: str, lines: int = 30, width: int = 90):
    from PIL import Image, ImageDraw, ImageFont

    font_path = next((f for f in _FONTS if Path(f).is_file()), None)
    if font_path is None:
        return None
    font = ImageFont.truetype(font_path, 16)
    body = [ln[:width] for ln in text.split("\n") if ln.strip()][:lines]
    img = Image.new("L", (width * 9, 22 * len(body) + 10), 255)
    draw = ImageDraw.Draw(img)
    for i, ln in enumerate(body):
        draw.text((5, 5 + 22 * i), ln, font=font, fill=0)
    return np.asarray(img, dtype=float)


def ssim(a: np.ndarray, b: np.ndarray, win: int = 7) -> float:
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu_a, mu_b = uniform_filter(a, win), uniform_filter(b, win)
    va = uniform_filter(a * a, win) - mu_a**2
    vb = uniform_filter(b * b, win) - mu_b**2
    cov = uniform_filter(a * b, win) - mu_a * mu_b
    m = ((2 * mu_a * mu_b + c1) * (2 * cov + c2)) / ((mu_a**2 + mu_b**2 + c1) * (va + vb + c2))
    return float(m.mean())


def measure(original: str, marked: str) -> dict:
    a, b = _render(original), _render(marked)
    return {
        "char_count_diff": len(marked) - len(original),
        "canonical_edit_distance": Levenshtein.distance(canonicalise(original), canonicalise(marked)),
        "utf8_overhead_bytes": len(marked.encode()) - len(original.encode()),
        "non_ascii_share": sum(1 for ch in marked if ord(ch) > 127) / max(1, len(marked)),
        "ssim": round(ssim(a, b), 5) if a is not None and b is not None and a.shape == b.shape else "",
    }


def capacity(text: str, period: int = 29, payload_bits: int = 56) -> dict:
    spaces = text.count(" ")
    reps = spaces // period
    return {"ordinary_spaces": spaces, "complete_repetitions": reps, "embedded_bits": reps * payload_bits,
            "bits_per_char": round(reps * payload_bits / max(1, len(text)), 5),
            "capacity_ratio_pct": round(100 * reps * payload_bits / max(1, len(text)), 4)}
