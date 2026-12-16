"""Folder uji lokal dengan izin yang diwariskan dari folder proyek."""
import os
from contextlib import contextmanager
from pathlib import Path
from shutil import rmtree
from uuid import uuid4
import sys

# Uji GUI desktop lama tetap berjalan terhadap legacy/; modul inti di root diutamakan.
sys.path.append(str(Path(__file__).resolve().parent.parent / "legacy"))

# Platform offscreen Qt tidak membaca font sistem; tanpa font, PDF tidak berisi teks.
_fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
if _fonts.is_dir():
    os.environ.setdefault("QT_QPA_FONTDIR", str(_fonts))


@contextmanager
def scratch_directory():
    # TemporaryDirectory memakai mode 0700 yang dapat menolak akses proses
    # pengujian pada Windows dengan akun eksekusi terpisah.
    path = Path.cwd() / f".test-{uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        rmtree(path)
