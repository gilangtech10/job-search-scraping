@echo off
setlocal
title LokerDesk Web
pushd "%~dp0"

rem Pasang dependensi backend bila belum ada
python -c "import fastapi, uvicorn, multipart, requests, bs4, curl_cffi, pypdf, reportlab, openpyxl" >nul 2>&1
if errorlevel 1 (
    echo Dependensi Python belum terpasang, menginstall...
    python -m pip install -r requirements-web.txt
    if errorlevel 1 (
        echo Gagal menginstall dependensi Python.
        goto :fail
    )
)

rem Build tampilan web bila belum ada
if not exist "web\dist\index.html" (
    where npm >nul 2>&1
    if errorlevel 1 (
        echo Tampilan web belum dibuild dan Node.js tidak ditemukan.
        echo Pasang Node.js dari https://nodejs.org lalu jalankan skrip ini lagi.
        goto :fail
    )
    echo Membuild tampilan web, hanya sekali...
    pushd web
    if not exist "node_modules" call npm install
    if errorlevel 1 ( popd & echo Gagal menjalankan npm install. & goto :fail )
    call npm run build
    if errorlevel 1 ( popd & echo Gagal membuild tampilan web. & goto :fail )
    popd
)

echo Membuka LokerDesk Web di http://127.0.0.1:8765/ . Tutup jendela ini untuk berhenti.
python server.py
set "server_exit=%errorlevel%"
popd
exit /b %server_exit%

:fail
popd
pause
exit /b 2
