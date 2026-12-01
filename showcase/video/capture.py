#!/usr/bin/env python3
"""Capture the real product for the demo: review UI screenshots and terminal sessions.

The UI is the local server in rules mode, driven by Playwright on the fictitious
scanned letter built by `data.py`. The terminal sessions are the commands shown,
run in a pseudo-terminal with their output and timing recorded.
"""

from __future__ import annotations

import json
import os
import pty
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from data import BUILD, ROOT, batch_documents, demo_documents, demo_key

PORT = int(os.environ.get("SHOWCASE_PORT", "8061"))
URL = f"http://127.0.0.1:{PORT}/"
SCALE = 1.5                      # 1280x720 CSS pixels captured at 1920x1080
MISSED = "BLANCA"                # a name the OCR glued to a bracket: the reviewer tags it
PARSER_NOTICES = ("=== Document parser messages ===", "RapidOCR is missing",
                  "Using Tesseract for OCR processing.")

RECT = """word => {
  const walker = document.createTreeWalker(document.getElementById('editor'), NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, i = node.data.indexOf(word);
    if (i >= 0) {
      const r = document.createRange();
      r.setStart(node, i); r.setEnd(node, i + word.length);
      const b = r.getBoundingClientRect();
      return [b.x, b.y, b.width, b.height];
    }
  }
  return null;
}"""

# Rectangle of the tag element that follows the text `word`.
NEXT_TAG = """word => {
  const walker = document.createTreeWalker(document.getElementById('editor'), NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.data.trimEnd().endsWith(word) && node.nextSibling && node.nextSibling.getBoundingClientRect) {
      const b = node.nextSibling.getBoundingClientRect();
      return [b.x, b.y, b.width, b.height];
    }
  }
  return null;
}"""


class Shots:
    def __init__(self, page) -> None:
        self.page, self.items = page, []
        self.folder = BUILD / "shots"
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.mkdir(parents=True)

    def take(self, caption: str, hold: float, focus=None, cursor=None, zoom: float = 1.0,
             mark=None) -> None:
        name = f"{len(self.items):02d}.png"
        self.page.screenshot(path=str(self.folder / name))
        scale = lambda values: [v * SCALE for v in values] if values else None  # noqa: E731
        self.items.append({"image": name, "caption": caption, "hold": hold, "zoom": zoom,
                           "focus": scale(focus), "cursor": scale(cursor), "mark": scale(mark)})


def centre(box) -> list[float]:
    return [box[0] + box[2] / 2, box[1] + box[3] / 2]


def scroll_to(page, word: str, offset: int = 150) -> list[float]:
    """Bring `word` into view: the editor pane scrolls on its own inside the page."""
    page.evaluate(f"""word => {{
      const editor = document.getElementById('editor');
      editor.scrollIntoView({{ block: 'center', behavior: 'instant' }});
      const box = ({RECT})(word);
      editor.scrollTop += box[1] - editor.getBoundingClientRect().y - {offset};
    }}""", word)
    page.wait_for_timeout(400)
    return page.evaluate(RECT, word)


def review_ui(scanned: Path) -> list[dict]:
    from playwright.sync_api import sync_playwright

    env = {**os.environ, "MEDANONYMIZE_MODE": "rules", "MEDANONYMIZE_PORT": str(PORT),
           "MEDANONYMIZE_OPEN_BROWSER": "0"}
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(f"port {PORT} is in use")
    server = subprocess.Popen([sys.executable, "-m", "medanonymize.cli", "serve"], env=env,
                              cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(200):
            try:
                urllib.request.urlopen(URL + "health", timeout=1)
                break
            except OSError:
                time.sleep(0.3)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(viewport={"width": 1280, "height": 720},
                                          device_scale_factor=SCALE, accept_downloads=True,
                                          locale="fr-FR")
            page = context.new_page()
            page.goto(URL)
            shots = Shots(page)
            zone = page.locator("#drop-zone").bounding_box()
            drop = [zone["x"], zone["y"], zone["width"], zone["height"]]
            shots.take("Local review UI, rules mode: the server listens on 127.0.0.1 only", 3.0,
                       cursor=[640, 620])
            shots.take("Drop a scanned letter (fictitious patient, noisy scan profile)", 2.4,
                       focus=drop, cursor=centre(drop), zoom=1.25, mark=drop)

            page.set_input_files("#file-input", str(scanned))
            page.wait_for_selector("#editor-section:not(.hidden)", timeout=120000)
            page.wait_for_function(
                "/<NOM_[1-9][0-9]*>/.test(document.getElementById('editor').innerText)")
            total = page.inner_text("#stat-total")
            page.locator("#stats-bar").scroll_into_view_if_needed()
            page.wait_for_timeout(400)
            stats = page.locator("#stats-bar").bounding_box()
            stats = [stats["x"], stats["y"], stats["width"], stats["height"]]
            shots.take(f"OCR, layout and rules ran locally: {total} identifiers tagged", 3.6,
                       focus=stats, cursor=centre(stats), zoom=1.2)

            line = scroll_to(page, "Diagnostic : maladie d'Alzheimer")
            name = page.evaluate(NEXT_TAG, "Cher")
            both = [min(name[0], line[0]) - 30, min(name[1], line[1]) - 30,
                    900, abs(line[1] - name[1]) + line[3] + 60]
            shots.take("The patient's surname is Parkinson: tagged as a name", 3.6,
                       focus=both, cursor=centre(name), zoom=1.9, mark=name)
            shots.take("\"maladie d'Alzheimer\" is a diagnosis: the clinical guard keeps it", 3.8,
                       focus=[line[0], both[1], line[2], both[3]],
                       cursor=centre(line), zoom=1.55, mark=line)

            missed = scroll_to(page, MISSED)
            around = [missed[0] - 330, missed[1] - 110, 760, 240]
            shots.take("Review: OCR glued a bracket to a name, so no rule matched it", 3.6,
                       focus=around, cursor=centre(missed), zoom=1.9, mark=missed)
            middle = missed[1] + missed[3] / 2
            page.mouse.move(missed[0], middle)
            page.mouse.down()
            page.mouse.move(missed[0] + missed[2], middle, steps=8)
            page.mouse.up()
            page.wait_for_timeout(500)
            selected = page.evaluate("window.getSelection().toString()")
            if selected.strip() != MISSED:
                raise SystemExit(f"selected {selected!r} instead of {MISSED!r}")
            chip = page.locator("#tag-chips .tag-chip", has_text="NOM").first
            chip.evaluate("e => e.scrollIntoView({ block: 'center', behavior: 'instant' })")
            page.wait_for_timeout(300)
            box = chip.bounding_box()
            box = [box["x"], box["y"], box["width"], box["height"]]
            missed = page.evaluate(RECT, MISSED)
            shots.take("Select the word, then pick the tag", 3.0,
                       focus=[box[0] - 60, box[1] - 60, 900, 420], cursor=centre(box), zoom=1.6,
                       mark=box)
            page.mouse.click(*centre(box))
            page.wait_for_timeout(600)
            if MISSED in page.inner_text("#editor"):
                raise SystemExit("the manual tag was not applied")
            fixed = scroll_to(page, "validé par")
            shots.take("Corrected by hand: the span is now a name tag", 3.2,
                       focus=[fixed[0] - 330, fixed[1] - 110, 760, 240],
                       cursor=centre(fixed), zoom=1.9, mark=[fixed[0], fixed[1], 300, fixed[3]])

            page.locator("#download-btn").scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            button = page.locator("#download-btn").bounding_box()
            button = [button["x"], button["y"], button["width"], button["height"]]
            with page.expect_download() as info:
                page.click("#download-btn")
            exported = info.value.suggested_filename
            shots.take(f"Export stays on disk: {exported}", 3.0,
                       focus=[button[0] - 700, button[1] - 80, 900, 380], cursor=centre(button),
                       zoom=1.5, mark=button)
            browser.close()
        return shots.items
    finally:
        server.terminate()
        server.wait(timeout=10)


def session(command: str, cwd: Path) -> dict:
    """Run `command` in a pseudo-terminal; return its lines with arrival times."""
    master, slave = pty.openpty()
    start = time.monotonic()
    process = subprocess.Popen(["bash", "-c", command], cwd=cwd, stdout=slave, stderr=slave,
                               stdin=subprocess.DEVNULL, close_fds=True,
                               env={**os.environ, "COLUMNS": "110", "TERM": "dumb"})
    os.close(slave)
    lines, pending = [], b""
    while True:
        try:
            chunk = os.read(master, 4096)
        except OSError:
            break
        if not chunk:
            break
        pending += chunk
        *done, pending = pending.split(b"\n")
        now = time.monotonic() - start
        lines += [{"t": now, "text": line.decode("utf-8", "replace").rstrip("\r")} for line in done]
    if pending:
        lines.append({"t": time.monotonic() - start, "text": pending.decode("utf-8", "replace")})
    code = process.wait()
    shown = [line for line in lines
             if line["text"].strip() and not any(n in line["text"] for n in PARSER_NOTICES)]
    return {"command": command, "exit": code, "seconds": time.monotonic() - start,
            "lines": shown}


def terminal() -> list[dict]:
    work = BUILD / "terminal"
    shutil.rmtree(work, ignore_errors=True)
    batch_documents(work / "lettres")
    path = f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"
    os.environ["PATH"] = path
    sessions = [
        session("medanonymize lettres --mode rules --jobs 4 -o sortie --report rapport.json", work),
        session("ls sortie | grep -c doc_ && head -n 16 rapport.json", work),
    ]
    if subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode == 0 \
            and shutil.which("strace"):
        sessions += [
            session("unshare -rn strace -f -e trace=connect -o connect.log "
                    "medanonymize lettres --mode rules --quiet -o hors_ligne", work),
            session("ls hors_ligne/*.txt | wc -l && grep -c 'sa_family=AF_INET' connect.log || true",
                    work),
        ]
    for item in sessions[:1] + sessions[2:3]:
        if item["exit"]:
            raise SystemExit(f"command failed: {item['command']}")
    return sessions


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    demo_key()
    _, scanned = demo_documents()
    result = {"shots": review_ui(scanned), "terminal": terminal()}
    (BUILD / "capture.json").write_text(json.dumps(result, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    print(f"{len(result['shots'])} UI shots, {len(result['terminal'])} terminal sessions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
