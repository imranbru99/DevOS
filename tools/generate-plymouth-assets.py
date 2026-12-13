#!/usr/bin/env python3
"""Generate bold, visible Plymouth splash assets for DevOS."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "build/includes.chroot/usr/share/plymouth/themes/devos"


def boot_background():
    width, height = 960, 540
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        v = y / height
        for x in range(width):
            u = x / width
            halo = math.exp(-((u - 0.5) / 0.39) ** 2 - ((v - 0.4) / 0.41) ** 2)
            sweep = math.exp(-((v - 0.68 + 0.25 * u) / 0.11) ** 2) * halo
            pixels[x, y] = (int(4 + 7 * halo), int(9 + 14 * halo + 7 * sweep),
                            int(19 + 38 * halo + 15 * sweep))
    return image


def motion_frame(phase):
    """Render one seamless animation frame as a transparent overlay."""
    size = (640, 240)
    trails = Image.new("RGBA", size)
    draw = ImageDraw.Draw(trails)
    bounds = (117, 38, 523, 202)
    for index, (span, color) in enumerate(((85, (65, 187, 255)), (105, (69, 113, 252)),
                                           (62, (102, 232, 236)))):
        start = math.degrees(phase) + index * 120
        for step in range(span):
            alpha = int(14 + 190 * (step / span) ** 2)
            draw.arc(bounds, start + step, start + step + 2, (*color, alpha), width=2)
        bounds = (bounds[0] - 33, bounds[1] - 15, bounds[2] + 33, bounds[3] + 15)
    return Image.alpha_composite(trails.filter(ImageFilter.GaussianBlur(7)), trails)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    boot_background().save(OUT / "background.png", optimize=True)
    Image.open(OUT.parents[2] / "pixmaps/devos-logo.png").convert("RGBA").resize(
        (164, 164), Image.Resampling.LANCZOS
    ).save(OUT / "watermark.png", optimize=True)
    for index in range(30):
        motion_frame(math.tau * index / 30).save(OUT / f"throbber-{index:04d}.png", optimize=True)


if __name__ == "__main__":
    main()
