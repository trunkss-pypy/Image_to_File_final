# 🔍 Ultimate Snippet Finder v8 — Final Standalone

**SIFT + OCR + Multi-Format Indexing**  
Cari file di folder dan arsip (ZIP/RAR/7z/TAR) menggunakan gambar snippet atau teks OCR.

---

## 📋 Fitur

- **Indexing File Biasa** — PDF, DOCX, XLSX, PPTX, TXT, HTML, gambar (JPG/PNG/BMP), video (MP4/MKV/AVI)
- **Indexing File Kompresi** — ZIP, RAR, 7z, TAR, GZ — isi arsip dibaca & di-index
- **Pencarian Visual (SIFT)** — Cocokkan gambar snippet dengan database SIFT descriptor
- **Pencarian OCR** — Ekstrak teks dari gambar snippet, cocokkan dengan teks dokumen
- **Pencarian Fuzzy** — Partial ratio matching via `thefuzz`
- **Preview** — Lihat preview gambar, video (frame), dan PDF
- **Multi-thread** — Proses indexing & searching berjalan di background thread
- **Stop Aman** — Hentikan proses kapan saja tanpa korupsi DB

---

## 🚀 Cara Menjalankan (Mode Development)

```bash
# 1. Install dependencies
pip install eel opencv-python easyocr PyMuPDF python-docx openpyxl beautifulsoup4 thefuzz lxml py7zr rarfile python-pptx numpy pillow

# 2. Jalankan
python main.py
```

Aplikasi akan terbuka di Chrome app mode (fallback ke browser default).

---

## 📦 Build EXE Standalone (100% Offline)

### Metode 1: Satu Klik (build.bat)

Klik dua kali `build.bat` — akan menginstall semua dependensi dan build otomatis.

### Metode 2: Python Script

```bash
pip install pyinstaller
python build_exe.py
```

### Metode 3: PyInstaller langsung

```bash
pip install pyinstaller
pyinstaller snippet_finder.spec --clean --noconfirm
```

### Hasil Build

```
Image_to_File_final/dist/SnippetFinder.exe   ← SATU FILE EXE (~200-300MB)
```

File EXE bisa di-copy ke komputer lain dan **langsung jalan tanpa install Python atau library apapun**.

---

## 🧠 Teknologi

| Komponen | Library |
|----------|---------|
| Frontend | HTML + CSS + JS (Eel) |
| Backend | Python (Eel) |
| Computer Vision | OpenCV (SIFT) |
| OCR | EasyOCR |
| PDF | PyMuPDF (fitz) |
| Dokumen | python-docx, openpyxl, python-pptx |
| Fuzzy Match | thefuzz |
| Archives | py7zr, rarfile, zipfile, tarfile |
| Image Hash | Pillow |
| Build | PyInstaller |

---

> **Catatan**: EasyOCR dan SIFT cukup berat (~200MB tambahan di EXE).  
> Pastikan RAM tersedia minimal 4GB untuk performa optimal.
