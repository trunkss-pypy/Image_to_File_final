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
import tkinter as tk
from tkinter import filedialog

import eel

os.environ["OPENCV_LOG_LEVEL"] = "OFF"
os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "quiet"
warnings.filterwarnings("ignore", category=UserWarning)

try: import py7zr
except ImportError: py7zr = None
try: import rarfile
except ImportError: rarfile = None
try: import pptx
except ImportError: pptx = None

# ==========================================
# PENENTUAN LOKASI DATABASE YANG AMAN UNTUK .EXE
# ==========================================
if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
else:
    application_path = os.getcwd()

DB_DIR = os.path.join(application_path, "DB_Index")
if not os.path.exists(DB_DIR):
    os.makedirs(DB_DIR)

# Hidden Tk root for native dialogs
_tk_root = tk.Tk()
_tk_root.withdraw()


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

print("Memuat AI SIFT & OCR... (Mohon tunggu)")
sift = cv2.SIFT_create()
try: reader = easyocr.Reader(['en', 'id'], gpu=False, verbose=False)
except: reader = None

EXT_DOCS = ('.pdf', '.docx', '.doc', '.xlsx', '.xls', '.txt', '.ppt', '.pptx', '.html', '.htm', '.vbs', '.odt', '.ods', '.csv')
EXT_IMGS = ('.jpg', '.jpeg', '.png', '.bmp', '.webp', '.tif', '.tiff')
EXT_VIDS = ('.mp4', '.mkv', '.avi', '.mov', '.ts', '.webm', '.flv', '.wmv', '.m4v')
EXT_ARCS = ('.zip', '.rar', '.7z', '.tar', '.gz', '.tgz')

stop_event = threading.Event()

# ==========================================
# FUNGSI EKSTRAKSI (Teks & Visual)
# ==========================================
def extract_text_from_doc(filepath, ext):
    text = ""
    try:
        if ext == '.pdf':
            doc = fitz.open(filepath)
            for page in doc[:10]: text += page.get_text() + " "
            doc.close()
        elif ext in ('.docx', '.doc'):
            for para in docx.Document(filepath).paragraphs: text += para.text + " "
        elif ext in ('.xlsx', '.xls', '.ods'):
            for sheet in openpyxl.load_workbook(filepath, data_only=True).worksheets:
                for row in sheet.iter_rows(values_only=True): text += " ".join([str(c) for c in row if c is not None]) + " "
        elif ext in ('.ppt', '.pptx') and pptx:
            for slide in pptx.Presentation(filepath).slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"): text += shape.text + " "
        elif ext in ('.html', '.htm'):
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f: text = BeautifulSoup(f.read(), 'html.parser').get_text(separator=" ")
        elif ext in ('.txt', '.vbs', '.csv'):
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f: text = f.read(5000)
    except: pass 
    return text.strip()

def compute_visual_descriptors(filepath, ftype):
    try:
        if ftype == "image":
            img = cv2.imread(filepath, cv2.IMREAD_GRAYSCALE)
            if img is None: return None
            if img.shape[1] > 1024: img = cv2.resize(img, (1024, int(img.shape[0] * (1024/img.shape[1]))))
            kp, des = sift.detectAndCompute(img, None)
            return [des] if des is not None else None
        elif ftype == "video":
            cap = cv2.VideoCapture(filepath)
            total_frames, des_list = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), []
            for cp in [0.25, 0.5, 0.75]:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(total_frames * cp))
                ret, frame = cap.read()
                if ret:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    if gray.shape[1] > 1024: gray = cv2.resize(gray, (1024, int(gray.shape[0] * (1024/gray.shape[1]))))
                    kp, des = sift.detectAndCompute(gray, None)
                    if des is not None: des_list.append(des)
            cap.release()
            return des_list if des_list else None
    except: return None

def process_single_file(c, abs_path, current_mtime, ext, db_path_key=None):
    if db_path_key is None: db_path_key = abs_path
    ftype, ctext, dblob = "unknown", "", None
    if ext in EXT_DOCS: ftype, ctext = "document", extract_text_from_doc(abs_path, ext)
    elif ext in EXT_IMGS: 
        ftype, des = "image", compute_visual_descriptors(abs_path, "image")
        if des: dblob = pickle.dumps(des)
    elif ext in EXT_VIDS:
        ftype, des = "video", compute_visual_descriptors(abs_path, "video")
        if des: dblob = pickle.dumps(des)
        
    if ftype != "unknown":
        c.execute('''REPLACE INTO file_index (path, mtime, type, content_text, descriptors) VALUES (?, ?, ?, ?, ?)''', (db_path_key, current_mtime, ftype, ctext, dblob))
        return True
    return False

# ==========================================
# THREAD INDEXING
# ==========================================
def thread_index_normal(folder_path, force_reindex):
    global stop_event
    stop_event.clear()
    
    db_file = get_db_name(folder_path, False)
    
    if force_reindex and os.path.exists(db_file):
        try: os.remove(db_file)
        except: pass
        
    init_custom_db(db_file)
    conn = sqlite3.connect(db_file)
    c = conn.cursor()
    c.execute("SELECT path, mtime FROM file_index")
    existing = {row[0]: row[1] for row in c.fetchall()}
    
    all_files = [os.path.join(root, f) for root, _, files in os.walk(folder_path) for f in files]
    total, processed = len(all_files), 0
    
    for i, filepath in enumerate(all_files, 1):
        if stop_event.is_set(): break
            
        try: current_mtime = os.path.getmtime(filepath)
        except: continue
        abs_path, ext = os.path.abspath(filepath), os.path.splitext(filepath)[1].lower()
        if ext in EXT_ARCS: continue
        
        if abs_path in existing and existing[abs_path] == current_mtime:
            if i % 100 == 0 or i == total: eel.updateProgress(i, total)
            continue 
            
        if process_single_file(c, abs_path, current_mtime, ext): processed += 1
        if i % 5 == 0 or i == total: eel.updateProgress(i, total)
        
    conn.commit()
    conn.close()
    
    if stop_event.is_set(): eel.onIndexDone(f"Proses dihentikan. {processed} file baru disimpan.")
    else: eel.onIndexDone(f"Biasa (DB: {os.path.basename(db_file)}): {processed} file baru/berubah diupdate.")

def thread_index_archive(folder_path, force_reindex):
    global stop_event
    stop_event.clear()
    
    db_file = get_db_name(folder_path, True)
    
    if force_reindex and os.path.exists(db_file):
        try: os.remove(db_file)
        except: pass
        
    init_custom_db(db_file)
    conn = sqlite3.connect(db_file)
    c = conn.cursor()
    c.execute("SELECT path, mtime FROM file_index")
    existing = {row[0]: row[1] for row in c.fetchall()}
    
    archives = [os.path.join(root, f) for root, _, files in os.walk(folder_path) for f in files if os.path.splitext(f)[1].lower() in EXT_ARCS]
    total_arc, processed = len(archives), 0
    
    for i, arc_path in enumerate(archives, 1):
        if stop_event.is_set(): break
        
        abs_arc_path = os.path.abspath(arc_path)
        try: current_mtime = os.path.getmtime(abs_arc_path)
        except: continue
        
        if any(db_path.startswith(abs_arc_path + "::") and existing[db_path] == current_mtime for db_path in existing):
            eel.updateProgress(i, total_arc)
            continue
            
        temp_dir = tempfile.mkdtemp()
        try:
            ext = os.path.splitext(abs_arc_path)[1].lower()
            if ext == '.zip':
                with zipfile.ZipFile(abs_arc_path, 'r') as z: z.extractall(temp_dir)
            elif ext in ('.tar', '.gz', '.tgz'):
                with tarfile.open(abs_arc_path, 'r:*') as t: t.extractall(temp_dir)
            elif ext == '.7z' and py7zr:
                with py7zr.SevenZipFile(abs_arc_path, mode='r') as z: z.extractall(temp_dir)
            elif ext == '.rar' and rarfile:
                with rarfile.RarFile(abs_arc_path, mode='r') as r: r.extractall(temp_dir)
                
            for root, _, files in os.walk(temp_dir):
                if stop_event.is_set(): break
                for f in files:
                    if stop_event.is_set(): break
                    ext_in, abs_ext_path = os.path.splitext(f)[1].lower(), os.path.join(root, f)
                    if process_single_file(c, abs_ext_path, current_mtime, ext_in, f"{abs_arc_path}::{os.path.relpath(abs_ext_path, temp_dir)}"):
                        processed += 1
        except: pass
        finally: shutil.rmtree(temp_dir, ignore_errors=True)
        eel.updateProgress(i, total_arc)
        
    conn.commit()
    conn.close()
    
    if stop_event.is_set(): eel.onIndexDone(f"Proses Arsip dihentikan. {processed} file disimpan.")
    else: eel.onIndexDone(f"Kompresi (DB: {os.path.basename(db_file)}): {processed} item di dalam arsip di-index.")

# ==========================================
# THREAD PENCARIAN
# ==========================================
def thread_search_snippet(snippet_path, target_folder, search_mode):
    global stop_event
    stop_event.clear()
    
    is_arc = True if search_mode == "File Kompresi (Archive)" else False
    db_file = get_db_name(target_folder, is_archive=is_arc)
    
    if not os.path.exists(db_file) or not os.path.exists(snippet_path): 
        eel.onSearchDone(0)
        return
    
    snippet_img = cv2.imread(snippet_path, cv2.IMREAD_GRAYSCALE)
    kp1, des1 = sift.detectAndCompute(snippet_img, None)
    
    snippet_text = ""
    try:
        if reader: snippet_text = " ".join(reader.readtext(snippet_path, detail=0)).strip()
    except: pass

    FLANN_INDEX_KDTREE = 1
    flann = cv2.FlannBasedMatcher(dict(algorithm=FLANN_INDEX_KDTREE, trees=5), dict(checks=50))

    conn = sqlite3.connect(db_file)
    c = conn.cursor()
    c.execute("SELECT path, type, content_text, descriptors FROM file_index")
    rows = c.fetchall()
    conn.close()

    total = len(rows)
    found_count = 0
    
    for i, (path, ftype, content_text, desc_blob) in enumerate(rows, 1):
        if stop_event.is_set(): break
            
        score = 0.0
        if ftype == "document" and len(snippet_text) > 4 and content_text:
            score = fuzz.partial_ratio(snippet_text.lower(), content_text.lower())
        elif ftype in ("image", "video") and desc_blob is not None and des1 is not None and len(kp1) > 0:
            try:
                des_list_db = pickle.loads(desc_blob)
                best_ratio = 0.0
                for des2 in des_list_db:
                    if des2 is not None and len(des2) >= 2:
                        matches = flann.knnMatch(des1, des2, k=2)
                        good = [m for m, n in [x for x in matches if len(x)==2] if m.distance < 0.7 * n.distance]
                        ratio = (len(good) / len(kp1)) * 100
                        if ratio > best_ratio: best_ratio = ratio
                score = best_ratio
            except: pass 
            
        if score > 15.0:  
            display_name = os.path.basename(path)
            if "::" in path: display_name = f"[{os.path.basename(path.split('::')[0])}] {os.path.basename(path.split('::')[1])}"
            result_item = [display_name, path, f"{round(score, 1)}%", ftype]
            eel.onMatchFound(result_item)
            found_count += 1
            
        if i % 10 == 0 or i == total:
            eel.updateProgress(i, total)

    if stop_event.is_set(): eel.updateStatus("Pencarian dihentikan.")
    eel.onSearchDone(found_count)

# ==========================================
# PREVIEW IMAGE (returns base64 PNG)
# ==========================================
@eel.expose
def get_preview_image(filepath, ftype):
    """Return base64-encoded PNG preview image."""
    if "::" in filepath:
        img = np.zeros((350, 350, 3), dtype=np.uint8)
        cv2.putText(img, "Preview Tdk Tersedia", (50, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2)
        cv2.putText(img, "(File dlm Kompresi)", (70, 210), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200,200,200), 1)
        _, buffer = cv2.imencode(".png", img)
        return base64.b64encode(buffer).decode('utf-8')
    try:
        if ftype == "image": 
            img = cv2.imread(filepath)
        elif ftype == "video":
            cap = cv2.VideoCapture(filepath)
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) * 0.3))
            ret, img = cap.read()
            cap.release()
            if not ret: return None
        elif ftype == "document" and filepath.lower().endswith('.pdf'):
            doc = fitz.open(filepath)
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(0.5, 0.5))
            doc.close()
            return base64.b64encode(pix.tobytes("png")).decode('utf-8')
        else: 
            return None
        h, w = img.shape[:2]
        new_w, new_h = 350, int(h * (350 / w))
        _, buffer = cv2.imencode(".png", cv2.resize(img, (new_w, new_h)))
        return base64.b64encode(buffer).decode('utf-8')
    except: 
        return None

# ==========================================
# EEL-EXPOSED FUNCTIONS
# ==========================================

@eel.expose
def browse_folder():
    """Open native folder picker dialog."""
    folder = filedialog.askdirectory(title="Pilih Folder Target")
    return folder if folder else None

@eel.expose
def browse_snippet():
    """Open native file picker dialog for snippet image."""
    file_path = filedialog.askopenfilename(
        title="Pilih Snippet Gambar",
        filetypes=(("Images", "*.png;*.jpg;*.jpeg"), ("All Files", "*.*"))
    )
    return file_path if file_path else None

@eel.expose
def start_indexing(folder_path, force_reindex, mode):
    """Start indexing in a background thread. mode: 'File Biasa (Normal)' or 'File Kompresi (Archive)'"""
    if mode == "File Biasa (Normal)":
        threading.Thread(target=thread_index_normal, args=(folder_path, force_reindex), daemon=True).start()
    else:
        threading.Thread(target=thread_index_archive, args=(folder_path, force_reindex), daemon=True).start()

@eel.expose
def stop_process():
    """Signal the stop event to halt background processing."""
    stop_event.set()

@eel.expose
def start_searching(snippet_path, target_folder, search_mode):
    """Start search in a background thread."""
    threading.Thread(target=thread_search_snippet, args=(snippet_path, target_folder, search_mode), daemon=True).start()

@eel.expose
def open_file_location(file_path):
    """Open file location in Windows Explorer."""
    if "::" in file_path:
        file_path = file_path.split("::")[0]
    try:
        if os.path.exists(file_path):
            subprocess.Popen(f'explorer /select,"{os.path.normpath(file_path)}"')
            return True
    except:
        pass
    return False

