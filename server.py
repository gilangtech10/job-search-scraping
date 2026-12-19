"""Backend web LokerDesk (FastAPI) untuk frontend di folder web/.

Kontrak endpoint mengikuti web/src/lib/api.ts. Semua logika memakai modul yang
sama dengan CLI: scraper, enrichment, arsip SQLite,
pencocokan CV, ekspor, dan penyusun CV.

Menjalankan:
    python server.py                 # http://127.0.0.1:8765, membuka peramban
    python server.py --no-browser --port 9000 --db data.sqlite3

Secara bawaan server hanya mendengarkan 127.0.0.1. Akses jaringan mewajibkan
HTTPS, daftar host yang diizinkan, dan kode akses untuk masuk di peramban.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import secrets
import sqlite3
import tempfile
import threading
import time
import uuid
from argparse import Namespace
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import Body, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, field_validator

import debuglog
import resume as resume_doc
import scraper
from choices import IT_ROLES, LOCATIONS
from cv_match import compare, read_cv
from export import _spreadsheet_value, save
from job_rules import PORTALS, monthly_floor
from job_schema import FIELDS, LABELS
from scrapers.enrichment import detail_state, eligible, enrich
from vacancies import deadline_state, job_key
from workspace_data import STAGES, Store

VERSION = "6.0"
ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "web" / "dist"
DEMO_FILE = ROOT / "contoh-offline.json"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
MAX_UPLOAD = 10_000_000
MAX_IMPORT = 20_000_000
MAX_JOBS = 5000
KEEP_RUNS = 20
SESSION_TTL = 8 * 60 * 60
MAX_SESSIONS = 64
SALARY_BINS = ("< Rp 5 jt", "Rp 5 – < 10 jt", "Rp 10 – < 15 jt", "Rp 15 – < 20 jt", "≥ Rp 20 jt")
ANONYMOUS = {"pengiklan anonim", "private advertiser", "confidential", "anonymous"}
MEDIA = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def default_db_path() -> Path:
    """Lokasi tetap di %LOCALAPPDATA%\\LokerDesk agar data versi sebelumnya tetap terbaca."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "LokerDesk" / "lokerdesk.sqlite3"


# ------------------------------------------------------------------ data

def clean_job(raw: Any) -> dict:
    """Ambil kolom skema saja dari data klien. Identitas (_key) dihitung ulang di server."""
    if not isinstance(raw, dict):
        raise HTTPException(422, "Data lowongan tidak valid.")
    job = {}
    for key in FIELDS:
        value = raw.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            value = str(value)
        job[key] = value.strip() if isinstance(value, str) else value
    job["source"] = str(raw.get("source") or "")
    if raw.get("_detail") in ("Diambil", "Gagal"):
        job["_detail"] = raw["_detail"]
    return job


URL_RE = re.compile(r"https?://\S+")


def log_reason(error: str) -> str:
    """Penyebab singkat untuk log aktivitas; URL dibuang karena dapat memuat kata kunci."""
    return URL_RE.sub("[url]", str(error))[:160]


def public(job: dict) -> dict:
    return {**job, "_key": job_key(job), "_state": detail_state(job)}


def clean_jobs(items: Any) -> list[dict]:
    if not isinstance(items, list):
        raise HTTPException(422, "Daftar lowongan tidak valid.")
    if len(items) > MAX_JOBS:
        raise HTTPException(413, f"Maksimal {MAX_JOBS} lowongan per permintaan.")
    return [clean_job(j) for j in items]


def attachment(data: bytes, fmt: str, filename: str) -> Response:
    return Response(data, media_type=MEDIA[fmt],
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def stamp_name(prefix: str, fmt: str) -> str:
    return f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{fmt}"


# ------------------------------------------------------------------ run

class Run:
    def __init__(self, kind: str, options: dict | None = None):
        self.id = uuid.uuid4().hex[:8]
        self.kind = kind
        self.status = "running"
        self.message = ""
        self.done = 0
        self.total = 0
        self.portals: dict[str, dict] = {}
        self.jobs: list[dict] = []
        self.known: list[str] = []
        self.history_id: int | None = None
        self.options = options
        self.stop = threading.Event()
        self.created = time.monotonic()

    def as_dict(self) -> dict:
        data = {
            "id": self.id, "kind": self.kind, "status": self.status, "message": self.message,
            "progress": {"done": self.done, "total": self.total},
            "portals": {k: dict(v) for k, v in self.portals.items()},
            "jobs": list(self.jobs), "known": list(self.known), "historyId": self.history_id,
        }
        if self.options is not None:
            data["options"] = self.options
        return data


class ResumeBody(BaseModel):
    label: str = ""
    resume: dict


class SearchOptions(BaseModel):
    keywords: str = Field(min_length=1, max_length=200)
    location: str = Field(default="Indonesia", max_length=120)
    pages: int = Field(default=1, ge=1, le=100)
    sources: list[str] = Field(min_length=1)
    posted_within: Literal["", "day", "week", "month"] = ""
    work_type: Literal["", "onsite", "remote", "hybrid"] = ""

    @field_validator("keywords")
    @classmethod
    def _keywords(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Isi kata kunci.")
        return value

    @field_validator("sources")
    @classmethod
    def _sources(cls, value: list[str]) -> list[str]:
        unknown = [s for s in value if s not in scraper.SCRAPE_FUNCS]
        if unknown:
            raise ValueError(f"Portal tidak dikenal: {', '.join(unknown)}")
        return list(dict.fromkeys(value))


class Backend:
    """State server: penyimpanan, proses berjalan, dan aturan bisnis per endpoint."""

    def __init__(self, store: Store, delay: float = 3.0):
        self.store = store
        self.delay = delay
        self.runs: dict[str, Run] = {}
        self.runs_lock = threading.Lock()

    # -- utilitas
    def log(self, level: str, source: str, message: str, run: str = "") -> None:
        try:
            with self.store.lock:
                self.store.log(level, source, message, run)
        except sqlite3.Error:
            pass

    def add_run(self, run: Run) -> None:
        with self.runs_lock:
            busy = [r for r in self.runs.values() if r.kind == run.kind and r.status == "running"]
            if busy:
                raise HTTPException(409, "Proses serupa masih berjalan. Hentikan atau tunggu hingga selesai.")
            self.runs[run.id] = run
            finished = sorted((r for r in self.runs.values() if r.status != "running"),
                              key=lambda r: r.created)
            for old in finished[:max(0, len(self.runs) - KEEP_RUNS)]:
                self.runs.pop(old.id, None)

    def get_run(self, run_id: str) -> Run:
        run = self.runs.get(run_id)
        if not run:
            raise HTTPException(404, "Proses tidak ditemukan.")
        return run

    # -- pencarian
    def start_search(self, options: SearchOptions) -> Run:
        opts = options.model_dump()
        run = Run("search", opts)
        run.total = len(options.sources)
        run.message = f"Mencari di {run.total} portal…"
        run.portals = {name: {"state": "waiting", "count": 0} for name in options.sources}
        self.add_run(run)
        # Kata kunci dan lokasi bebas tidak dicatat di log aktivitas.
        self.log("Info", "Pencarian", f"Mulai • {', '.join(options.sources)} • {options.pages} halaman", run.id)
        threading.Thread(target=self._search, args=(run, opts), daemon=True,
                         name=f"search-{run.id}").start()
        return run

    def _portal(self, run: Run, name: str, args: Namespace):
        label = PORTALS.get(name, name)
        portal = run.portals[name]
        if run.stop.is_set():
            return [], 0.0, "Dihentikan"
        portal["state"] = "running"

        def progress(done, total, suffix=""):
            portal["count"] = done
            portal["message"] = f"{done} lowongan{suffix}"

        def audit(level, message):
            self.log(level, label, message, run.id)

        with debuglog.bind(run=run.id, kind="search"):
            return scraper.scrape_source(name, args, progress, run.stop, audit)

    def _search(self, run: Run, opts: dict) -> None:
        args = Namespace(keywords=opts["keywords"], location=opts["location"], pages=opts["pages"],
                         details=False, delay=self.delay, posted_within=opts["posted_within"],
                         work_type=opts["work_type"])
        selected = opts["sources"]
        results: dict[str, list[dict]] = {}
        issues: dict[str, str] = {}
        debuglog.write("run_start", "info", run=run.id, kind="search", options=opts)
        try:
            with ThreadPoolExecutor(max_workers=min(scraper.DEFAULT_WORKERS, len(selected)),
                                    thread_name_prefix=f"portal-{run.id}") as pool:
                futures = {pool.submit(self._portal, run, name, args): name for name in selected}
                for future in as_completed(futures):
                    name = futures[future]
                    try:
                        jobs, elapsed, error = future.result()
                    except Exception as exc:  # scrape_source sudah menangkap; ini jaring pengaman
                        jobs, elapsed, error = [], 0.0, type(exc).__name__
                    results[name] = jobs
                    if error == "Dihentikan":
                        state = {"state": "stopped", "count": len(jobs)}
                    elif error:
                        issues[name] = error
                        state = {"state": "partial" if jobs else "failed", "count": len(jobs), "error": error}
                    else:
                        state = {"state": "done", "count": len(jobs)}
                    run.portals[name] = state
                    label = PORTALS.get(name, name)
                    level = "Info" if not error or run.stop.is_set() else "Peringatan" if jobs else "Gagal"
                    reason = f" • {log_reason(error)}" if error and error != "Dihentikan" else ""
                    self.log(level, label, f"{len(jobs)} hasil • {elapsed:.2f} dtk{reason}", run.id)
                    merged = scraper.merge_unique((p, results[p]) for p in selected if p in results)
                    run.jobs = [public(j) for j in merged]
                    run.done = len(results)
                    run.message = f"{run.done} dari {run.total} portal selesai"
            self._finish_search(run, opts, results, issues)
        except Exception as exc:
            run.status = "failed"
            run.message = "Pencarian gagal karena kesalahan server."
            self.log("Gagal", "Pencarian", f"Kesalahan server • {type(exc).__name__}", run.id)
            with debuglog.bind(run=run.id, kind="search"):
                debuglog.exception("search run", exc)
        finally:
            debuglog.write("run_end", "info", run=run.id, kind="search", status=run.status,
                           message=run.message, portals=run.portals, jobs=len(run.jobs))

    def _finish_search(self, run, opts, results, issues):
        jobs = scraper.merge_unique((p, results.get(p, [])) for p in opts["sources"])
        stopped = run.stop.is_set()
        result = ("Dihentikan" if stopped else "Gagal" if issues and not jobs
                  else "Parsial" if issues else "Selesai")
        known: set[str] = set()
        failure = ""
        try:
            with self.store.lock:
                history_id, jobs, known = self.store.capture(dict(opts, run=run.id), result, jobs)
            run.history_id = history_id
        except sqlite3.Error as exc:
            failure = " • arsip gagal disimpan"
            self.log("Gagal", "Riwayat", type(exc).__name__, run.id)
        run.jobs = [public(j) for j in jobs]
        run.known = [j["_key"] for j in run.jobs if j["_key"] in known]
        new_count = len(run.jobs) - len(run.known)
        run.message = f"{result} • {new_count} baru • {len(run.known)} sudah ada{failure}"
        if issues:
            run.message += f" • {len(issues)} portal bermasalah"
        run.done = run.total
        run.status = "stopped" if stopped else "failed" if result == "Gagal" else "done"
        self.log("Gagal" if result == "Gagal" else "Info", "Pencarian", run.message, run.id)

    # -- detail
    def start_details(self, history_id: int | None, jobs: list[dict]) -> Run:
        targets = list({job_key(j): j for j in jobs if eligible(j)}.values())
        run = Run("details")
        run.history_id = history_id
        run.total = len(targets)
        run.message = f"Mengambil detail {len(targets)} lowongan…"
        self.add_run(run)
        self.log("Info", "Pencarian", f"Ambil detail • {len(targets)} lowongan", run.id)
        threading.Thread(target=self._details, args=(run, targets), daemon=True,
                         name=f"details-{run.id}").start()
        return run

    def _details(self, run: Run, targets: list[dict]) -> None:
        updates: list[dict] = []
        failed = 0

        def log(source, level, message):
            self.log(level, PORTALS.get(source, source), message, run.id)

        def received(updated, problem):
            nonlocal failed
            updates.append(updated)
            failed += bool(problem)
            if problem:
                self.log("Gagal", PORTALS.get(updated.get("source"), "Detail"),
                         f"Detail gagal • {problem}", run.id)
            run.jobs = run.jobs + [public(updated)]
            run.done = len(updates)
            run.message = f"Detail {run.done}/{run.total}"

        debuglog.write("run_start", "info", run=run.id, kind="details", targets=len(targets))
        try:
            with debuglog.bind(run=run.id):
                enrich(targets, run.stop, log, received, delay=self.delay)
        except Exception as exc:
            self.log("Gagal", "Pencarian", f"Antrean terputus • {type(exc).__name__}", run.id)
            with debuglog.bind(run=run.id, kind="details"):
                debuglog.exception("details run", exc)
        finally:
            self._save_details(run, updates)
            stopped = run.stop.is_set()
            run.status = "stopped" if stopped else "done"
            run.message = (f"{'Dihentikan' if stopped else 'Selesai'} • "
                           f"{len(updates) - failed} detail diambil • {failed} gagal")
            self.log("Info", "Pencarian", run.message, run.id)
            debuglog.write("run_end", "info", run=run.id, kind="details", status=run.status,
                           message=run.message)

    def _save_details(self, run: Run, updates: list[dict]) -> None:
        if not updates:
            return
        try:
            with self.store.lock:
                history_id, results = run.history_id, []
                if history_id is not None:
                    try:
                        _, results = self.store.restore(history_id)
                    except ValueError:
                        history_id = None
                changed = {job_key(u): u for u in updates}
                results = [changed.get(job_key(j), j) for j in results]
                self.store.enrich_results(history_id, results, updates)
        except sqlite3.Error as exc:
            self.log("Gagal", "Riwayat", type(exc).__name__, run.id)

    # -- dasbor
    def dashboard(self, source: str, days: int) -> dict:
        with self.store.lock:
            entries = self.store.catalog.entries()
        cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days else None
        today = date.today()
        keys = {"all": [], "soon": [], "expired": [], "unknown": []}
        companies: dict[str, list] = {}
        skills: dict[str, list] = {}
        portals: dict[str, list] = {}
        salaries: dict[str, list] = {}
        skill_jobs = 0
        last_seen = None

        def add(counter, group, label, key):
            entry = counter.setdefault(group, [Counter(), []])
            entry[0][label] += 1
            entry[1].append(key)

        for job, first, last in entries:
            if source and job.get("source") != source:
                continue
            if cutoff:
                try:
                    seen = datetime.fromisoformat(first)
                    seen = seen if seen.tzinfo else seen.replace(tzinfo=timezone.utc)
                    if seen < cutoff:
                        continue
                except ValueError:
                    continue
            key = job_key(job)
            keys["all"].append(key)
            due = deadline_state(job, today)
            if due in ("today", "soon"):
                keys["soon"].append(key)
            elif due in ("expired", "unknown"):
                keys[due].append(key)
            name = " ".join(str(job.get("company") or "").split())
            if name and name.casefold() not in ANONYMOUS:
                add(companies, name.casefold(), name, key)
            terms = {}
            for piece in re.split(r"[,;|\n•]", str(job.get("skills") or "")):
                term = " ".join(piece.split())
                if term:
                    terms.setdefault(term.casefold(), term)
            skill_jobs += bool(terms)
            for group, term in terms.items():
                add(skills, group, term, key)
            src = job.get("source") or ""
            add(portals, src, PORTALS.get(src, src), key)
            floor = monthly_floor(job)
            if floor:
                band = SALARY_BINS[min(4, int(floor // 5_000_000))]
                add(salaries, band, band, key)
            last_seen = last if not last_seen or last > last_seen else last_seen

        def label(spellings):
            # Ejaan paling sering; bila seri, utamakan yang memakai huruf kapital (SQL, bukan sql).
            return max(spellings.items(), key=lambda kv: (kv[1], kv[0] != kv[0].lower()))[0]

        def top(counter, limit):
            items = sorted(counter.values(), key=lambda e: -len(e[1]))[:limit]
            return [{"label": label(spellings), "count": len(k), "keys": k} for spellings, k in items]

        return {
            "lastSeen": last_seen,
            "totals": {k: len(v) for k, v in keys.items()},
            "keys": keys,
            "companies": top(companies, 5),
            "skills": top(skills, 8),
            "portals": top(portals, 7),
            "salaries": [{"label": b, "count": len(salaries[b][1]), "keys": salaries[b][1]}
                         for b in SALARY_BINS if b in salaries],
            "skillJobs": skill_jobs,
            "salaryJobs": sum(len(v[1]) for v in salaries.values()),
        }

    def demanded_skills(self) -> list[str]:
        with self.store.lock:
            jobs = self.store.catalog.all()
        counts: Counter = Counter()
        labels: dict[str, str] = {}
        for job in jobs:
            seen = set()
            for piece in re.split(r"[,;|\n•]", str(job.get("skills") or "")):
                term = " ".join(piece.split())
                if term and term.casefold() not in seen:
                    seen.add(term.casefold())
                    labels.setdefault(term.casefold(), term)
                    counts[term.casefold()] += 1
        return [labels[k] for k, _ in counts.most_common()]


# ------------------------------------------------------------------ app

def http_origin(value: str) -> tuple[str, str, int] | None:
    try:
        parts = urlsplit(value)
        if (parts.scheme in ("http", "https") and parts.hostname
                and parts.username is None and not (parts.path or parts.query or parts.fragment)):
            default_port = 443 if parts.scheme == "https" else 80
            return parts.scheme, parts.hostname, parts.port if parts.port is not None else default_port
    except ValueError:
        pass
    return None


def create_app(store: Store | None = None, *, mode: str = "local", token: str = "",
               allowed_hosts: list[str] | None = None, static_dir: Path | None = STATIC_DIR,
               delay: float = 3.0) -> FastAPI:
    hosts = {host.lower().strip("[]") for host in (allowed_hosts or LOOPBACK)}
    if "*" in hosts or (mode == "server" and (not token or not allowed_hosts)):
        raise ValueError("Mode jaringan memerlukan kode akses dan daftar host eksplisit.")
    store = store or Store(default_db_path())
    backend = Backend(store, delay=delay)
    sessions: dict[str, float] = {}
    sessions_lock = threading.Lock()
    app = FastAPI(title="LokerDesk", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.backend = backend

    def cookie_name(request: Request) -> str:
        return "__Host-lokerdesk_session" if request.scope["scheme"] == "https" else "lokerdesk_session"

    def authenticated(request: Request) -> bool:
        if not token:
            return True
        supplied = request.headers.get("authorization", "")
        if secrets.compare_digest(supplied.encode(), f"Bearer {token}".encode()):
            return True
        with sessions_lock:
            return sessions.get(request.cookies.get(cookie_name(request), ""), 0) > time.monotonic()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        scheme = request.scope["scheme"]
        if mode == "server" and scheme != "https":
            return JSONResponse({"detail": "Akses jaringan wajib menggunakan HTTPS."}, status_code=400)
        host = request.headers.get("host", "")
        target = http_origin(f"{scheme}://{host}")
        if target is None or target[1] not in hosts:
            return JSONResponse({"detail": "Host tidak diizinkan."}, status_code=400)

        path = request.scope["path"]
        is_api = path.startswith("/api/")
        if is_api:
            origin = request.headers.get("origin")
            if origin is not None and http_origin(origin) != target:
                return JSONResponse({"detail": "Asal permintaan tidak diizinkan."}, status_code=403)
            if path not in ("/api/health", "/api/auth/login") and not authenticated(request):
                return JSONResponse({"detail": "Masuk untuk mengakses LokerDesk."}, status_code=401,
                                    headers={"Cache-Control": "no-store"})
        response = await call_next(request)
        if is_api and token:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        debuglog.exception(f"{request.method} {request.url.path}", exc)
        backend.log("Gagal", "Sistem", f"Kesalahan server • {type(exc).__name__}")
        return JSONResponse({"detail": "Terjadi kesalahan di server."}, status_code=500)

    # -- umum
    @app.get("/api/health")
    def health(request: Request):
        return {"app": "LokerDesk", "mode": mode, "version": VERSION, "auth": bool(token),
                "authenticated": authenticated(request), "debug": debuglog.enabled()}

    @app.post("/api/auth/login", status_code=204)
    def login(request: Request, payload: dict = Body(...)):
        code = payload.get("code")
        if not token or not isinstance(code, str) or not secrets.compare_digest(code.encode(), token.encode()):
            raise HTTPException(401, "Kode akses tidak valid.")

        session = secrets.token_urlsafe(32)
        now = time.monotonic()
        with sessions_lock:
            for key in [key for key, expiry in sessions.items() if expiry <= now]:
                sessions.pop(key)
            if len(sessions) >= MAX_SESSIONS:
                sessions.pop(next(iter(sessions)))
            sessions[session] = now + SESSION_TTL
        response = Response(status_code=204)
        response.set_cookie(cookie_name(request), session, httponly=True, samesite="strict",
                            secure=request.scope["scheme"] == "https", max_age=SESSION_TTL)
        return response

    @app.get("/api/meta")
    def meta():
        return {"version": VERSION, "mode": mode, "portals": PORTALS, "roles": IT_ROLES,
                "locations": LOCATIONS, "stages": list(STAGES), "labels": LABELS}

    # -- pencarian dan detail
    @app.post("/api/search")
    def search(options: SearchOptions):
        return {"runId": backend.start_search(options).id}

    @app.get("/api/runs/{run_id}")
    def run_state(run_id: str):
        return backend.get_run(run_id).as_dict()

    @app.post("/api/runs/{run_id}/stop", status_code=204)
    def stop_run(run_id: str):
        run = backend.get_run(run_id)
        if run.status == "running" and not run.stop.is_set():
            run.stop.set()
            run.message = "Menghentikan proses setelah permintaan aktif selesai…"
            backend.log("Info", "Pencarian", "Penghentian diminta", run.id)
        return Response(status_code=204)

    @app.post("/api/details")
    def details(payload: dict = Body(...)):
        history_id = payload.get("historyId")
        if history_id is not None and not isinstance(history_id, int):
            raise HTTPException(422, "historyId tidak valid.")
        jobs = clean_jobs(payload.get("jobs"))
        return {"runId": backend.start_details(history_id, jobs).id}

    # -- berkas
    @app.get("/api/demo")
    def demo():
        data = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
        return [public(clean_job(j)) for j in data]

    @app.post("/api/import")
    async def import_jobs(file: UploadFile = File(...)):
        raw = await file.read(MAX_IMPORT + 1)
        if len(raw) > MAX_IMPORT:
            raise HTTPException(413, "Berkas JSON maksimal 20 MB.")
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError):
            raise HTTPException(400, "Berkas bukan JSON yang valid.")
        if not isinstance(data, list) or not all(isinstance(j, dict) and "title" in j for j in data):
            raise HTTPException(400, "Pilih JSON berisi daftar lowongan dengan kolom title.")
        if len(data) > MAX_JOBS:
            raise HTTPException(413, f"Maksimal {MAX_JOBS} lowongan per berkas.")
        jobs = []
        for original in data:
            job = clean_job(original)
            if original.get("detail_status") == "Diambil":
                job["_detail"] = "Diambil"
            jobs.append(public(job))
        backend.log("Info", "Berkas", f"Impor JSON • {len(jobs)} lowongan")
        return jobs

    @app.post("/api/export")
    def export_jobs(payload: dict = Body(...)):
        fmt = payload.get("format")
        if fmt not in ("xlsx", "csv", "json"):
            raise HTTPException(422, "Format harus xlsx, csv, atau json.")
        rows = clean_jobs(payload.get("jobs"))
        if not rows:
            raise HTTPException(422, "Tidak ada lowongan untuk diekspor.")
        library = {}
        if payload.get("stage"):
            with store.lock:
                library = store.library()
        cv = str(payload.get("cv") or "")
        for job in rows:
            key = job_key(job)
            if job.pop("_detail", None) == "Diambil":
                job["detail_status"] = "Diambil"
            if payload.get("stage"):
                job["application_stage"] = (library.get(key) or {}).get("stage", "")
            if cv:
                job["cv_match"] = compare(job, cv)[0]
        with tempfile.TemporaryDirectory() as tmp:
            out = save(rows, fmt, str(Path(tmp) / f"lowongan.{fmt}"))
            data = out.read_bytes()
        backend.log("Info", "Berkas", f"Ekspor {fmt.upper()} • {len(rows)} lowongan")
        return attachment(data, fmt, stamp_name("lowongan", fmt))

    # -- arsip, riwayat, pustaka
    @app.get("/api/archive")
    def archive():
        with store.lock:
            return [public(j) for j in store.catalog.all()]

    @app.get("/api/history")
    def history():
        with store.lock:
            rows = store.history()
        return [{"id": r["id"], "time": r["time"], "status": r["status"], "count": r["count"],
                 "options": json.loads(r["options"])} for r in rows]

    @app.get("/api/history/{history_id}")
    def history_jobs(history_id: int):
        try:
            with store.lock:
                options, jobs = store.restore(history_id)
        except ValueError as exc:
            raise HTTPException(404, str(exc))
        return {"options": options, "jobs": [public(j) for j in jobs]}

    @app.delete("/api/history/{history_id}", status_code=204)
    def delete_history(history_id: int):
        with store.lock:
            store.forget(history_id)
        backend.log("Info", "Riwayat", "Satu pencarian dihapus")
        return Response(status_code=204)

    @app.get("/api/library")
    def library():
        with store.lock:
            rows = store.library()
        result = []
        for key, row in rows.items():
            job = json.loads(row["job"])
            result.append({"key": key, "favorite": bool(row["favorite"]), "stage": row["stage"],
                           "note": row["note"], "updated": row["updated"], "job": public(job)})
        return result

    @app.post("/api/library/favorite", status_code=204)
    def favorite(payload: dict = Body(...)):
        jobs = clean_jobs(payload.get("jobs"))
        fav = bool(payload.get("favorite"))
        with store.lock:
            for job in jobs:
                store.record(job, favorite=int(fav))
        backend.log("Info", "Favorit", f"{len(jobs)} lowongan {'ditandai' if fav else 'dihapus dari favorit'}")
        return Response(status_code=204)

    @app.post("/api/library/track", status_code=204)
    def track(payload: dict = Body(...)):
        job = clean_job(payload.get("job"))
        stage = str(payload.get("stage") or "")
        if stage and stage not in STAGES:
            raise HTTPException(422, "Tahap lamaran tidak dikenal.")
        note = str(payload.get("note") or "")[:5000] if stage else ""
        with store.lock:
            previous = (store.library().get(job_key(job)) or {}).get("stage") or "Baru"
            store.record(job, stage=stage, note=note)
        # Catatan pribadi tidak dicatat di log.
        backend.log("Info", "Lamaran", f"{job_key(job)[:8]} • {previous} → {stage or 'Dihapus'}")
        return Response(status_code=204)

    # -- log
    def events(level, source, query):
        with store.lock:
            return [dict(r) for r in store.events(level, source, query)]

    @app.get("/api/logs")
    def logs(level: str = "", source: str = "", query: str = "",
             offset: int = Query(0, ge=0), limit: int = Query(250, ge=1, le=1000)):
        rows = events(level, source, query)
        return {"total": len(rows), "items": rows[offset:offset + limit]}

    @app.delete("/api/logs", status_code=204)
    def clear_logs():
        with store.lock:
            store.clear_log()
        return Response(status_code=204)

    @app.get("/api/logs/export")
    def export_logs(level: str = "", source: str = "", query: str = ""):
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["Waktu", "Level", "Sumber", "Sesi", "Aktivitas"])
        for row in events(level, source, query):
            writer.writerow([_spreadsheet_value(row[k]) for k in ("time", "level", "source", "run", "message")])
        return attachment(("﻿" + buffer.getvalue()).encode("utf-8"), "csv", stamp_name("aktivitas", "csv"))

    # -- CV
    @app.post("/api/cv/parse")
    async def parse_cv(file: UploadFile = File(...)):
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in (".pdf", ".docx", ".txt"):
            raise HTTPException(400, "Pilih PDF, DOCX, atau TXT.")
        raw = await file.read(MAX_UPLOAD + 1)
        if len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "Ukuran dokumen maksimal 10 MB.")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"cv{suffix}"
            path.write_bytes(raw)
            try:
                text = read_cv(path)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
            except Exception as exc:
                backend.log("Gagal", "CV", f"Dokumen tidak terbaca • {type(exc).__name__}")
                raise HTTPException(400, "Dokumen tidak terbaca. Tempel teks CV sebagai gantinya.")
        backend.log("Info", "CV", "CV dibaca")  # isi CV tidak pernah dicatat
        return {"text": text}

    @app.post("/api/score")
    def score(payload: dict = Body(...)):
        cv = str(payload.get("cv") or "")
        result = {}
        for job in clean_jobs(payload.get("jobs")):
            value, found, missing = compare(job, cv)
            result[job_key(job)] = {"score": value, "found": found, "missing": missing}
        return result

    # -- dasbor
    @app.get("/api/dashboard")
    def dashboard(source: str = "", days: int = Query(0, ge=0, le=3650)):
        return backend.dashboard(source, days)

    # -- penyusun CV
    @app.get("/api/resumes")
    def list_resumes():
        with store.lock:
            return store.resumes()

    @app.post("/api/resumes", status_code=201)
    def add_resume(body: ResumeBody):
        label, data = resume_doc.clean_label(body.label), resume_doc.normalize(body.resume)
        with store.lock:
            key = store.add_resume(label, data)
        if key is None:
            raise HTTPException(409, "Jumlah CV sudah maksimal. Hapus salah satu CV dahulu.")
        return {"id": key, "label": label, "resume": data}

    @app.put("/api/resumes/{key}", status_code=204)
    def save_resume(key: str, body: ResumeBody):
        with store.lock:
            found = store.save_resume(key, resume_doc.clean_label(body.label), resume_doc.normalize(body.resume))
        if not found:
            raise HTTPException(404, "CV tidak ditemukan.")
        return Response(status_code=204)

    @app.delete("/api/resumes/{key}", status_code=204)
    def delete_resume(key: str):
        with store.lock:
            store.delete_resume(key)
        return Response(status_code=204)

    @app.post("/api/resume/export")
    def export_resume(payload: dict = Body(...), format: Literal["pdf", "docx"] = Query(...)):
        data = resume_doc.normalize(payload)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"cv.{format}"
            try:
                (resume_doc.save_pdf if format == "pdf" else resume_doc.save_docx)(data, path)
            except Exception as exc:
                backend.log("Gagal", "CV", f"Ekspor CV gagal • {type(exc).__name__}")
                raise HTTPException(500, "CV gagal dibuat.")
            content = path.read_bytes()
        name = re.sub(r"[^A-Za-z0-9]+", "-", data["name"]).strip("-")
        backend.log("Info", "CV", f"Ekspor CV {format.upper()}")
        return attachment(content, format, f"CV-{name}.{format}" if name else f"CV.{format}")

    @app.post("/api/resume/suggestions")
    def resume_suggestions(payload: dict = Body(...)):
        data = resume_doc.normalize(payload)
        return {"skills": resume_doc.missing_skills(data, backend.demanded_skills(), limit=8)}

    # -- frontend hasil build
    if static_dir and (Path(static_dir) / "index.html").exists():
        from fastapi.staticfiles import StaticFiles
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")

    return app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Backend web LokerDesk")
    parser.add_argument("--host", default="127.0.0.1", help="Alamat server (bawaan 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Port server (bawaan 8765)")
    parser.add_argument("--db", default="", help="Berkas SQLite (bawaan: %%LOCALAPPDATA%%\\LokerDesk\\lokerdesk.sqlite3)")
    parser.add_argument("--token", default=os.environ.get("LOKERDESK_TOKEN", ""),
                        help="Kode akses; dibuat otomatis di mode jaringan bila kosong")
    parser.add_argument("--allowed-host", action="append", default=[],
                        help="Host/IP yang diizinkan untuk akses jaringan (tanpa port; bisa diulang)")
    parser.add_argument("--tls-cert", help="Berkas sertifikat TLS (PEM)")
    parser.add_argument("--tls-key", help="Berkas kunci privat TLS (PEM)")
    parser.add_argument("--no-browser", action="store_true", help="Jangan buka peramban otomatis")
    parser.add_argument("--debug", action="store_true",
                        help="Tulis log debug JSONL ke folder logs/ (lihat debuglog.py)")
    args = parser.parse_args(argv)
    local = args.host.lower() in LOOPBACK
    tls = bool(args.tls_cert and args.tls_key)
    if bool(args.tls_cert or args.tls_key) != tls or (not local and not tls):
        parser.error("Berikan --tls-cert dan --tls-key bersama; keduanya wajib untuk akses jaringan.")
    if tls and not all(Path(path).is_file() for path in (args.tls_cert, args.tls_key)):
        parser.error("Berkas sertifikat atau kunci TLS tidak ditemukan.")
    allowed_hosts = [host.lower().strip("[]") for host in args.allowed_host]
    for host in allowed_hosts:
        if not re.fullmatch(r"[a-z0-9.-]+", host) and not (":" in host and http_origin(f"https://[{host}]")):
            parser.error("--allowed-host harus berupa nama host atau IP tanpa port.")
    if not local and not allowed_hosts:
        parser.error("Akses jaringan memerlukan setidaknya satu --allowed-host.")
    if not local and args.token and len(args.token) < 24:
        parser.error("Gunakan kode akses acak minimal 24 karakter untuk akses jaringan.")
    if args.debug:
        debuglog.enable()

    token = args.token or ("" if local else secrets.token_urlsafe(24))
    db = Path(args.db) if args.db else default_db_path()
    db.parent.mkdir(parents=True, exist_ok=True)
    try:
        store = Store(db)
    except (OSError, sqlite3.Error) as exc:
        print(f"[!] Basis data tidak bisa dibuka ({type(exc).__name__}). Memakai memori sementara.")
        store = Store()
    app = create_app(store, mode="local" if local else "server", token=token,
                     allowed_hosts=allowed_hosts if not local else None)

    shown = args.host if local else allowed_hosts[0]
    authority = f"[{shown}]" if ":" in shown else shown
    url = f"{'https' if tls else 'http'}://{authority}:{args.port}/"
    print(f"LokerDesk web berjalan di {url}")
    if token and not args.token:
        print(f"Kode akses: {token}")
    print(f"Basis data: {db}")
    if debuglog.enabled():
        print(f"Log debug: {debuglog.LOG_DIR}  (ringkasan: python debuglog.py summary)")
    if not (STATIC_DIR / "index.html").exists():
        print("[i] web/dist belum ada. Jalankan 'npm run build' di folder web, "
              "atau 'npm run dev' lalu buka http://localhost:5173/")
    if not args.no_browser:
        import webbrowser
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()

    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning", proxy_headers=False,
                ssl_certfile=args.tls_cert, ssl_keyfile=args.tls_key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
