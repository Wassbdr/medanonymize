#!/usr/bin/env python3
"""
Script d'empaquetage PyInstaller pour générer l'exécutable Windows MedAnonymize (.exe).
"""

import sys
from pathlib import Path

def build_windows_exe():
    print("[+] Lancement de l'empaquetage MedAnonymize AI pour Windows...")
    
    spec_content = """# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['app.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('static', 'static'),
        ('pipeline.py', '.'),
    ],
    hiddenimports=[
        'pymupdf4llm',
        'edsnlp',
        'spacy',
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='MedAnonymize-Setup',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
"""

    spec_file = Path("MedAnonymize.spec")
    spec_file.write_text(spec_content, encoding="utf-8")
    print(f"[+] Spec file créé : {spec_file.resolve()}")

if __name__ == "__main__":
    build_windows_exe()
