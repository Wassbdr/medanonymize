#!/usr/bin/env python3
"""
Enregistrer la démo de l'interface locale avec Playwright (`recordVideo`).

Scénario, exécuté sur le vrai serveur en mode règles et un CR fictif :
déposer le PDF -> voir les balises -> corriger une entité à la main -> exporter.
La vidéo est l'enregistrement de cette exécution ; elle l'indique à l'écran.
"""

from __future__ import annotations

import base64
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from common import ROOT, demo_pdf
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("SHOWCASE_PORT", "8061"))
URL = f"http://127.0.0.1:{PORT}/"
CORRECTION = "Arras"   # ville citée sans code postal : les règles la laissent passer
CORRECTION_TAG = "<VILLE>"

OVERLAY = """
(() => {
  const badge = document.createElement('div');
  badge.textContent = 'Enregistrement d\\u2019une exécution réelle · CR fictif · mode règles · 100 % local';
  badge.style.cssText = 'position:fixed;top:10px;right:12px;z-index:9999;background:#1f2a44;'
    + 'color:#fff;font:600 13px system-ui,sans-serif;padding:6px 12px;border-radius:6px;opacity:.92';
  document.body.appendChild(badge);
  const cap = document.createElement('div');
  cap.id = 'demo-caption';
  cap.style.cssText = 'position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:9999;'
    + 'background:rgba(20,28,48,.92);color:#fff;font:600 20px system-ui,sans-serif;'
    + 'padding:10px 22px;border-radius:10px;white-space:nowrap;box-shadow:0 4px 18px rgba(0,0,0,.25)';
  document.body.appendChild(cap);
})();
"""


def caption(page, text: str) -> None:
    page.evaluate("t => { document.getElementById('demo-caption').textContent = t; }", text)


def wait_server(timeout: float = 60) -> None:
    limit = time.monotonic() + timeout
    while time.monotonic() < limit:
        try:
            urllib.request.urlopen(URL + "health", timeout=1)
            return
        except OSError:
            time.sleep(0.3)
    raise SystemExit("serveur injoignable")


def main() -> int:
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(f"port {PORT} déjà occupé")
    env = {**os.environ, "MEDANONYMIZE_MODE": "rules", "MEDANONYMIZE_PORT": str(PORT),
           "MEDANONYMIZE_OPEN_BROWSER": "0"}
    server = subprocess.Popen([sys.executable, "-m", "medanonymize.cli", "serve"], env=env,
                              cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tmp = Path(tempfile.mkdtemp(prefix="medanon-demo-"))
    try:
        wait_server()
        pdf = demo_pdf(tmp / "compte_rendu_fictif.pdf")
        payload = base64.b64encode(pdf.read_bytes()).decode()

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(
                viewport={"width": 1280, "height": 720}, device_scale_factor=1,
                record_video_dir=str(tmp), record_video_size={"width": 1280, "height": 720},
                accept_downloads=True, locale="fr-FR",
            )
            page = context.new_page()
            page.goto(URL)
            page.evaluate(OVERLAY)
            caption(page, "1 · Choisir les options, puis déposer un CR PDF fictif")
            page.wait_for_timeout(1200)
            page.select_option("#date-mode", "tag")
            page.wait_for_timeout(1200)

            page.evaluate(
                """([b64, name]) => {
                  const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
                  const dt = new DataTransfer();
                  dt.items.add(new File([bytes], name, { type: 'application/pdf' }));
                  const zone = document.getElementById('drop-zone');
                  for (const type of ['dragenter', 'dragover']) {
                    zone.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true }));
                  }
                  setTimeout(() => zone.dispatchEvent(
                    new DragEvent('drop', { dataTransfer: dt, bubbles: true })), 700);
                }""",
                [payload, pdf.name],
            )
            page.wait_for_selector("#editor-section:not([hidden])", timeout=60000)
            page.wait_for_function("document.getElementById('editor').innerText.includes('<NOM>')")
            page.locator("#stats-bar").scroll_into_view_if_needed()
            caption(page, "2 · Identifiants balisés sur le poste : noms, dates, NIR, IBAN…")
            page.wait_for_timeout(2500)
            page.evaluate("""() => {
              const palette = document.querySelector('.tag-palette');
              const top = palette.getBoundingClientRect().top + window.scrollY - 70;
              window.scrollTo({ top, behavior: 'smooth' });
            }""")
            page.wait_for_timeout(2500)

            caption(page, f"3 · Correction à la main : « {CORRECTION} » a échappé aux règles")
            box = page.evaluate(
                """word => {
                  const walker = document.createTreeWalker(document.getElementById('editor'),
                                                           NodeFilter.SHOW_TEXT);
                  while (walker.nextNode()) {
                    const node = walker.currentNode, i = node.data.indexOf(word);
                    if (i >= 0) {
                      const r = document.createRange();
                      r.setStart(node, i); r.setEnd(node, i + word.length);
                      const b = r.getBoundingClientRect();
                      return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
                    }
                  }
                  return null;
                }""",
                CORRECTION,
            )
            if not box:
                raise SystemExit(f"« {CORRECTION} » introuvable dans la sortie")
            page.mouse.move(box["x"] - 120, box["y"] + 60)
            page.mouse.move(box["x"], box["y"], steps=15)
            page.mouse.dblclick(box["x"], box["y"])
            page.wait_for_timeout(1300)
            chip = page.locator("#tag-chips .tag-chip", has_text=CORRECTION_TAG)
            chip_box = chip.bounding_box()
            page.mouse.move(chip_box["x"] + chip_box["width"] / 2,
                            chip_box["y"] + chip_box["height"] / 2, steps=15)
            page.wait_for_timeout(500)
            page.mouse.click(chip_box["x"] + chip_box["width"] / 2,
                             chip_box["y"] + chip_box["height"] / 2)
            page.wait_for_timeout(2500)
            text = page.inner_text("#editor")
            if CORRECTION in text.split("médecin traitant à")[1][:20]:
                raise SystemExit("la correction manuelle n'a pas été appliquée")

            caption(page, "4 · Exporter le texte pseudonymisé (Markdown)")
            page.locator("#download-btn").scroll_into_view_if_needed()
            page.locator("#download-btn").hover()
            page.wait_for_timeout(800)
            with page.expect_download() as info:
                page.click("#download-btn")
            exported = tmp / info.value.suggested_filename
            info.value.save_as(exported)
            assert CORRECTION_TAG in exported.read_text(encoding="utf-8")
            caption(page, f"Exporté : {exported.name} — aucune donnée n'a quitté le poste")
            page.wait_for_timeout(3000)

            video = page.video.path()
            context.close()
            browser.close()
        shutil.copy(video, HERE / "demo.webm")
        print(f"Vidéo : {HERE / 'demo.webm'}")
    finally:
        server.terminate()
        server.wait(timeout=10)
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
