"""Helper bersama untuk semua scraper portal."""
import json
import random
import re
import sys
import time
from contextlib import contextmanager
from contextvars import ContextVar
from concurrent.futures import CancelledError
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

import debuglog
from job_schema import FIELDS

MAX_RETRIES = 5
MAX_RETRY_WAIT = 60.0
RETRYABLE_STATUSES = {408, 425, 429, 500, 502, 503, 504}

# State terpisah per tugas agar status portal paralel tidak tercampur.
_audit = ContextVar("audit", default=None)
_stop = ContextVar("stop", default=None)
_issues = ContextVar("issues", default=None)


@contextmanager
def portal_context(stop=None, audit=None):
    audit_token = _audit.set(audit)
    issues = []
    stop_token = _stop.set(stop)
    issue_token = _issues.set(issues)
    try:
        yield issues
    finally:
        _issues.reset(issue_token)
        _stop.reset(stop_token)
        _audit.reset(audit_token)


def log_event(level, message):
    callback = _audit.get()
    if callback:
        callback(level, message)


def request(action, url, *args, **kwargs):
    """Catat metode, status dan durasi tanpa menyimpan URL, header atau isi.

    Log debug (debuglog, opsional) mencatat URL, header diagnostik respons, dan
    potongan isi bila status bukan 200 untuk ditelusuri developer.
    """
    debugging = debuglog.enabled()
    if not _audit.get() and not debugging:
        return action(url, *args, **kwargs)
    method = getattr(action, "__name__", "HTTP").upper()
    start = time.perf_counter()
    params = kwargs.get("params") or {}
    page = next((f" • {k} {params[k]}" for k in ("page", "offset", "start")
                 if isinstance(params.get(k), int)), "")
    log_event("Detail", f"{method} dimulai{page}")
    try:
        resp = action(url, *args, **kwargs)
    except Exception as exc:
        log_event("Peringatan", f"{method} gagal • {type(exc).__name__} • {time.perf_counter()-start:.2f} dtk")
        if debugging:
            debuglog.http(method, url, elapsed=time.perf_counter() - start, params=params, error=exc)
        raise
    code = resp.status_code
    log_event("Detail" if code == 200 else "Peringatan",
              f"{method} HTTP {code} • {time.perf_counter()-start:.2f} dtk")
    if debugging:
        debuglog.http(method, url, resp, time.perf_counter() - start, params=params)
    return resp


def report_issue(message: str):
    log_event("Peringatan", message)
    debuglog.write("issue", "warning", message=message)
    issues = _issues.get()
    if issues is not None and message not in issues:
        issues.append(message)


NO_RESULTS_RE = re.compile(
    r"tidak ada lowongan|tidak ditemukan|tidak ada hasil|tidak cocok dengan|"
    r"no jobs found|no matching jobs|0 jobs found|did not match any|no results found|"
    r"couldn.t find any|we couldn.t find", re.I)


def check_listing(portal: str, soup, first_page: bool, candidates: int, parsed: int) -> bool:
    """Bedakan nol hasil yang sah dari markup portal yang berubah.

    `candidates` adalah jumlah elemen kartu yang cocok dengan selektor, `parsed`
    jumlah kartu yang berhasil dibaca (termasuk duplikat). Kembalikan True bila
    halaman dilaporkan sebagai tidak dikenali, sehingga status portal menjadi
    Gagal/Parsial alih-alih "0 hasil".
    """
    if debuglog.enabled():
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        debuglog.write("parse", "debug" if parsed else "warning", source=portal,
                       first_page=first_page, candidates=candidates, parsed=parsed,
                       title=title[:200], no_results_text=bool(NO_RESULTS_RE.search(soup.get_text(" ", strip=True))))
    if parsed:
        return False
    if candidates:
        report_issue(f"Kartu lowongan {portal} tidak terbaca • struktur halaman kemungkinan berubah")
        _snapshot(portal, soup, candidates)
        return True
    if first_page and not NO_RESULTS_RE.search(soup.get_text(" ", strip=True)):
        report_issue(f"Halaman {portal} tidak memuat daftar yang dikenali • "
                     "struktur halaman kemungkinan berubah")
        _snapshot(portal, soup, candidates)
        return True
    return False


def _snapshot(portal, soup, candidates):
    """Simpan HTML mentah agar perubahan markup bisa diperiksa (hanya saat debug aktif)."""
    if debuglog.enabled():
        path = debuglog.snapshot(portal, str(soup))
        debuglog.write("parse_unrecognized", "error", source=portal, candidates=candidates,
                       snapshot=path, text=debuglog.text_snippet(soup.get_text(" ", strip=True), 800))


def pause(seconds=None):
    if seconds:
        log_event("Detail", f"Jeda {seconds:.1f} dtk")
    stop = _stop.get()
    if stop is not None:
        if stop.wait(seconds or 0):
            raise CancelledError("Dihentikan")
    elif seconds is not None:
        time.sleep(seconds)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
BASE_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
    "Connection": "keep-alive",
}

# Pastikan output konsol tidak crash dengan karakter non-latin (Windows cp1252)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def make_session(extra_headers: dict | None = None) -> requests.Session:
    session = requests.Session()
    session.headers.update(BASE_HEADERS)
    if extra_headers:
        session.headers.update(extra_headers)
    return session


def human_delay(base: float) -> None:
    if not isinstance(base, (int, float)) or not (0 <= base < float("inf")):
        raise ValueError("delay harus berupa angka non-negatif yang finite")
    if base == 0:
        return
    time.sleep(base * random.uniform(0.5, 1.5))


class Pacer:
    """Jeda antar-request dalam satu portal yang menyesuaikan diri.

    Mulai dari delay dasar. Setiap portal mengirim HTTP 429, jeda berikutnya
    dinaikkan dua kali lipat (maksimum MAX_PACE) agar kuota rate limit sempat
    pulih; setelah portal kembali normal, jeda diturunkan perlahan ke delay
    dasar. Ini mencegah 429 beruntun yang membuat satu portal gagal total.
    """

    MAX_PACE = 45.0
    RELAX_AFTER = 2  # jumlah request sukses beruntun sebelum jeda diturunkan

    def __init__(self, base: float):
        if not isinstance(base, (int, float)) or not (0 <= base < float("inf")):
            raise ValueError("delay harus berupa angka non-negatif yang finite")
        self.base = float(base)
        self.current = float(base)
        self._successes = 0

    def wait(self) -> None:
        if self.current <= 0:
            pause()
            return
        pause(self.current * random.uniform(0.8, 1.3))

    def penalize(self) -> None:
        self.current = min(max(self.current * 2.0, self.base), self.MAX_PACE)
        self._successes = 0

    def relax(self) -> None:
        self._successes += 1
        if self._successes >= self.RELAX_AFTER and self.current > self.base:
            self.current = max(self.base, self.current * 0.75)
            self._successes = 0


# Cache fingerprint TLS untuk portal ber-CurlCffi (lihat ImpersonatedSession).
FINGERPRINT_CACHE = Path(__file__).resolve().parent.parent / ".fingerprint_cache.json"


def load_cached_fingerprint(portal: str) -> str:
    """Fingerprint terakhir yang terbukti lolos untuk `portal` ("" bila tidak ada)."""
    try:
        return json.loads(FINGERPRINT_CACHE.read_text()).get(portal, "")
    except (OSError, ValueError):
        return ""


def save_cached_fingerprint(portal: str, fingerprint: str) -> None:
    try:
        try:
            data = json.loads(FINGERPRINT_CACHE.read_text())
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError):
            data = {}
        data[portal] = fingerprint
        FINGERPRINT_CACHE.write_text(json.dumps(data))
    except OSError:
        pass


class ImpersonatedSession:
    """Sesi curl_cffi yang otomatis ganti fingerprint saat Cloudflare 403.

    Urutan kandidat: fingerprint tersimpan di cache (jika ada), lalu primary,
    lalu kandidat cadangan. Ketika sebuah request kena 403, setiap kandidat
    lain dicoba satu kali; fingerprint pertama yang lolos dipakai untuk sisa
    run dan disimpan ke cache agar run berikutnya langsung memakainya.
    """

    def __init__(self, portal: str, primary: str, candidates: list[str]):
        self.portal = portal
        order: list[str] = []
        for fp in (load_cached_fingerprint(portal), primary, *candidates):
            if fp and fp not in order:
                order.append(fp)
        self._order = order
        self.fingerprint = order[0]
        self._session = None

    def _new(self, fingerprint: str):
        from curl_cffi import requests as creq
        return creq.Session(impersonate=fingerprint)

    def _ensure_session(self):
        if self._session is None:
            self._session = self._new(self.fingerprint)
        return self._session

    def get(self, url: str, **kwargs):
        session = self._ensure_session()
        resp = request(session.get, url, **kwargs)
        if resp.status_code != 403 or self.portal == "jobstreet":
            return resp
        return self._rotate(url, kwargs, resp)

    def _rotate(self, url: str, kwargs: dict, blocked_resp):
        for fp in self._order:
            if fp == self.fingerprint:
                continue
            try:
                candidate = self._new(fp)
                resp = request(candidate.get, url, **kwargs)
            except Exception:
                continue
            if resp.status_code >= 400:
                # 401/403/429 dll. bukan tanda lolos: jangan dipakai dan jangan disimpan ke cache.
                candidate.close()
                continue
            old = self.fingerprint
            self._session.close()
            self._session = candidate
            self.fingerprint = fp
            save_cached_fingerprint(self.portal, fp)
            print(f"    [i] {self.portal}: fingerprint '{old}' ditolak Cloudflare, "
                  f"berhasil dengan '{fp}' (disimpan ke cache)", flush=True)
            return resp
        print(f"    [!] {self.portal}: {len(self._order) - 1} fingerprint cadangan "
              f"juga ditolak Cloudflare", flush=True)
        return blocked_resp

    def close(self):
        if self._session is not None:
            self._session.close()
            self._session = None


def is_retryable_status(status_code: int) -> bool:
    return status_code in RETRYABLE_STATUSES


def retry_after(response):
    """Berapa detik server meminta klien menunggu, tanpa pemotongan."""
    raw = response.headers.get("Retry-After") if response is not None else None
    wait = None
    if raw:
        try:
            wait = float(raw)
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(raw)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                wait = (retry_at - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                pass
    return max(wait, 0.0) if wait is not None and wait < float("inf") else None


def retry_delay(response, attempt: int) -> float:
    """Hitung backoff aman, dengan menghormati Retry-After bila tersedia."""
    log_event("Peringatan", f"Permintaan akan diulang • percobaan {attempt + 1}/{MAX_RETRIES}")
    wait = retry_after(response)
    if wait is not None:
        return min(max(wait, 0.0), MAX_RETRY_WAIT)

    if response is not None and response.status_code == 429:
        # Rate limit butuh waktu lebih lama untuk pulih daripada error server.
        upper = min(8.0 * (2 ** (attempt - 1)), 60.0)
    else:
        upper = min(5.0 * (2 ** (attempt - 1)), 30.0)
    return random.uniform(upper / 2, upper)


def http_get(session: requests.Session, url: str, params: dict | None = None,
             timeout: int = 30, headers: dict | None = None,
             pacer: "Pacer | None" = None, missing_ok: bool = False) -> requests.Response | None:
    """GET dengan retry hanya untuk gangguan sementara dan rate limit.

    Bila `pacer` diberikan, HTTP 429 menaikkan jeda portal via pacer.penalize()
    dan HTTP 200 menurunkannya kembali via pacer.relax().
    """
    for attempt in range(1, MAX_RETRIES + 1):
        pause()
        try:
            resp = request(session.get, url, params=params, timeout=timeout, headers=headers)
            if resp.status_code == 200:
                if pacer:
                    pacer.relax()
                return resp
            if resp.status_code == 429 and pacer:
                pacer.penalize()
            if missing_ok and resp.status_code in (404, 410):
                log_event("Detail", f"HTTP {resp.status_code} • halaman tidak ada, hasil sudah habis")
                return None
            if not is_retryable_status(resp.status_code):
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] HTTP {resp.status_code}: {url[:70]}", file=sys.stderr)
                return None
            if attempt == MAX_RETRIES:
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] HTTP {resp.status_code}: {url[:70]} "
                      f"(gagal setelah {MAX_RETRIES} percobaan)", file=sys.stderr)
                return None
            wait = retry_delay(resp, attempt)
            print(f"    [!] HTTP {resp.status_code}: {url[:70]} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)",
                  file=sys.stderr)
            pause(wait)
        except requests.RequestException as exc:
            if attempt == MAX_RETRIES:
                report_issue(f"Gagal terhubung ({type(exc).__name__})")
                print(f"    [!] Error jaringan: {exc} "
                      f"(gagal setelah {MAX_RETRIES} percobaan)", file=sys.stderr)
                return None
            wait = retry_delay(None, attempt)
            print(f"    [!] Error jaringan: {exc} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)",
                  file=sys.stderr)
            pause(wait)
    return None


_TAG_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)


def strip_html(html: str) -> str:
    """Ubah HTML mentah menjadi teks bersih."""
    if not html:
        return ""
    html = _TAG_RE.sub(" ", html)
    html = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
    html = re.sub(r"</(p|div|li|h[1-6]|tr)>", "\n", html, flags=re.I)
    text = BeautifulSoup(html, "lxml").get_text()
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def new_job(source: str, **kwargs) -> dict:
    """Buat dict lowongan dengan skema seragam untuk semua portal."""
    job = dict.fromkeys(FIELDS, "")
    job["source"] = source
    job["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for key, value in kwargs.items():
        if key in job and value is not None:
            job[key] = str(value).strip() if isinstance(value, str) else value
    return job


def matches_keywords(job: dict, keywords: str,
                     mode: str = "any") -> bool:
    """Filter kata kunci untuk API tanpa pencarian server-side.
    mode 'any': cukup satu kata cocok di judul/perusahaan/lokasi/tag.
    mode 'all': semua kata harus ada."""
    if not keywords:
        return True
    hay = " ".join([
        job.get("title", ""), job.get("company", ""),
        job.get("location", ""), job.get("tags", ""),
    ]).lower()
    words = [w.lower() for w in keywords.split()]
    return any(w in hay for w in words) if mode == "any" else \
        all(w in hay for w in words)
