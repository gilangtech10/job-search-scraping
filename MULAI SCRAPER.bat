@echo off
setlocal
title Multi-Portal Jobs Scraper
pushd "%~dp0"

rem Cek dependencies, install otomatis jika belum ada
python -c "import requests, bs4, lxml, openpyxl, curl_cffi" >nul 2>&1
if errorlevel 1 (
    echo Dependencies belum terpasang, menginstall...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Gagal menginstall dependencies.
        popd
        pause
        exit /b 2
    )
    echo.
)

python scraper.py
set "scraper_exit=%errorlevel%"

echo.
popd
pause
exit /b %scraper_exit%
