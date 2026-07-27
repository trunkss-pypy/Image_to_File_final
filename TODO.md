# Image to File - Code Review & Fix Plan

## Progress Tracking

### ✅ 1. Create `backend.py` — Clean backend (fix tkinter + browse + old code)
### ✅ 2. Edit `main.py` — Change import from `img2file` to `backend`
### ✅ 3. Delete `img2file.py` — Remove old/unfixed script
### ✅ 4. Verify `build_exe.py` — No changes needed (imports `main.py` which now uses `backend`)
### 🔲 5. Test: run `python main.py` and verify:
   - [ ] Browse folder button works
   - [ ] Browse snippet button works
   - [ ] Index normal files works
   - [ ] Search with snippet works

