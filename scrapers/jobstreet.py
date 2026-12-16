"""JobStreet Indonesia. Batasi permintaan saat akses ditolak atau dibatasi."""
import math
import time
from contextlib import closing
from concurrent.futures import CancelledError
import re

from bs4 import BeautifulSoup
from .details import job_posting, merge_detail
from .location import REMOTE, query_term
from .common import (
    MAX_RETRIES,
    pause,
    report_issue,
    ImpersonatedSession,
    Pacer,
    check_listing,
    is_retryable_status,
    new_job,
    retry_delay as _backoff,
    retry_after,
    log_event,
)

BASE = "https://id.jobstreet.com"
SEARCH_URL = BASE + "/id/{slug}-jobs"
DETAIL_URL = BASE + "/id/job/{job_id}"
_resume_at = 0.0
_last_status = 0


def _session():
    return ImpersonatedSession("jobstreet", "safari184", [])


def cooldown():
    return max(0, math.ceil(_resume_at - time.monotonic()))


def _defer(code, seconds, reason=""):
    global _resume_at, _last_status
    _resume_at = time.monotonic() + seconds
    _last_status = code
    reason = reason or ("akses ditolak" if code == 403 else "permintaan dibatasi")
    report_issue(f"HTTP {code} • {reason}. Coba lagi setelah {math.ceil(seconds)} detik.")


def _challenged(resp) -> bool:
    """Cloudflare meminta verifikasi browser; percobaan ulang otomatis tidak akan lolos."""
    return str(resp.headers.get("cf-mitigated", "")).lower() == "challenge"


def retry_delay(response, attempt):
    if response is not None and response.status_code == 429:
        return retry_after(response) or 30.0
    return _backoff(response, attempt)


def _get(session, url, params=None, pacer=None):
    from curl_cffi.requests.exceptions import RequestException

    remaining = cooldown()
    if remaining:
        report_issue(f"HTTP {_last_status} • JobStreet dijeda {remaining} detik lagi")
        return None
    for attempt in range(1, MAX_RETRIES + 1):
        pause()
        try:
            resp = session.get(url, params=params, timeout=30,
                               headers={"Accept-Language": "en-US,en;q=0.9,id;q=0.8"})
            if resp.status_code == 200:
                if pacer:
                    pacer.relax()
                return resp
            if resp.status_code in (403, 429):
                requested = retry_after(resp) or 0
                if resp.status_code == 429 and pacer:
                    pacer.penalize()
                if _challenged(resp):
                    # Jangan menunggu lalu mengulang: tantangan tidak bisa dilewati tanpa
                    # peramban, dan jeda 30 detik hanya menahan selesainya pencarian.
                    _defer(resp.status_code, max(requested, 120),
                           "JobStreet meminta verifikasi peramban (Cloudflare)")
                    return None
                if resp.status_code == 403 or attempt > 1 or requested > 60:
                    _defer(resp.status_code, max(requested, 120))
                    return None
                # Hanya satu percobaan ulang pada 429. Hindari loop panjang
                # ketika server sudah membatasi akses.
                wait = requested or retry_delay(resp, attempt)
                log_event("Peringatan", f"JobStreet dibatasi • satu percobaan ulang setelah {wait:.0f} detik")
                try:
                    pause(wait)
                except CancelledError:
                    _defer(429, wait)
                    raise
                continue
            if not is_retryable_status(resp.status_code):
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] JobStreet HTTP {resp.status_code}", flush=True)
                return None
            if attempt == MAX_RETRIES:
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] JobStreet HTTP {resp.status_code} "
                      f"setelah {MAX_RETRIES} percobaan", flush=True)
                return None
            wait = retry_delay(resp, attempt)
            print(f"    [!] JobStreet HTTP {resp.status_code} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)", flush=True)
            pause(wait)
        except RequestException as exc:
            if attempt == MAX_RETRIES:
                report_issue(f"Gagal terhubung ({type(exc).__name__})")
                print(f"    [!] Error JobStreet: {str(exc)[:70]}", flush=True)
                return None
            wait = retry_delay(None, attempt)
            print(f"    [!] Error: {str(exc)[:70]} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)", flush=True)
            pause(wait)
    return None


def _slug(keywords: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", keywords.lower()).strip("-")
    return slug or "semua-pekerjaan"


def _where(location: str) -> str:
    """Segmen lokasi JobStreet (mis. "Jakarta-Selatan"); "" berarti seluruh Indonesia.

    Lokasi dinormalisasi dulu memakai alias filter lokasi (South Jakarta → jakarta
    selatan, Jogja → yogyakarta) agar dikenali JobStreet.
    """
    term = query_term(location)
    if not term or term in REMOTE:
        return ""
    return "-".join(word.capitalize() for word in term.split())


def _search_url(slug: str, where: str) -> str:
    url = SEARCH_URL.format(slug=slug)
    return f"{url}/in-{where}" if where else url


def _cards(soup):
    cards = soup.select('article[data-automation="normalJob"], article[data-job-id]')
    return cards or [a for a in soup.select('article') if a.select_one('[data-automation="jobTitle"]')]


def _unknown_location(resp, cards) -> bool:
    """Lokasi yang dikenali JobStreet memuat whereId; yang tidak dikenali memberi 0 hasil."""
    return not cards and '"whereId"' not in (resp.text or "")


def _parse_card(card) -> dict | None:
    title_el = card.select_one('[data-automation="jobTitle"]')
    if not title_el:
        return None

    company_el = card.select_one('[data-automation="jobCompany"]')
    location_el = card.select_one('[data-automation="jobLocation"]')
    date_el = card.select_one('[data-automation="jobListingDate"]')
    teaser_el = card.select_one('[data-automation="jobShortDescription"]')
    salary_el = card.select_one('[data-automation="jobSalary"]')
    classif_el = card.select_one('[data-automation="jobClassification"]')

    href = title_el.get("href", "").split("?")[0]
    if href.startswith("/"):
        href = BASE + href

    # tanggal listing kadang memuat teks tambahan seperti "Segera ditutup"
    listed = date_el.get_text(" ", strip=True) if date_el else ""
    listed = re.sub(r"\s*[•·]\s*", " | ", listed)

    return new_job(
        "jobstreet",
        job_id=card.get("data-job-id") or next(iter(re.findall(r"/job/(\d+)", href)), ""),
        title=title_el.get_text(strip=True),
        company=company_el.get_text(strip=True) if company_el else "",
        location=location_el.get_text(strip=True) if location_el else "",
        posted_text=listed,
        employment_type="",
        industry=classif_el.get_text(" ", strip=True).strip("() ") if classif_el else "",
        salary=salary_el.get_text(strip=True) if salary_el else "",
        url=href,
        description=teaser_el.get_text(" ", strip=True) if teaser_el else "",
    )


def _fetch_detail(session, job_id: str, pacer=None) -> dict:
    resp = _get(session, DETAIL_URL.format(job_id=job_id), pacer=pacer)
    if not resp:
        return {}
    soup = BeautifulSoup(resp.text, "lxml")
    ad = soup.select_one('[data-automation="jobAdDetails"]') or \
         soup.select_one('article')
    extra = job_posting(soup)
    if ad and "description" not in extra:
        extra["description"] = ad.get_text("\n", strip=True)
    return extra


def scrape(keywords: str = "", location: str = "", pages: int = 1,
           details: bool = False, delay: float = 3.0,
           posted_within: str = "", work_type: str = "",
           on_progress=None) -> list[dict]:
    with closing(_session()) as session:
        pacer = Pacer(max(delay, 7.5) if delay else 0)
        slug = _slug(keywords)
        # Lokasi dikirim ke JobStreet agar setiap halaman berisi lowongan yang relevan
        # (lebih sedikit permintaan terbuang). Hasil tetap disaring ulang di klien
        # karena JobStreet ikut menyertakan area sekitar.
        where = _where(location)
        jobs: list[dict] = []
        seen: set[str] = set()
        total_estimate = max(pages * 30, 30)
        done = 0

        for page in range(1, pages + 1):
            resp = _get(session, _search_url(slug, where), params={"page": page},
                        pacer=pacer)
            if not resp:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            cards = _cards(soup)
            if page == 1 and where and _unknown_location(resp, cards):
                log_event("Info", f"Lokasi {where.replace('-', ' ')} tidak dikenali JobStreet • "
                                  "mencari di seluruh Indonesia lalu menyaring hasilnya")
                where = ""
                pacer.wait()
                resp = _get(session, _search_url(slug, where), params={"page": page}, pacer=pacer)
                if not resp:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = _cards(soup)
            got_any = False
            parsed = 0
            for card in cards:
                job = _parse_card(card)
                if not job:
                    continue
                parsed += 1
                if (job["job_id"] or job["url"]) in seen:
                    continue
                seen.add(job["job_id"] or job["url"])
                jobs.append(job)
                got_any = True
                done += 1
                if on_progress:
                    on_progress(done, total_estimate)

                if details and job["job_id"] and not cooldown():
                    pacer.wait()
                    merge_detail(job, _fetch_detail(session, job["job_id"], pacer=pacer))
                    if on_progress:
                        on_progress(done, total_estimate, suffix=" (+detail)")

            if check_listing("JobStreet", soup, page == 1, len(cards), parsed):
                break
            if not got_any or cooldown():
                break
            if page < pages:
                pacer.wait()

    return jobs


SOURCE = {
    "name": "jobstreet",
    "label": "JobStreet Indonesia",
    "uses_location": False,
    "supports_details": True,
}
