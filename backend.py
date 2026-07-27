"""
backend.py — Ultimate Snippet Finder Backend
Clean version (replaces old img2file.py)

All Eel-exposed functions and core logic.
Uses Windows native dialogs (via ctypes) instead of tkinter
to avoid thread-safety issues with Eel's background calls.
"""

import os
import sys
import sqlite3
import subprocess
import cv2
import easyocr
import fitz
import docx
import openpyxl
from bs4 import BeautifulSoup
from thefuzz import fuzz
import threading
import warnings
import numpy as np
import pickle
import tempfile
import shutil
import zipfile
import tarfile
import re
import base64
import io
import ctypes
from ctypes import wintypes

import eel

os.environ["OPENCV_LOG_LEVEL"] = "OFF"
os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "quiet"
warnings.filterwarnings("ignore", category=UserWarning)

try:
except ImportError:
    py7zr = None
try:
    import rarfile
except ImportError:
    rarfile = None
try:
    import pptx
except ImportError:
    pptx = None

# ── Path determination: normal run vs PyInstaller bundle ──
if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
    # For PyInstaller, DB sits next to the .exe
else:
    application_path = os.path.dirname(os.path.abspath(__file__))

DB_DIR = os.path.join(application_path, "DB_Index")
os.makedirs(DB_DIR, exist_ok=True)

# ── Global tkinter root (hidden) for native file dialogs ──
# Created at import time (main thread) BEFORE Eel starts its event loop.
_tk_root = tk.Tk()
_tk_root.withdraw()
_tk_root.update()  # Ensure it's fully initialized


# ── Database helpers ─────────────────────────────────────────

def get_db_name(folder_path, is_archive=False):
    folder_name = os.path.basename(os.path.normpath(folder_path))
    folder_name = re.sub(r'[\\/*?:"<>| ]', '_', folder_name)
    prefix = "archive_" if is_archive else "index_"
    return os.path.join(DB_DIR, f"{prefix}{folder_name}.db")


def init_custom_db(db_file):
    conn = sqlite3.connect(db_file)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS file_index (
                 path TEXT PRIMARY KEY, mtime REAL, type TEXT,
                 content_text TEXT, descriptors BLOB)''')
    conn.commit()
    conn.close()


# ── Global AI models (loaded once at import) ────────────────

print("Memuat AI SIFT & OCR... (Mohon tunggu)")
sift = cv2.SIFT_create()
try:
    reader = easyocr.Reader(['en', 'id'], gpu=False, verbose=False)
except Exception:
    reader = None

# ── File type constants ─────────────────────────────────────

EXT_DOCS = ('.pdf', '.docx', '.doc', '.xlsx', '.xls', '.txt', '.ppt', '.pptx',
            '.html', '.htm', '.vbs', '.odt', '.ods', '.csv')
EXT_IMGS = ('.jpg', '.jpeg', '.png', '.bmp', '.webp', '.tif', '.tiff')
EXT_VIDS = ('.mp4', '.mkv', '.avi', '.mov', '.ts', '.webm', '.flv', '.wmv', '.m4v')
EXT_ARCS = ('.zip', '.rar', '.7z', '.tar', '.gz', '.tgz')

# ── Stop event for background threads ───────────────────────

stop_event = threading.Event()

# ── FLANN matcher (created once) ────────────────────────────


def _create_flann_matcher():
    """Create FLANN matcher with safe default parameters."""
    FLANN_INDEX_KDTREE = 1
    index_params = dict(algorithm=FLANN_INDEX_KDTREE, trees=5)
    search_params = dict(checks=50)
    try:
        return cv2.FlannBasedMatcher(index_params, search_params)
    except cv2.error:
        # Fallback: use brute-force matcher if FLANN fails
        return cv2.BFMatcher(cv2.NORM_L2, crossCheck=False)


flann = _create_flann_matcher()

# ============================================================
# CONTENT EXTRACTION
# ============================================================


def extract_text_from_doc(filepath, ext):
    """Extract text from documents (PDF, DOCX, XLSX, HTML, TXT, etc.)."""
    text = ""
    try:
        if ext == '.pdf':
            doc = fitz.open(filepath)
            for page in doc[:10]:
                text += page.get_text() + " "
            doc.close()
        elif ext in ('.docx', '.doc'):
            for para in docx.Document(filepath).paragraphs:
                text += para.text + " "
        elif ext in ('.xlsx', '.xls', '.ods'):
            wb = openpyxl.load_workbook(filepath, data_only=True)
            for sheet in wb.worksheets:
                for row in sheet.iter_rows(values_only=True):
                    text += " ".join([str(c) for c in row if c is not None]) + " "
            wb.close()
        elif ext in ('.ppt', '.pptx') and pptx:
            for slide in pptx.Presentation(filepath).slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        text += shape.text + " "
        elif ext in ('.html', '.htm'):
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                text = BeautifulSoup(f.read(), 'html.parser').get_text(separator=" ")
        elif ext in ('.txt', '.vbs', '.csv'):
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read(5000)
    except Exception:
        pass
    return text.strip()


def compute_visual_descriptors(filepath, ftype):
    """Compute SIFT descriptors for an image or a video."""
    try:
        if ftype == "image":
            img = cv2.imread(filepath, cv2.IMREAD_GRAYSCALE)
            if img is None:
                return None
            if img.shape[1] > 1024:
                scale = 1024 / img.shape[1]
                img = cv2.resize(img, (1024, int(img.shape[0] * scale)))
            kp, des = sift.detectAndCompute(img, None)
            return [des] if des is not None else None

        elif ftype == "video":
            cap = cv2.VideoCapture(filepath)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            des_list = []
            for cp in [0.25, 0.5, 0.75]:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(total_frames * cp))
                ret, frame = cap.read()
                if ret:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    if gray.shape[1] > 1024:
                        scale = 1024 / gray.shape[1]
                        gray = cv2.resize(gray, (1024, int(gray.shape[0] * scale)))
                    kp, des = sift.detectAndCompute(gray, None)
                    if des is not None:
                        des_list.append(des)
            cap.release()
            return des_list if des_list else None
    except Exception:
        return None
    return None


def process_single_file(c, abs_path, current_mtime, ext, db_path_key=None):
    """Index a single file into the database."""
    if db_path_key is None:
        db_path_key = abs_path

    ftype = "unknown"
    ctext = ""
    dblob = None

    if ext in EXT_DOCS:
        ftype = "document"
        ctext = extract_text_from_doc(abs_path, ext)
    elif ext in EXT_IMGS:
        ftype = "image"
        des = compute_visual_descriptors(abs_path, "image")
        if des:
            dblob = pickle.dumps(des)
    elif ext in EXT_VIDS:
        ftype = "video"
        des = compute_visual_descriptors(abs_path, "video")
        if des:
            dblob = pickle.dumps(des)

    if ftype != "unknown":
        c.execute(
            '''REPLACE INTO file_index (path, mtime, type, content_text, descriptors)
               VALUES (?, ?, ?, ?, ?)''',
            (db_path_key, current_mtime, ftype, ctext, dblob)
        )
        return True
    return False


# ============================================================
# THREAD: INDEXING
# ============================================================


def thread_index_normal(folder_path, force_reindex):
    """Index normal files (documents, images, videos) in background."""
    global stop_event
    stop_event.clear()

    db_file = get_db_name(folder_path, is_archive=False)

    if force_reindex and os.path.exists(db_file):
        try:
            os.remove(db_file)
        except Exception:
            pass

    init_custom_db(db_file)
    conn = sqlite3.connect(db_file)
    c = conn.cursor()

    c.execute("SELECT path, mtime FROM file_index")
    existing = {row[0]: row[1] for row in c.fetchall()}

    all_files = []
    for root, _, files in os.walk(folder_path):
        for f in files:
            all_files.append(os.path.join(root, f))

    total = len(all_files)
    processed = 0

    for i, filepath in enumerate(all_files, 1):
        if stop_event.is_set():
            break

        try:
            current_mtime = os.path.getmtime(filepath)
        except Exception:
            continue

        abs_path = os.path.abspath(filepath)
        ext = os.path.splitext(filepath)[1].lower()

        # Skip archives — handled by separate thread
        if ext in EXT_ARCS:
            continue

        # Skip if file is already indexed and unchanged
        if abs_path in existing and existing[abs_path] == current_mtime:
            if i % 100 == 0 or i == total:
                eel.updateProgress(i, total)
            continue

        if process_single_file(c, abs_path, current_mtime, ext):
            processed += 1

        if i % 5 == 0 or i == total:
            eel.updateProgress(i, total)

    conn.commit()
    conn.close()

    if stop_event.is_set():
        eel.onIndexDone(
            f"Proses dihentikan. {processed} file baru disimpan."
        )
    else:
        eel.onIndexDone(
            f"Biasa (DB: {os.path.basename(db_file)}): "
            f"{processed} file baru/berubah diupdate."
        )


def thread_index_archive(folder_path, force_reindex):
    """Index contents of compressed files (ZIP, RAR, 7z, TAR) in background."""
    global stop_event
    stop_event.clear()

    db_file = get_db_name(folder_path, is_archive=True)

    if force_reindex and os.path.exists(db_file):
        try:
            os.remove(db_file)
        except Exception:
            pass

    init_custom_db(db_file)
    conn = sqlite3.connect(db_file)
    c = conn.cursor()

    c.execute("SELECT path, mtime FROM file_index")
    existing = {row[0]: row[1] for row in c.fetchall()}

    archives = []
    for root, _, files in os.walk(folder_path):
        for f in files:
            if os.path.splitext(f)[1].lower() in EXT_ARCS:
                archives.append(os.path.join(root, f))

    total_arc = len(archives)
    processed = 0

    for i, arc_path in enumerate(archives, 1):
        if stop_event.is_set():
            break

        abs_arc_path = os.path.abspath(arc_path)
        try:
            current_mtime = os.path.getmtime(abs_arc_path)
        except Exception:
            continue

        # Skip if all entries already indexed with same mtime
        skip = False
        for db_path in existing:
            if db_path.startswith(abs_arc_path + "::") and existing[db_path] == current_mtime:
                skip = True
                break
        if skip:
            eel.updateProgress(i, total_arc)
            continue

        temp_dir = tempfile.mkdtemp()
        try:
            ext = os.path.splitext(abs_arc_path)[1].lower()
            if ext == '.zip':
                with zipfile.ZipFile(abs_arc_path, 'r') as z:
                    z.extractall(temp_dir)
            elif ext in ('.tar', '.gz', '.tgz'):
                with tarfile.open(abs_arc_path, 'r:*') as t:
                    t.extractall(temp_dir)
            elif ext == '.7z' and py7zr:
                with py7zr.SevenZipFile(abs_arc_path, mode='r') as z:
                    z.extractall(temp_dir)
            elif ext == '.rar' and rarfile:
                with rarfile.RarFile(abs_arc_path, mode='r') as r:
                    r.extractall(temp_dir)
            else:
                # Unsupported archive type
                eel.updateProgress(i, total_arc)
                shutil.rmtree(temp_dir, ignore_errors=True)
                continue

            for root, _, files in os.walk(temp_dir):
                if stop_event.is_set():
                    break
                for f in files:
                    if stop_event.is_set():
                        break
                    ext_in = os.path.splitext(f)[1].lower()
                    abs_ext_path = os.path.join(root, f)
                    db_key = f"{abs_arc_path}::{os.path.relpath(abs_ext_path, temp_dir)}"
                    if process_single_file(c, abs_ext_path, current_mtime, ext_in, db_key):
                        processed += 1
        except Exception:
            pass
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

        eel.updateProgress(i, total_arc)

    conn.commit()
    conn.close()

    if stop_event.is_set():
        eel.onIndexDone(f"Proses Arsip dihentikan. {processed} file disimpan.")
    else:
        eel.onIndexDone(
            f"Kompresi (DB: {os.path.basename(db_file)}): "
            f"{processed} item di dalam arsip di-index."
        )


# ============================================================
# THREAD: SEARCH
# ============================================================


def thread_search_snippet(snippet_path, target_folder, search_mode):
    """Search for matching files using snippet image (SIFT + OCR)."""
    global stop_event
    stop_event.clear()

    is_arc = (search_mode == "File Kompresi (Archive)")
    db_file = get_db_name(target_folder, is_archive=is_arc)

    if not os.path.exists(db_file):
        eel.onSearchDone(0)
        return
    if not os.path.exists(snippet_path):
        eel.onSearchDone(0)
        return

    # ── Load snippet image and compute descriptors ──
    snippet_img = cv2.imread(snippet_path, cv2.IMREAD_GRAYSCALE)
    if snippet_img is None:
        # Invalid or unreadable image
        eel.showAlert("Error", "Gambar snippet tidak dapat dibaca. Gunakan format JPG/PNG yang valid.")
        eel.onSearchDone(0)
        return

    kp1, des1 = sift.detectAndCompute(snippet_img, None)
    if des1 is None or len(kp1) == 0:
        eel.showAlert("Info", "Gambar snippet tidak memiliki fitur yang cukup untuk pencocokan SIFT.")
        eel.onSearchDone(0)
        return

    # ── OCR on snippet image ──
    snippet_text = ""
    try:
        if reader:
            snippet_text = " ".join(reader.readtext(snippet_path, detail=0)).strip()
    except Exception:
        pass

    conn = sqlite3.connect(db_file)
    c = conn.cursor()
    c.execute("SELECT path, type, content_text, descriptors FROM file_index")
    rows = c.fetchall()
    conn.close()

    total = len(rows)
    found_count = 0

    for i, (path, ftype, content_text, desc_blob) in enumerate(rows, 1):
        if stop_event.is_set():
            break

        score = 0.0

        if ftype == "document" and len(snippet_text) > 4 and content_text:
            # Fuzzy text matching
            score = fuzz.partial_ratio(snippet_text.lower(), content_text.lower())

        elif ftype in ("image", "video") and desc_blob is not None and des1 is not None:
            # SIFT feature matching
            try:
                des_list_db = pickle.loads(desc_blob)
                best_ratio = 0.0
                for des2 in des_list_db:
                    if des2 is not None and len(des2) >= 2:
                        try:
                            matches = flann.knnMatch(des1, des2, k=2)
                            good = []
                            for pair in matches:
                                if len(pair) == 2:
                                    m, n = pair
                                    if m.distance < 0.7 * n.distance:
                                        good.append(m)
                            ratio = (len(good) / len(kp1)) * 100
                            if ratio > best_ratio:
                                best_ratio = ratio
                        except cv2.error:
                            # FLANN may fail on small descriptor sets — skip
                            continue
                score = best_ratio
            except Exception:
                pass

        if score > 15.0:
            display_name = os.path.basename(path)
            if "::" in path:
                archive_name = os.path.basename(path.split("::")[0])
                inner_name = os.path.basename(path.split("::")[1])
                display_name = f"[{archive_name}] {inner_name}"

            result_item = [display_name, path, f"{round(score, 1)}%", ftype]
            eel.onMatchFound(result_item)
            found_count += 1

        if i % 10 == 0 or i == total:
            eel.updateProgress(i, total)

    if stop_event.is_set():
        eel.updateStatus("Pencarian dihentikan.")
    eel.onSearchDone(found_count)


# ============================================================
# PREVIEW IMAGE (returns base64 PNG)
# ============================================================


@eel.expose
def get_preview_image(filepath, ftype):
    """
    Return a base64-encoded PNG preview of the given file.
    For archive entries (path containing '::'), shows a placeholder.
    """
    if "::" in filepath:
        # File inside an archive — show placeholder
        img = np.zeros((350, 350, 3), dtype=np.uint8)
        cv2.putText(
            img, "Preview Tdk Tersedia",
            (50, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2
        )
        cv2.putText(
            img, "(File dlm Kompresi)",
            (70, 210), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1
        )
        _, buffer = cv2.imencode(".png", img)
        return base64.b64encode(buffer).decode('utf-8')

    try:
        if ftype == "image":
            img = cv2.imread(filepath)
            if img is None:
                return None

        elif ftype == "video":
            cap = cv2.VideoCapture(filepath)
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * 0.3))
            ret, img = cap.read()
            cap.release()
            if not ret or img is None:
                return None

        elif ftype == "document" and filepath.lower().endswith('.pdf'):
            doc = fitz.open(filepath)
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(0.5, 0.5))
            doc.close()
            return base64.b64encode(pix.tobytes("png")).decode('utf-8')

        else:
            return None

        # Resize image preview to fit
        h, w = img.shape[:2]
        new_w = 350
        new_h = int(h * (350 / w))
        resized = cv2.resize(img, (new_w, new_h))
        _, buffer = cv2.imencode(".png", resized)
        return base64.b64encode(buffer).decode('utf-8')

    except Exception:
        return None


# ============================================================
# EEL-EXPOSED FUNCTIONS
# ============================================================


@eel.expose
def browse_folder():
    """Open native folder picker dialog."""
    try:
        # Ensure tkinter root is ready
        _tk_root.update()
        folder = filedialog.askdirectory(
            title="Pilih Folder Target",
            mustexist=True
        )
        return folder if folder else None
    except Exception as e:
        print(f"browse_folder error: {e}")
        try:
            eel.showAlert("Error", f"Gagal membuka dialog folder: {e}")
        except Exception:
            pass
        return None


@eel.expose
def browse_snippet():
    """Open native file picker dialog for snippet image."""
    try:
        # Ensure tkinter root is ready
        _tk_root.update()
        file_path = filedialog.askopenfilename(
            title="Pilih Snippet Gambar",
            filetypes=(
                ("Images", "*.png;*.jpg;*.jpeg;*.bmp;*.webp"),
                ("All Files", "*.*")
            )
        )
        return file_path if file_path else None
    except Exception as e:
        print(f"browse_snippet error: {e}")
        try:
            eel.showAlert("Error", f"Gagal membuka dialog file: {e}")
        except Exception:
            pass
        return None


@eel.expose
def start_indexing(folder_path, force_reindex, mode):
    """
    Start indexing in a background thread.
    mode: 'File Biasa (Normal)' or 'File Kompresi (Archive)'
    """
    if mode == "File Biasa (Normal)":
        threading.Thread(
            target=thread_index_normal,
            args=(folder_path, force_reindex),
            daemon=True
        ).start()
    else:
        threading.Thread(
            target=thread_index_archive,
            args=(folder_path, force_reindex),
            daemon=True
        ).start()


@eel.expose
def stop_process():
    """Signal the stop event to halt background processing."""
    stop_event.set()


@eel.expose
def start_searching(snippet_path, target_folder, search_mode):
    """Start search in a background thread."""
    threading.Thread(
        target=thread_search_snippet,
        args=(snippet_path, target_folder, search_mode),
        daemon=True
    ).start()


@eel.expose
def open_file_location(file_path):
    """Open file location in Windows Explorer."""
    if "::" in file_path:
        # For archive entries, select the archive itself
        file_path = file_path.split("::")[0]
    try:
        if os.path.exists(file_path):
            subprocess.Popen(
                f'explorer /select,"{os.path.normpath(file_path)}"'
            )
            return True
    except Exception:
        pass
    return False

