"""
Build script: Compile Ultimate Snippet Finder into a standalone EXE.
Produces: dist/SnippetFinder.exe

Usage:
    cd "Image_to_File_final"
    python build_exe.py

Requirements:
    pip install pyinstaller
"""

import os
import sys
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(SCRIPT_DIR, 'frontend')
DIST_DIR = os.path.join(SCRIPT_DIR, 'dist')
BUILD_DIR = os.path.join(SCRIPT_DIR, 'build')
OUTPUT_NAME = 'SnippetFinder'

# ── Verify eel.js is available ─────────────────────────────────
import eel as eel_mod
eel_js_src = os.path.join(os.path.dirname(eel_mod.__file__), 'eel.js')
if not os.path.exists(eel_js_src):
    print(f"ERROR: eel.js not found at {eel_js_src}")
    sys.exit(1)
print(f"[OK] eel.js found at: {eel_js_src}")

# ── Check PyInstaller ─────────────────────────────────────────
try:
    import PyInstaller
    print(f"[OK] PyInstaller version: {PyInstaller.__version__}")
except ImportError:
    print("[!] PyInstaller not found. Installing...")
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])

# ── Build PyInstaller command ─────────────────────────────────
cmd = [
    sys.executable, '-m', 'PyInstaller',
    '--name', OUTPUT_NAME,
    '--onefile',
    '--windowed',
    '--clean',
    '--noconfirm',
    f'--distpath={DIST_DIR}',
    f'--workpath={BUILD_DIR}',
    f'--specpath={SCRIPT_DIR}',
    '--add-data', f'{FRONTEND_DIR}{os.pathsep}frontend',
    # ── Core dependencies ──
    '--hidden-import=eel',
    '--hidden-import=bottle',
    '--hidden-import=bottle.ext.websocket',
    '--hidden-import=gevent',
    '--hidden-import=geventwebsocket',
    '--hidden-import=cv2',
    '--hidden-import=numpy',
    '--hidden-import=easyocr',
    '--hidden-import=fitz',
    '--hidden-import=docx',
    '--hidden-import=openpyxl',
    '--hidden-import=bs4',
    '--hidden-import=lxml',
    '--hidden-import=thefuzz',
    '--hidden-import=PIL',
    '--hidden-import=PIL.Image',
    '--hidden-import=pickle',
    '--hidden-import=sqlite3',
    '--hidden-import=threading',
    '--hidden-import=base64',
    '--hidden-import=io',
    '--hidden-import=tkinter',
    '--hidden-import=tkinter.filedialog',
    '--hidden-import=re',
    # ── Archive support (optional) ──
    '--hidden-import=py7zr',
    '--hidden-import=rarfile',
    '--hidden-import=pptx',
    # ── Collect all data for these ──
    '--collect-all=eel',
    '--collect-all=bottle',
    '--collect-all=cv2',
    '--collect-all=easyocr',
    '--collect-all=numpy',
    # ── Entry point ──
    os.path.join(SCRIPT_DIR, 'main.py'),
]

print("=" * 60)
print(" Ultimate Snippet Finder v8 - Build EXE")
print("=" * 60)
print(f"Frontend : {FRONTEND_DIR}")
print(f"Output   : {os.path.join(DIST_DIR, OUTPUT_NAME + '.exe')}")
print(f"Command  : {' '.join(cmd)}")
print("=" * 60)

# ── Run PyInstaller ──────────────────────────────────────────
result = subprocess.run(cmd, cwd=SCRIPT_DIR)

if result.returncode == 0:
    exe_path = os.path.join(DIST_DIR, f'{OUTPUT_NAME}.exe')
    if os.path.exists(exe_path):
        size_mb = os.path.getsize(exe_path) / (1024 * 1024)
        print("\n" + "=" * 60)
        print(f" ✅ BUILD SUCCESS!")
        print(f"    EXE: {exe_path}")
        print(f"    Size: {size_mb:.1f} MB")
        print("=" * 60)
        print("\nCara menjalankan:")
        print(f"   {exe_path}")
        print("\nFile DB akan tersimpan di folder yang sama dengan EXE.")
        print("\nAplikasi berjalan 100% OFFLINE & STANDALONE!")
    else:
        print("\n ❌ BUILD FAILED! File EXE tidak ditemukan.")
        sys.exit(1)
else:
    print("\n ❌ BUILD FAILED! Lihat error di atas.")
    sys.exit(1)
