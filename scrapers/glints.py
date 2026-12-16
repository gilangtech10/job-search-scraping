"""Scraper Glints (glints.com) via GraphQL gateway internal.

Endpoint `/api/v2/graphql` dipakai frontend glints.com untuk pencarian
lowongan. Server membatasi `pageSize` hingga 50 dan, untuk akses tanpa login,
menolak halaman kedua dengan `NO_PERMISSION` (diverifikasi Desember 2026).
Scraper tetap meminta halaman berikutnya selama server mengizinkan, lalu
berhenti dengan pemberitahuan yang jelas saat batas tercapai.

Tanpa cookie `deviceid` dari halaman glints.com, API hanya mengembalikan
segelintir lowongan (4 alih-alih 50), sehingga sesi selalu di-warmup dulu.
"""
from contextlib import closing
import json
from bs4 import BeautifulSoup
from .details import job_posting, merge_detail, plain, salary_fields

import requests

from .common import (
    MAX_RETRIES,
    log_event,
    pause,
    report_issue,
    request,
    Pacer,
    is_retryable_status,
    make_session,
    new_job,
    retry_delay,
)

API_URL = "https://glints.com/api/v2/graphql"
WARMUP_URL = "https://glints.com/id/lowongan-kerja"
PAGE_SIZE = 30      # perkiraan hasil per "halaman" pada opsi pengguna
MAX_PAGE_SIZE = 50  # pageSize terbesar yang diterima API
ANON_MAX = MAX_PAGE_SIZE
# Diset setelah server menolak halaman lanjutan, agar pencarian berikutnya dalam
# proses yang sama tidak mengirim permintaan yang pasti ditolak.
_paging_denied = False

QUERY = """
  query searchJobsV3($data: JobSearchConditionInput!) {
    searchJobsV3(data: $data) {
      jobsInPage {
        id title workArrangementOption createdAt type
        company { name industry { name } }
        city { name }
        salaries { salaryMode maxAmount minAmount CurrencyCode }
        location { formattedName parent { formattedName } parents { name level } }
        skills { skill { name } }
      }
    }
  }
"""

EMP_TYPE_MAP = {
    "FULL_TIME": "Full-time", "PART_TIME": "Part-time",
    "CONTRACT": "Contract", "INTERNSHIP": "Internship",
    "TEMPORARY": "Temporary", "FREELANCE": "Freelance",
    "PROBATION": "Probation", "NEW_GRAD": "Fresh Grad",
}
ARRANGE_MAP = {"ONSITE": "On-site", "HYBRID": "Hybrid", "REMOTE": "Remote"}
MODE_MAP = {"MONTH": "/bulan", "HOUR": "/jam", "DAY": "/hari",
            "WEEK": "/minggu", "YEAR": "/tahun"}


def _job_session() -> requests.Session:
    return make_session()


def _warmup(session: requests.Session) -> None:
    try:
        request(session.get, WARMUP_URL, timeout=10)
    except requests.RequestException:
        pass


class PagingDenied(Exception):
    """Server menolak halaman lanjutan untuk sesi tanpa login."""


def _denied(resp) -> bool:
    if resp.status_code in (401, 403):
        return True
    try:
        errors = resp.json().get("errors") or []
    except (ValueError, AttributeError):
        return False
    return any(((e or {}).get("extensions") or {}).get("code") in ("NO_PERMISSION", "UNAUTHENTICATED")
               for e in errors if isinstance(e, dict))


def _search(session, keywords: str, page_size: int, pacer=None, page: int = 1):
    payload = {
        "operationName": "searchJobsV3",
        "variables": {"data": {
            "SearchTerm": [keywords] if keywords else [],
            "CountryCode": ["ID"],
            "pageSize": page_size,
            "page": page,
            "includeExternalJobs": True,
        }},
        "query": QUERY,
    }
    headers = {
        "Accept": "application/json",
        "Origin": "https://glints.com",
        "Referer": WARMUP_URL,
    }
    warmed_up = False
    for attempt in range(1, MAX_RETRIES + 1):
        pause()
        try:
            resp = request(session.post, API_URL, json=payload, headers=headers,
                                 timeout=30)
            if page > 1 and _denied(resp):
                # Bukan gangguan: batas akses tanpa login. Jangan diulang.
                raise PagingDenied()
            if resp.status_code == 200:
                if pacer:
                    pacer.relax()
                return resp
            if resp.status_code == 429 and pacer:
                pacer.penalize()
            if resp.status_code in (401, 403) and not warmed_up:
                warmed_up = True
                _warmup(session)
                continue
            if not is_retryable_status(resp.status_code):
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] Glints HTTP {resp.status_code}", flush=True)
                return None
            if attempt == MAX_RETRIES:
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] Glints HTTP {resp.status_code} "
                      f"setelah {MAX_RETRIES} percobaan", flush=True)
                return None
            wait = retry_delay(resp, attempt)
            print(f"    [!] Glints HTTP {resp.status_code} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)",
                  flush=True)
            pause(wait)
        except requests.RequestException as exc:
            if attempt == MAX_RETRIES:
                report_issue(f"Gagal terhubung ({type(exc).__name__})")
                print(f"    [!] Error Glints: {str(exc)[:70]}", flush=True)
                return None
            wait = retry_delay(None, attempt)
            print(f"    [!] Error: {str(exc)[:70]} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)",
                  flush=True)
            pause(wait)
    return None


def _salary(item: dict) -> str:
    for sal in (item.get("salaries") or []):
        lo, hi = sal.get("minAmount"), sal.get("maxAmount")
        if not lo and not hi:
            continue
        fmt = lambda v: f"{int(v):,}".replace(",", ".")
        cur = sal.get("CurrencyCode") or "IDR"
        if lo and hi:
            text = f"{cur} {fmt(lo)} - {fmt(hi)}"
        elif lo:
            text = f"{cur} {fmt(lo)}+"
        else:
            text = f"{cur} <= {fmt(hi)}"
        return text + MODE_MAP.get(sal.get("salaryMode") or "", "")
    return ""


def _location(item: dict) -> str:
    """Kecamatan beserta kota dan provinsi, misalnya "Tanah Abang, Jakarta Pusat, DKI Jakarta".

    API hanya mengisi `formattedName` dengan tingkat terendah (sering kecamatan),
    sementara `parent` kosong. Hierarki lengkap ada di `parents`; level 1 (negara)
    dilewati.
    """
    loc = item.get("location") or {}
    parts = []
    if loc.get("formattedName"):
        parts.append(loc["formattedName"])
    ancestors = [p for p in loc.get("parents") or [] if isinstance(p, dict) and p.get("name")]
    for anc in sorted(ancestors, key=lambda p: -(p.get("level") or 0)):
        if (anc.get("level") or 0) > 1 and anc["name"] not in parts:
            parts.append(anc["name"])
    parent = loc.get("parent") or {}
    if not ancestors and parent.get("formattedName"):
        parts.append(parent["formattedName"])
    if not parts:
        city = item.get("city") or {}
        if city.get("name"):
            parts.append(city["name"])
    return ", ".join(parts)


def _employment_type(item: dict) -> str:
    parts = []
    emp = EMP_TYPE_MAP.get((item.get("type") or "").upper(),
                           item.get("type"))
    if emp:
        parts.append(emp)
    return ", ".join(parts)


def _tags(item: dict) -> str:
    tags = [(s.get("skill") or {}).get("name")
            for s in (item.get("skills") or [])]
    tags = [t for t in tags if t]
    if item.get("isHot"):
        tags.append("Hot")
    return ", ".join(tags)


def _fetch_detail(session, job_id: str, pacer=None) -> dict:
    pause()
    try:
        resp = request(session.get, f"https://glints.com/id/jobs/{job_id}", timeout=30)
    except requests.RequestException as exc:
        report_issue(f"Gagal mengambil detail ({type(exc).__name__})")
        return {}
    if resp.status_code != 200:
        report_issue(f"HTTP {resp.status_code}")
        return {}
    soup = BeautifulSoup(resp.text, "lxml")
    extra = job_posting(soup)
    script = soup.select_one("script#__NEXT_DATA__")
    if not script:
        return extra
    try:
        payload = json.loads(script.string or "")
        data = payload["props"]["pageProps"]["initialData"]["data"]
        extra.setdefault("education", plain(data.get("educationLevel")))
        lo, hi = data.get("minYearsOfExperience"), data.get("maxYearsOfExperience")
        if lo is not None and hi is not None:
            extra.setdefault("experience", f"{lo}–{hi} tahun")
        elif lo is not None:
            extra.setdefault("experience", f"Minimal {lo} tahun")
        raw = data.get("descriptionJsonString") or "{}"
        lines = [b.get("text") for b in json.loads(raw).get("blocks", [])]
        extra.setdefault("description", "\n".join(filter(None, lines)))
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    return extra


def _items(resp):
    """Daftar lowongan dari respons, atau None bila formatnya tidak dikenali."""
    try:
        payload = resp.json()
        if payload.get("errors"):
            report_issue("Kesalahan GraphQL Glints")
            print("    [!] Glints GraphQL mengembalikan error", flush=True)
            return None
        result = (payload.get("data") or {}).get("searchJobsV3")
        items = result.get("jobsInPage")
        if not isinstance(items, list):
            raise ValueError()
        return items
    except (ValueError, AttributeError):
        report_issue("Format respons Glints tidak dikenali")
        return None


def _limit_notice(count: int) -> None:
    message = (f"Glints tanpa login membatasi hasil hingga {count} lowongan per kata kunci. "
               "Halaman tambahan tidak menambah hasil.")
    log_event("Peringatan", message)
    print(f"    [i] {message}", flush=True)


def scrape(keywords: str = "", location: str = "", pages: int = 1,
           details: bool = False, delay: float = 3.0,
           posted_within: str = "", work_type: str = "",
           on_progress=None) -> list[dict]:
    global _paging_denied
    if pages <= 0:
        return []

    with closing(_job_session()) as session:
        pacer = Pacer(delay)
        target = pages * PAGE_SIZE
        page_size = min(target, MAX_PAGE_SIZE)
        jobs: list[dict] = []
        seen: set[str] = set()
        page = 1
        _warmup(session)

        while len(jobs) < target:
            try:
                resp = _search(session, keywords, page_size, pacer=pacer, page=page)
            except PagingDenied:
                _paging_denied = True
                _limit_notice(len(jobs))
                break
            if not resp:
                break
            items = _items(resp)
            if items is None:
                break

            fresh = 0
            for item in items:
                jid = item.get("id") or ""
                if not jid or jid in seen:
                    continue
                seen.add(jid)
                fresh += 1
                job = _build_job(item, jid)
                if details:
                    pacer.wait()
                    merge_detail(job, _fetch_detail(session, jid))
                jobs.append(job)
                if on_progress:
                    on_progress(len(jobs), max(target, len(jobs)))
                if len(jobs) >= target:
                    break

            # Halaman tidak penuh, atau server mengulang halaman yang sama.
            if len(items) < page_size or not fresh or len(jobs) >= target:
                break
            if _paging_denied:
                _limit_notice(len(jobs))
                break
            page += 1
            pacer.wait()

    return jobs


def _build_job(item: dict, jid: str) -> dict:
    sal = next((s for s in item.get("salaries") or []
                if s.get("minAmount") or s.get("maxAmount")), {})
    job = new_job(
        "glints",
        job_id=jid,
        title=item.get("title", ""),
        company=((item.get("company") or {}).get("name")) or "",
        location=_location(item),
        posted_date=(item.get("createdAt") or "")[:10],
        employment_type=_employment_type(item),
        work_arrangement=ARRANGE_MAP.get((item.get("workArrangementOption") or "").upper(), ""),
        skills=plain([s.get("skill") for s in item.get("skills") or []]),
        **salary_fields(sal.get("minAmount"), sal.get("maxAmount"),
                        sal.get("CurrencyCode") or "IDR", sal.get("salaryMode")),
        industry=(((item.get("company") or {}).get("industry") or {})
                  .get("name")) or "",
        salary=_salary(item),
        url=f"https://glints.com/id/jobs/{jid}",
    )
    job["tags"] = _tags(item)
    return job


SOURCE = {
    "name": "glints",
    "label": "Glints (Indonesia)",
    "uses_location": False,
    "supports_details": True,
}
