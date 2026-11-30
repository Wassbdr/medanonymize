#!/usr/bin/env python3
"""Write showcase/media.json: every media asset with its measured properties."""

from __future__ import annotations

import json
import subprocess
import sys

from data import ROOT

SHOWCASE = ROOT / "showcase"
ASSETS = [
    ("showcase/hero.gif", "gif", "Review UI on a fictitious scanned letter: identifiers tagged, "
     "a surname kept apart from a diagnosis, one span corrected by hand."),
    ("showcase/videos/demo.mp4", "video", "Real run of the review UI, the batch command with "
     "--jobs and the same batch with the network removed."),
    ("showcase/videos/explainer.mp4", "video", "How a scan becomes word boxes, layout, span "
     "decisions, tags and shifted dates, with the measured held-out results."),
    ("showcase/videos/demo.png", "image", "Still frame of the demo video."),
    ("showcase/videos/explainer.png", "image", "Still frame of the explainer video."),
    ("showcase/poster.png", "image", "Poster: OCR word boxes, pseudonymised output and the "
     "held-out headline figures."),
    ("showcase/pipeline.png", "image", "Pipeline diagram from PDF to reviewed pseudonymised text."),
]


def probe(path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
         "stream=width,height,codec_name,nb_read_packets,avg_frame_rate:format=duration", "-of",
         "json", str(path)], check=True, capture_output=True, text=True).stdout
    data = json.loads(out)
    stream = data["streams"][0]
    duration = float(data["format"].get("duration") or 0)
    if not duration and path.suffix == ".gif":
        num, den = map(int, stream["avg_frame_rate"].split("/"))
        duration = int(stream["nb_read_packets"]) * den / num
    return {"width": stream["width"], "height": stream["height"], "codec": stream["codec_name"],
            "duration": round(duration, 1)}


def main() -> int:
    assets = []
    for relative, kind, caption in ASSETS:
        path = ROOT / relative
        info = probe(path)
        assets.append({"path": relative, "kind": kind,
                       "duration": info["duration"] if kind != "image" else 0,
                       "size": path.stat().st_size, "width": info["width"],
                       "height": info["height"], "caption": caption})
        limit = {"gif": 8e6, "video": 10e6}.get(kind)
        if limit and path.stat().st_size >= limit:
            raise SystemExit(f"{relative} is over its size limit")
        if kind == "video" and (info["codec"], info["width"], info["height"]) != ("h264", 1920, 1080):
            raise SystemExit(f"{relative} is not 1080p H.264")
        if kind == "video" and not 45 <= info["duration"] <= 90:
            raise SystemExit(f"{relative} lasts {info['duration']} s")
        if kind == "gif" and not 10 <= info["duration"] <= 20:
            raise SystemExit(f"{relative} lasts {info['duration']} s")
    (SHOWCASE / "media.json").write_text(json.dumps({"assets": assets}, ensure_ascii=False, indent=2)
                                         + "\n", encoding="utf-8")
    for asset in assets:
        print(f"{asset['path']}: {asset['width']}x{asset['height']}, {asset['duration']} s, "
              f"{asset['size'] / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
