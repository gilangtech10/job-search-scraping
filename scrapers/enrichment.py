"""Pengambilan detail per lowongan, tanpa mengulangi halaman pencarian."""
import re
from concurrent.futures import CancelledError
from contextlib import ExitStack, closing
from urllib.parse import urlsplit

from . import dealls, glints, indeed, jobstreet, linkedin, loker
import debuglog
from .common import Pacer, make_session, pause, portal_context
from .details import merge_detail

MODULES = {"linkedin": linkedin, "jobstreet": jobstreet, "glints": glints,
           "indeed": indeed, "loker": loker, "dealls": dealls}
URL_SOURCES = {"loker": {"loker.id", "www.loker.id"}, "dealls": {"dealls.com", "www.dealls.com"}}
# Kolom isi lowongan. Detail baru dianggap berhasil bila salah satunya terisi.
CONTENT_FIELDS = ("description", "qualifications", "responsibilities")


def has_content(data):
    return any(str(data.get(k) or "").strip() for k in CONTENT_FIELDS)


def target(job):
    """Validasi tujuan termasuk saat pengguna membuka hasil JSON eksternal."""
    source = str(job.get("source") or "")
    if source not in MODULES:
        return ""
    if source in URL_SOURCES:
        url = str(job.get("url") or "")
        try:
            parts = urlsplit(url)
        except ValueError:
            return ""
        if parts.scheme != "https" or parts.netloc.lower() not in URL_SOURCES[source]:
            return ""
        if "\\" in url or any(ord(c) < 32 for c in url):
            return ""
        if source == "dealls" and not re.fullmatch(r"/loker/[^/]+/?", parts.path):
            return ""
        if source == "loker" and not parts.path.endswith(".html"):
            return ""
        return f"https://{parts.netloc}{parts.path}"
    jid = str(job.get("job_id") or "")
    pattern = r"[0-9]+" if source in ("linkedin", "jobstreet") else r"[A-Za-z0-9_-]+"
    return jid if re.fullmatch(pattern, jid) else ""


def detail_state(job):
    if job.get("_detail") in ("Diambil", "Gagal"):
        return job["_detail"]
    source = job.get("source")
    if source == "kalibrr" or (source == "dealls" and job.get("description")):
        return "Tersedia" if has_content(job) else "Tidak tersedia"
    if not target(job):
        return "Tersedia" if has_content(job) else "Tidak tersedia"
    return "Ringkas"


def eligible(job):
    return detail_state(job) in ("Ringkas", "Gagal") and bool(target(job))


def enrich(jobs, stop, log, on_result, delay=3.0):
    """Satu antrean serial. Kirim perubahan per baris agar hasil parsial tetap aman."""
    sessions = {}
    with ExitStack() as stack:
        for job in jobs:
            if stop.is_set():
                return
            if not eligible(job):
                continue
            source = job["source"]
            def trace(level, message, portal=source):
                log(portal, level, message)

            extra = {}
            problem = ""
            try:
                with portal_context(stop, trace) as issues:
                    pause()
                    if source not in sessions:
                        factory = {"indeed": indeed._session, "jobstreet": jobstreet._session,
                                   "glints": glints._job_session}.get(source, make_session)
                        interval = max(7.5, delay) if source == "jobstreet" and delay else delay
                        sessions[source] = (stack.enter_context(closing(factory())), Pacer(interval))
                    elif source != "jobstreet" or not jobstreet.cooldown():
                        sessions[source][1].wait()
                    session, pacer = sessions[source]
                    extra = MODULES[source]._fetch_detail(session, target(job), pacer=pacer)
                    problem = ", ".join(issues)
            except CancelledError:
                return
            except Exception as exc:
                problem = type(exc).__name__

            extra = {k: v for k, v in (extra or {}).items() if v not in (None, "")
                     and not (isinstance(v, str) and not v.strip())}
            if not problem and not has_content(extra):
                # Kolom lain seperti gaji atau pendidikan tetap disimpan, tetapi
                # tanpa deskripsi baris ini belum selesai dan bisa dicoba lagi.
                problem = ("Deskripsi tidak ditemukan di halaman detail" if extra
                           else "Halaman tidak menyediakan detail yang dapat dibaca")
            updated = job.copy()
            if extra:
                merge_detail(updated, extra)
            updated["_detail"] = "Gagal" if problem else "Diambil"
            with debuglog.bind(portal=source, kind="detail"):
                debuglog.write("detail", "warning" if problem else "info", job_id=job.get("job_id"),
                               url=debuglog.safe_url(job.get("url")), target=target(job),
                               fields=sorted(extra), problem=problem)
            on_result(updated, problem)
