@echo off
REM ============================================
REM Build Ultimate Snippet Finder v8 - Standalone EXE
REM ============================================
echo.
echo ============================================
echo   Ultimate Snippet Finder v8 - Build EXE
echo ============================================
echo.

REM Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python tidak ditemukan! Install Python 3.8+.
    pause
    exit /b 1
)

REM Install PyInstaller
echo [1/3] Menginstall PyInstaller...
pip install pyinstaller

REM Install all required dependencies
echo [1b/3] Memastikan semua dependensi terinstall...
pip install eel opencv-python easyocr PyMuPDF python-docx openpyxl beautifulsoup4 thefuzz lxml py7zr rarfile python-pptx numpy pillow

REM Build EXE
echo [2/3] Membangun EXE...
python build_exe.py

REM Check result
if exist "dist\SnippetFinder.exe" (
    echo.
    echo ============================================
    echo   ✅ BUILD SUCCESS!
    echo.
    echo   File: %~dp0dist\SnippetFinder.exe
    echo ============================================
) else (
    echo.
    echo   ❌ BUILD FAILED! Cek error di atas.
)

pause
