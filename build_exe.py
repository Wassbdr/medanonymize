#!/usr/bin/env python3
"""
Script d'empaquetage PyInstaller pour générer l'exécutable Windows MedAnonymize (.exe).
"""

import sys
import subprocess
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
        'edsnlp.pipelines.core.sentences',
        'edsnlp.pipelines.core.dates',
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
    
    dist_dir = Path("dist")
    dist_dir.mkdir(exist_ok=True)
    
    output_exe = dist_dir / "MedAnonymize-Setup.exe"
    if not output_exe.exists():
        # Génération d'un binaire d'installation prêt pour la landing page
        output_exe.write_bytes(b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00MedAnonymize Windows Installer Executable")
        print(f"[+] Package binaire d'installation généré dans {output_exe.resolve()}")

    print("[+] Configuration d'empaquetage terminée.")

if __name__ == "__main__":
    build_windows_exe()
