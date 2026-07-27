"""
Ultimate Snippet Finder - Main Entry Point
Eel-based desktop application with HTML/CSS/JS frontend.

Run directly:
    python main.py
"""

import eel
import sys
import os

# ── Determine paths: normal run vs PyInstaller bundle ─────────────
if getattr(sys, 'frozen', False):
    SCRIPT_DIR = sys._MEIPASS
else:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

FRONTEND_DIR = os.path.join(SCRIPT_DIR, 'frontend')
sys.path.insert(0, SCRIPT_DIR)

# Tell Eel where the frontend files live
eel.init(FRONTEND_DIR, allowed_extensions=['.html', '.css', '.js', '.png', '.jpg', '.ico'])

# Import backend module – this triggers @eel.expose registration
import img2file  # noqa: F401


def main():
    # Ensure DB_Index directory exists
    db_dir = os.path.join(SCRIPT_DIR, 'DB_Index')
    os.makedirs(db_dir, exist_ok=True)

    try:
        # Start Eel with Chrome app mode (standalone window)
        eel.start('index.html',
                  size=(1300, 760),
                  position=(100, 50),
                  port=0,
                  mode='chrome-app',
                  host='localhost',
                  cmdline_args=['--disable-http-cache', '--no-sandbox',
                                '--disable-gpu', '--disable-software-rasterizer'])
    except Exception as e:
        print(f"Chrome app mode failed: {e}")
        print("Falling back to default browser...")
        # Fallback: use system default browser
        eel.start('index.html',
                  size=(1300, 760),
                  port=0,
                  mode='default',
                  host='localhost')


if __name__ == '__main__':
    main()

