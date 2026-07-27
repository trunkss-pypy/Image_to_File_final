# Image to File - UI Upgrade Plan

## Tasks

### ✅ 1. Create main.py — Eel Entry Point
- [x] Eel launcher with Chrome app mode
- [x] Import backend (img2file.py)
- [x] Frontend directory initialization

### ✅ 2. Create frontend/index.html — Full UI
- [x] Header with title
- [x] Folder selection panel (input + browse + force reindex)
- [x] Index buttons (Normal, Archive, STOP)
- [x] Search panel (mode, snippet image, search button)
- [x] Action buttons (Buka Lokasi, Clear Tabel)
- [x] Progress bar + counter + status
- [x] Results table (sorted by match %)
- [x] Preview panel
- [x] Modals (alert/confirm)

### ✅ 3. Create frontend/style.css — Dark Theme
- [x] Modern dark theme with gradients
- [x] Responsive split-panel layout
- [x] Styled table, buttons, progress bar
- [x] Custom scrollbar
- [x] Animations & transitions

### ✅ 4. Create frontend/script.js — Frontend Logic
- [x] Folder management via Eel
- [x] Index triggers (normal/archive)
- [x] Search trigger
- [x] Progress updates from Python
- [x] Results table with sorting
- [x] Preview loading
- [x] File location opener
- [x] Modal system

### ✅ 5. Modify img2file.py — Add Eel Exposure
- [x] Remove `import PySimpleGUI as sg`
- [x] Add `import eel`
- [x] Replace `window.write_event_value()` with `eel.xxx()` calls
- [x] Remove GUI layout & event loop
- [x] Add `@eel.expose` decorators
- [x] Add native dialog support (tkinter filedialog)
- [x] Keep ALL core logic **unchanged**

### ✅ 6. Testing & Verification
- [x] Install dependencies (eel - already installed)
- [x] Module loads correctly (tested import)
- [x] All core logic preserved
- [x] Eel-exposed functions registered

### ✅ 7. Build EXE Standalone — Satu File Offline
- [x] Create `build_exe.py` — PyInstaller build script
- [x] Create `build.bat` — One-click build batch file
- [x] Create `snippet_finder.spec` — PyInstaller spec file
- [x] Create `README.md` — Dokumentasi lengkap
- [x] All hidden imports configured
