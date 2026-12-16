@echo off
setlocal
title LokerDesk
pushd "%~dp0.."
python -c "from PySide6 import QtWidgets, QtSvg; from PySide6.QtGui import QStyleHints; assert hasattr(QStyleHints, 'setColorScheme'); import pypdf, requests, bs4, lxml, openpyxl, curl_cffi" >nul 2>&1
if errorlevel 1 (
    echo Menyiapkan LokerDesk...
    python -m pip install -r legacy\requirements-desktop.txt
    if errorlevel 1 goto :failed
)
python legacy\desktop.py
if errorlevel 1 goto :failed
popd
exit /b 0
:failed
echo Gagal menjalankan LokerDesk. Periksa instalasi Python dan dependensi.
popd
pause
exit /b 1
