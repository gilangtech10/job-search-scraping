"""Log debug terstruktur (JSON Lines) untuk ditelusuri developer atau agen AI.

Nonaktif secara bawaan. Aktifkan dengan salah satu cara:
    set LOKERDESK_DEBUG=1            (variabel lingkungan)
    python server.py --debug
    python scraper.py --debug ...

Isi log:
    logs/debug-YYYYMMDD.jsonl   satu objek JSON per baris (lihat EVENT di bawah)
    logs/snapshots/*.html       salinan halaman saat parser tidak mengenali markup

Setiap baris memiliki: ts, event, level, serta konteks run/portal/kind bila ada.
Event utama:
    http          metode, url, status, durasi, ukuran, header diagnostik, potongan isi bila gagal
    http_error    pengecualian jaringan (tipe dan pesan)
    issue         masalah yang dilaporkan ke status portal (report_issue)
    parse         ringkasan parser: kandidat kartu, kartu terbaca, judul halaman, snapshot
    portal_start / portal_end   hasil per portal, jumlah yang disaring lokasi, error
    detail        hasil pengambilan detail per lowongan: kolom yang terbaca, masalah
    run_start / run_end / exception   siklus proses di server, dengan traceback

Privasi: log memuat URL (termasuk kata kunci pencarian) dan potongan respons portal.
Header permintaan, cookie, token, isi CV, dan catatan lamaran tidak pernah ditulis.
Berkas hanya disimpan di komputer ini; berkas lebih dari 7 hari dihapus otomatis.

Ringkasan cepat untuk agen AI:
    python debuglog.py summary          # error/peringatan terbaru per portal
    python debuglog.py tail -n 50       # 50 baris terakhir
    python debuglog.py tail --run abc123 --level error
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
import traceback
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG_DIR = Path(os.environ.get("LOKERDESK_DEBUG_DIR") or ROOT / "logs")
KEEP_DAYS = 7
MAX_SNAPSHOTS = 50
SNIPPET = 1500
# Header respons yang membantu diagnosis; Set-Cookie sengaja tidak termasuk.
DIAG_HEADERS = ("content-type", "content-length", "server", "cf-mitigated", "cf-ray",
                "retry-after", "location", "x-ratelimit-remaining")
SECRET_PARAMS = re.compile(r"([?&](?:token|access_token|api_key|key|password|session)=)[^&#]*", re.I)

_enabled = os.environ.get("LOKERDESK_DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}
_context: ContextVar[dict] = ContextVar("debug_context", default={})
_lock = threading.Lock()
_cleaned = False


def enabled() -> bool:
    return _enabled


def enable(directory: str | os.PathLike | None = None) -> Path:
    """Aktifkan log debug (dipanggil oleh opsi --debug). Kembalikan folder log."""
    global _enabled, LOG_DIR
    _enabled = True
    if directory:
        LOG_DIR = Path(directory)
    return LOG_DIR


def disable() -> None:
    global _enabled
    _enabled = False


@contextmanager
def bind(**fields):
    """Tambahkan konteks (run, portal, kind, …) untuk semua event di blok ini."""
    token = _context.set({**_context.get(), **{k: v for k, v in fields.items() if v not in (None, "")}})
    try:
        yield
    finally:
        _context.reset(token)


def context() -> dict:
    return dict(_context.get())


def _path() -> Path:
    return LOG_DIR / f"debug-{datetime.now():%Y%m%d}.jsonl"


def _cleanup() -> None:
    global _cleaned
    if _cleaned:
        return
    _cleaned = True
    cutoff = time.time() - KEEP_DAYS * 86400
    for old in LOG_DIR.glob("debug-*.jsonl"):
        try:
            if old.stat().st_mtime < cutoff:
                old.unlink()
        except OSError:
            pass


def safe_url(url) -> str:
    return SECRET_PARAMS.sub(r"\1***", str(url or ""))


def write(event: str, level: str = "debug", **fields) -> None:
    """Tulis satu event. Tidak pernah melempar pengecualian ke pemanggil."""
    if not _enabled:
        return
    record = {"ts": datetime.now().astimezone().isoformat(timespec="milliseconds"),
              "event": event, "level": level, **_context.get(), **fields}
    try:
        line = json.dumps(record, ensure_ascii=False, default=str)
        with _lock:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            _cleanup()
            with open(_path(), "a", encoding="utf-8") as handle:
                handle.write(line + "\n")
    except Exception:
        pass


def text_snippet(text, limit: int = SNIPPET) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", str(text or ""), flags=re.S | re.I)
    return re.sub(r"\s+", " ", text).strip()[:limit]


def http(method: str, url: str, response=None, elapsed: float = 0.0, params=None, error=None) -> None:
    if not _enabled:
        return
    fields = {"method": method, "url": safe_url(url), "elapsed": round(elapsed, 3)}
    if params:
        fields["params"] = {k: v for k, v in dict(params).items()
                            if not SECRET_PARAMS.search(f"?{k}=")}
    if error is not None:
        write("http_error", "warning", **fields, error=type(error).__name__, message=str(error)[:300])
        return
    status = getattr(response, "status_code", None)
    fields["status"] = status
    final = getattr(response, "url", None)
    if final and str(final) != str(url):
        fields["final_url"] = safe_url(final)
    headers = getattr(response, "headers", None) or {}
    try:
        diag = {h: headers.get(h) for h in DIAG_HEADERS if headers.get(h)}
    except Exception:
        diag = {}
    if diag:
        fields["headers"] = diag
    try:
        body = response.text if response is not None else ""
        fields["bytes"] = len(body)
        if status != 200:
            fields["body"] = text_snippet(body)
    except Exception:
        pass
    write("http", "debug" if status == 200 else "warning", **fields)


def snapshot(name: str, html: str) -> str:
    """Simpan halaman mentah untuk diperiksa; kembalikan path relatif terhadap folder log."""
    if not _enabled:
        return ""
    try:
        folder = LOG_DIR / "snapshots"
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        ctx = _context.get()
        slug = re.sub(r"[^A-Za-z0-9_-]+", "-", f"{ctx.get('run', 'cli')}-{ctx.get('portal', '')}-{name}")
        path = folder / f"{stamp}-{slug}.html"
        path.write_text(str(html or ""), encoding="utf-8")
        files = sorted(folder.glob("*.html"))
        for old in files[:max(0, len(files) - MAX_SNAPSHOTS)]:
            old.unlink(missing_ok=True)
        return str(path.relative_to(LOG_DIR))
    except Exception:
        return ""


def exception(message: str, exc: BaseException) -> None:
    write("exception", "error", message=message, error=type(exc).__name__, detail=str(exc)[:500],
          traceback="".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-4000:])


# ------------------------------------------------------------------ CLI

LEVELS = {"debug": 0, "info": 1, "warning": 2, "error": 3}


def _records(days: int = 1):
    files = sorted(LOG_DIR.glob("debug-*.jsonl"))
    cutoff = (datetime.now() - timedelta(days=days - 1)).strftime("%Y%m%d")
    for path in files:
        if path.stem.split("-")[-1] < cutoff:
            continue
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def _short(record: dict) -> str:
    keys = ("ts", "level", "event", "run", "portal")
    head = " ".join(str(record.get(k, "")) for k in keys if record.get(k))
    rest = {k: v for k, v in record.items() if k not in keys and k != "traceback"}
    return f"{head} {json.dumps(rest, ensure_ascii=False, default=str)[:600]}"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Baca log debug LokerDesk")
    sub = parser.add_subparsers(dest="command", required=True)
    tail = sub.add_parser("tail", help="Tampilkan baris terakhir")
    tail.add_argument("-n", type=int, default=40)
    tail.add_argument("--run", default="")
    tail.add_argument("--portal", default="")
    tail.add_argument("--level", choices=list(LEVELS), default="debug")
    tail.add_argument("--days", type=int, default=1)
    summary = sub.add_parser("summary", help="Ringkasan masalah per portal")
    summary.add_argument("--days", type=int, default=1)
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not LOG_DIR.exists():
        print(f"Belum ada log di {LOG_DIR}. Aktifkan dengan LOKERDESK_DEBUG=1 atau --debug.")
        return 1

    if args.command == "tail":
        rows = [r for r in _records(args.days)
                if LEVELS.get(r.get("level"), 0) >= LEVELS[args.level]
                and (not args.run or r.get("run") == args.run)
                and (not args.portal or r.get("portal") == args.portal)]
        for record in rows[-args.n:]:
            print(_short(record))
            if record.get("traceback"):
                print(record["traceback"])
        return 0

    problems: dict[str, list] = {}
    ends: dict[str, dict] = {}
    for record in _records(args.days):
        portal = record.get("portal") or "-"
        if record.get("event") == "portal_end":
            ends[portal] = record
        if LEVELS.get(record.get("level"), 0) >= LEVELS["warning"]:
            problems.setdefault(portal, []).append(record)
    print(f"Folder log: {LOG_DIR}")
    for portal in sorted(set(problems) | set(ends)):
        end = ends.get(portal, {})
        print(f"\n## {portal}  terakhir: {end.get('count', '?')} hasil, "
              f"disaring lokasi {end.get('filtered', 0)}, error={end.get('error') or '-'}")
        for record in problems.get(portal, [])[-8:]:
            print("  " + _short(record))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
