"""Folder uji lokal dengan izin yang diwariskan dari folder proyek."""
from contextlib import contextmanager
from pathlib import Path
from shutil import rmtree
from uuid import uuid4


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
