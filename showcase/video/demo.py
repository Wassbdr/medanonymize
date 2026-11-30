#!/usr/bin/env python3
"""Demo video and hero GIF, edited from the real captures made by `capture.py`.

UI frames are screenshots of the running review UI; the camera zooms and pans on
them. Terminal frames replay the recorded command output, sped up, with the real
duration shown.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from data import BUILD, ROOT
from draw import H, W, canvas, caption, ease, lerp, panel, render, rgb, span, text
from PIL import Image, ImageDraw

sys.path.insert(0, str(ROOT / "showcase"))
import style  # noqa: E402

VIDEO = ROOT / "showcase" / "videos" / "demo.mp4"
HERO = ROOT / "showcase" / "hero.gif"
MOVE = 0.9                       # seconds of camera travel between two shots
HERO_SHOTS = (2, 3, 4, 5, 6, 7)  # tagged output, surname vs diagnosis, manual correction
TERM_LINES, TERM_COLS = 17, 112


class Ui:
    """Camera over the UI screenshots: one (centre, zoom) per shot, eased in between."""

    def __init__(self, shots: list[dict]) -> None:
        self.shots = shots
        self.images = [Image.open(BUILD / "shots" / s["image"]).convert("RGB").resize((W, H))
                       for s in shots]
        self.starts, at = [], 0.0
        for shot in shots:
            self.starts.append(at)
            at += shot["hold"] + MOVE
        self.seconds = at

    def camera(self, shot: dict) -> tuple[float, float, float]:
        zoom = shot["zoom"]
        if not shot["focus"]:
            return W / 2, H / 2, 1.0
        x, y, w, h = shot["focus"]
        half_w, half_h = W / zoom / 2, H / zoom / 2
        return (min(max(x + w / 2, half_w), W - half_w), min(max(y + h / 2, half_h), H - half_h),
                zoom)

    def frame(self, t: float, _=None) -> Image.Image:
        index = max(i for i, start in enumerate(self.starts) if start <= t)
        shot, local = self.shots[index], t - self.starts[index]
        previous = self.shots[index - 1] if index else shot
        move = ease(local / MOVE) if index else 1.0
        cx, cy, zoom = lerp(self.camera(previous), self.camera(shot), move)
        base = self.images[index]
        if index and local < 0.35:
            base = Image.blend(self.images[index - 1], base, ease(local / 0.35))
        half_w, half_h = W / zoom / 2, H / zoom / 2
        box = (cx - half_w, cy - half_h, cx + half_w, cy + half_h)
        image = base.resize((W, H), Image.Resampling.BICUBIC, box=box)
        draw = ImageDraw.Draw(image, "RGBA")

        def place(point):
            return (point[0] - box[0]) * zoom, (point[1] - box[1]) * zoom

        if shot["mark"] and move >= 1.0:
            x, y, w, h = shot["mark"]
            a = span(local, MOVE, 0.4)
            (x0, y0), (x1, y1) = place((x - 6, y - 5)), place((x + w + 6, y + h + 5))
            draw.rounded_rectangle((x0, y0, x1, y1), 8, outline=(*rgb(style.MASK), round(255 * a)),
                                   width=5)
        start = previous["cursor"] or shot["cursor"]
        if shot["cursor"]:
            px, py = place(lerp(tuple(start), tuple(shot["cursor"]), move))
            draw.ellipse((px - 26, py - 26, px + 26, py + 26), fill=(*rgb(style.MASK), 70),
                         outline=(*rgb(style.MASK), 255), width=4)
            draw.polygon([(px, py), (px, py + 30), (px + 8, py + 23), (px + 14, py + 36),
                          (px + 19, py + 34), (px + 13, py + 21), (px + 23, py + 21)],
                         fill=(20, 26, 40, 255), outline=(255, 255, 255, 255))
        caption(draw, shot["caption"], span(local, 0.3, 0.4))
        return image

    def segment(self, indices) -> tuple[float, float]:
        first, last = min(indices), max(indices)
        return self.starts[first] + MOVE, self.starts[last] + MOVE + self.shots[last]["hold"]


def card(title: str, lines: list[str], note: str = ""):
    def scene(t, d):
        image, draw = canvas()
        a = span(t, 0.1, 0.6)
        text(draw, (W / 2, 400), title, 96, style.TEXT, "SemiBold", anchor="mm", alpha=a)
        for index, line in enumerate(lines):
            text(draw, (W / 2, 520 + index * 62), line, 42, style.MUTED, anchor="mm",
                 alpha=span(t, 0.5 + index * 0.3, 0.6))
        if note:
            text(draw, (W / 2, 760), note, 32, style.MASK, "Medium", anchor="mm",
                 alpha=span(t, 1.2, 0.6))
        return image
    return scene


def terminal(title: str, sessions: list[dict], note: str, seconds: float):
    """Replay `sessions` one after the other in `seconds`; typing, then the recorded lines."""
    share = [max(2.5, min(s["seconds"], 60) ** 0.5 * 1.4 + 1.5) for s in sessions]
    scale = (seconds - 1.5) / sum(share)
    share = [value * scale for value in share]

    def scene(t, d):
        image, draw = canvas()
        text(draw, (96, 62), "TERMINAL", 26, style.MASK, "SemiBold", mono=True)
        text(draw, (96, 100), title, 54, style.TEXT, "SemiBold")
        panel(draw, (96, 190, 1824, 950), "#0a0f18")
        lines, at = [], 0.0
        for session, length in zip(sessions, share):
            local = t - at
            if local < 0:
                break
            typed = round(len(session["command"]) * min(1.0, local / 1.0))
            lines.append(("$ " + session["command"][:typed], style.KEEP))
            if local >= 1.2:
                progress = min(1.0, (local - 1.2) / max(0.1, length - 2.0))
                elapsed = session["seconds"] * progress
                lines += [(line["text"], style.TEXT) for line in session["lines"]
                          if line["t"] <= elapsed]
                if progress >= 1.0:
                    lines.append((f"# exit {session['exit']}, {session['seconds']:.1f} s real time",
                                  style.MUTED))
            at += length
        flat = []
        for value, colour in lines:
            value = value.replace("\t", "  ")
            flat += [(value[i:i + TERM_COLS], colour) for i in range(0, max(len(value), 1), TERM_COLS)]
        for row, (value, colour) in enumerate(flat[-TERM_LINES:]):
            emphasis = colour == style.TEXT and ("ERROR" in value or value.strip().isdigit())
            text(draw, (126, 214 + row * 42), value, 25,
                 style.MASK if emphasis else colour, mono=True)
        caption(draw, note, span(t, 0.8, 0.5))
        return image
    return scene


def gif(source: Path, start: float, end: float, target: Path) -> None:
    palette = BUILD / "hero_palette.png"
    speed = max(1.0, (end - start) / 19.0)        # the loop stays under 20 s
    scale = f"setpts=PTS/{speed:.4f},fps=10,scale=960:-1:flags=lanczos"
    cut = ["-ss", f"{start:.2f}", "-t", f"{end - start:.2f}", "-i", str(source)]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *cut, "-vf",
                    f"{scale},palettegen=max_colors=96:stats_mode=diff", str(palette)], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *cut, "-i", str(palette), "-lavfi",
                    f"{scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
                    str(target)], check=True)


def main() -> int:
    capture = json.loads((BUILD / "capture.json").read_text(encoding="utf-8"))
    ui = Ui(capture["shots"])
    sessions = capture["terminal"]
    scenes = [
        ("intro", 4.0, card("MedAnonymize", ["A real run of the review UI and the batch command",
                                             "on fictitious French medical letters."],
                            "Rules mode, one machine, no network connection")),
        ("ui", ui.seconds, ui.frame),
        ("batch", 13.0, terminal("Batch mode: a folder of letters, text and scanned", sessions[:2],
                                 "--jobs runs documents in parallel; the report has counts, no values",
                                 13.0)),
    ]
    if len(sessions) > 2:
        scenes.append(("offline", 11.0, terminal(
            "Same batch with the network removed", sessions[2:],
            "No network namespace, strace on connect(): 0 internet sockets", 11.0)))
    scenes.append(("end", 4.5, card("MedAnonymize", ["github.com/Wassbdr/classify_extract"],
                                    "Every document shown is fictitious")))
    if len(sys.argv) > 1:                      # still frames for inspection: demo.py 3.0 12.5
        elapsed = 0.0
        for name, seconds, scene in scenes:
            for at in map(float, sys.argv[1:]):
                if elapsed <= at < elapsed + seconds:
                    scene(at - elapsed, seconds).save(BUILD / f"demo_{at:05.1f}.png")
            elapsed += seconds
        return 0
    starts = render(VIDEO, scenes, crf=24)
    first, last = ui.segment(HERO_SHOTS)
    gif(VIDEO, starts["ui"] + first - MOVE + 0.4, starts["ui"] + last, HERO)
    starts["hero"] = [starts["ui"] + first - MOVE + 0.4, starts["ui"] + last]
    (BUILD / "demo.json").write_text(json.dumps(starts, indent=1), encoding="utf-8")
    print(f"{VIDEO.relative_to(ROOT)}: {starts['end']:.1f} s; {HERO.relative_to(ROOT)}: "
          f"{HERO.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
