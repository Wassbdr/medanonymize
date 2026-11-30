"""Frame drawing and encoding shared by the videos: one palette, IBM Plex, eased motion."""

from __future__ import annotations

import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import style  # noqa: E402

W, H, FPS = 1920, 1080, 25


@lru_cache(maxsize=None)
def font(size: int, weight: str = "Regular", mono: bool = False):
    return style.pil_font(size, style.MONO if mono else style.SANS, weight)


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def span(t: float, start: float, length: float) -> float:
    """Eased progress of a step that starts at `start` and lasts `length` seconds."""
    return ease((t - start) / length) if length else float(t >= start)


def lerp(a, b, t: float):
    if isinstance(a, (tuple, list)):
        return tuple(x + (y - x) * t for x, y in zip(a, b))
    return a + (b - a) * t


def rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def mix(a: str, b: str, t: float) -> tuple[int, int, int]:
    return tuple(round(v) for v in lerp(rgb(a), rgb(b), t))  # type: ignore[return-value]


def canvas(colour: str = style.BG) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (W, H), colour)
    return image, ImageDraw.Draw(image, "RGBA")


def text(draw, xy, value: str, size: int = 34, colour=style.TEXT, weight: str = "Regular",
         mono: bool = False, anchor: str = "la", alpha: float = 1.0) -> float:
    fill = (*(rgb(colour) if isinstance(colour, str) else colour), round(255 * alpha))
    draw.text(xy, value, font=font(size, weight, mono), fill=fill, anchor=anchor)
    return draw.textlength(value, font=font(size, weight, mono))


def panel(draw, box, fill=style.PANEL, outline=style.LINE, radius: int = 14, width: int = 2,
          alpha: float = 1.0) -> None:
    a = round(255 * alpha)
    draw.rounded_rectangle(box, radius, fill=(*rgb(fill), a) if fill else None,
                           outline=(*rgb(outline), a) if outline else None, width=width)


def caption(draw, value: str, alpha: float = 1.0, y: int = H - 96) -> None:
    """Short line at the bottom of the frame, same place in every video."""
    if not value or alpha <= 0:
        return
    width = draw.textlength(value, font=font(36, "Medium"))
    box = (W / 2 - width / 2 - 34, y - 16, W / 2 + width / 2 + 34, y + 62)
    draw.rounded_rectangle(box, 14, fill=(*rgb(style.BG), round(235 * alpha)),
                           outline=(*rgb(style.MASK), round(255 * alpha)), width=2)
    text(draw, (W / 2, y + 23), value, 36, style.TEXT, "Medium", anchor="mm", alpha=alpha)


def header(draw, step: str, title: str, alpha: float = 1.0) -> None:
    text(draw, (96, 62), step, 26, style.MASK, "SemiBold", mono=True, alpha=alpha)
    text(draw, (96, 100), title, 54, style.TEXT, "SemiBold", alpha=alpha)


def fit(image: Image.Image, box: tuple[int, int]) -> Image.Image:
    scale = min(box[0] / image.width, box[1] / image.height)
    return image.resize((round(image.width * scale), round(image.height * scale)),
                        Image.Resampling.LANCZOS)


class Encoder:
    """Pipe RGB frames to ffmpeg: H.264, yuv420p, 1080p, no audio track."""

    def __init__(self, path: Path, crf: int = 23) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.frames = 0
        self.process = subprocess.Popen(
            ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
             "-profile:v", "high", "-pix_fmt", "yuv420p", "-crf", str(crf), "-preset", "slow",
             "-movflags", "+faststart", str(path)],
            stdin=subprocess.PIPE,
        )

    def add(self, image: Image.Image, repeat: int = 1) -> None:
        data = image.tobytes()
        for _ in range(repeat):
            self.process.stdin.write(data)  # type: ignore[union-attr]
        self.frames += repeat

    def close(self) -> float:
        self.process.stdin.close()  # type: ignore[union-attr]
        if self.process.wait():
            raise SystemExit("ffmpeg failed")
        return self.frames / FPS


def render(path: Path, scenes, crf: int = 23) -> dict:
    """`scenes` is a list of (name, seconds, draw(t, seconds) -> Image). Returns start times."""
    encoder, starts, previous = Encoder(path, crf), {}, None
    fade = round(0.4 * FPS)
    for name, seconds, draw_scene in scenes:
        starts[name] = encoder.frames / FPS
        for index in range(round(seconds * FPS)):
            frame = draw_scene(index / FPS, seconds)
            if previous is not None and index < fade:
                frame = Image.blend(previous, frame, ease((index + 1) / fade))
            encoder.add(frame)
        previous = frame
    starts["end"] = encoder.close()
    return starts
