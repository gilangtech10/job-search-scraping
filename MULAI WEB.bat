@echo off
setlocal
title LokerDesk Web
pushd "%~dp0"

rem Pasang dependensi backend web bila belum ada
python -c "import fastapi, uvicorn, multipart, requests, bs4, curl_cffi, pypdf, reportlab" >nul 2>&1
if errorlevel 1 (
    echo Dependensi belum terpasang, menginstall...
    python -m pip install -r requirements-web.txt
    if errorlevel 1 (
        echo Gagal menginstall dependensi.
        popd
        pause
        exit /b 2
    )
)

if not exist "web\dist\index.html" (
    echo Tampilan web belum dibuild. Jalankan: cd web ^&^& npm install ^&^& npm run build
    popd
    pause
    exit /b 3
)

echo Membuka LokerDesk Web di http://127.0.0.1:8765/ . Tutup jendela ini untuk berhenti.
python server.py
set "server_exit=%errorlevel%"
popd
exit /b %server_exit%
