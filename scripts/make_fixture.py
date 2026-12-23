"""Create a synthetic loading-bay clip for local development."""

from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "fixtures"
FRAME_DIR = OUT_DIR / "frames"
CLIP = OUT_DIR / "synthetic-bay.mp4"

WIDTH, HEIGHT, FPS, SECONDS = 640, 360, 10, 10


def sack(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.rounded_rectangle((x - 16, y - 10, x + 16, y + 10), radius=4, fill=(214, 184, 92))


def main() -> None:
    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    total = FPS * SECONDS
    for i in range(total):
        t = i / FPS
        image = Image.new("RGB", (WIDTH, HEIGHT), (46, 52, 48))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 240, HEIGHT), fill=(58, 68, 62))
        draw.rectangle((400, 0, WIDTH, HEIGHT), fill=(72, 58, 42))
        draw.rectangle((300, 20, 340, 340), outline=(120, 190, 210), width=2)
        for n, start in enumerate((0.4, 1.6, 2.8, 4.0, 5.2)):
            progress = min(max((t - start) / 2.2, 0), 1)
            if t >= start:
                x = int(80 + progress * 480)
                sack(draw, x, 80 + n * 50)
        if t >= 3.2:
            progress = min(max((t - 3.2) / 2.2, 0), 1)
            x = int(560 - progress * 480)
            sack(draw, x, 330)
        if 6.4 <= t <= 8.6:
            if t < 7.5:
                progress = (t - 6.4) / 1.1
                x = int(90 + progress * 180)
            else:
                progress = (t - 7.5) / 1.1
                x = int(270 - progress * 180)
            sack(draw, x, 40)
        image.save(FRAME_DIR / f"frame-{i:04d}.png")

    subprocess.check_call(
        [
            "ffmpeg",
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(FRAME_DIR / "frame-%04d.png"),
            "-pix_fmt",
            "yuv420p",
            str(CLIP),
        ]
    )
    print(CLIP)


if __name__ == "__main__":
    main()
