"""Scraper Indeed Indonesia via curl_cffi (impersonasi fingerprint TLS browser).

Cloudflare Indeed memfilter fingerprint TLS/HTTP2; curl_cffi meniru handshake
browser asli sehingga request diterima tanpa browser sungguhan.
"""
from contextlib import closing
import re
from urllib.parse import parse_qs, urlencode, urlsplit

from bs4 import BeautifulSoup
from .details import job_posting, merge_detail
from .common import (
    MAX_RETRIES,
    pause,
    report_issue,
    ImpersonatedSession,
    Pacer,
    check_listing,
    is_retryable_status,
    new_job,
    retry_delay,
)

BASE = "https://id.indeed.com"
SEARCH_URL = BASE + "/jobs"
# id.indeed.com menantang fingerprint Chrome dengan 403 Cloudflare; bila
# fingerprint aktif mulai ditolak, kandidat lain dicoba otomatis lewat
# ImpersonatedSession.
IMPERSONATE = "firefox133"
FINGERPRINT_CANDIDATES = ["firefox144", "firefox147", "safari184"]
DATE_RE = re.compile(
    r"(\d+\s*\S*\s*(?:hari|jam|menit)\s*yang lalu|\d+\+?\s*days?\s*ago|"
    r"Just posted|Baru saja|Hari ini|Today)", re.I)


def _session():
    return ImpersonatedSession("indeed", IMPERSONATE, FINGERPRINT_CANDIDATES)


def _get(session, url, params=None, pacer=None):
    from curl_cffi.requests.exceptions import RequestException

    for attempt in range(1, MAX_RETRIES + 1):
        pause()
        try:
            resp = session.get(url, params=params, timeout=40,
                               headers={"Accept-Language": "id-ID,id;q=0.9,en;q=0.8"})
            if resp.status_code == 200:
                if pacer:
                    pacer.relax()
                return resp
            if resp.status_code == 403 and resp.headers.get("cf-mitigated") == "challenge":
                report_issue("HTTP 403")
                print("    [!] Indeed 403: Cloudflare challenge menolak fingerprint.",
                      flush=True)
                return None
            if resp.status_code == 429 and pacer:
                pacer.penalize()
            if not is_retryable_status(resp.status_code):
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] Indeed HTTP {resp.status_code}", flush=True)
                return None
            if attempt == MAX_RETRIES:
                report_issue(f"HTTP {resp.status_code}")
                print(f"    [!] Indeed HTTP {resp.status_code} "
                      f"setelah {MAX_RETRIES} percobaan", flush=True)
                return None
            wait = retry_delay(resp, attempt)
            print(f"    [!] Indeed HTTP {resp.status_code} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)", flush=True)
            pause(wait)
        except RequestException as exc:
            if attempt == MAX_RETRIES:
                report_issue(f"Gagal terhubung ({type(exc).__name__})")
                print(f"    [!] Error Indeed: {str(exc)[:70]}", flush=True)
                return None
            wait = retry_delay(None, attempt)
            print(f"    [!] Error: {str(exc)[:70]} "
                  f"(percobaan {attempt}/{MAX_RETRIES}, tunggu {wait:.1f}s)", flush=True)
            pause(wait)
    return None


TITLE_SELECTOR = '[data-testid="job-title"], a.jcs-JobTitle, h2.jobTitle, a[data-jk]'


def _cards(soup):
    """Kartu lowongan; selektor cadangan bila kelas job_seen_beacon berubah."""
    cards = soup.select("div.job_seen_beacon")
    if not cards:
        cards = [el for el in soup.select("div.cardOutline, td.resultContent, li")
                 if el.select_one(TITLE_SELECTOR)]
    return cards


def _parse_card(card) -> dict | None:
    title_el = card.select_one(TITLE_SELECTOR)
    if not title_el:
        return None
    link = title_el.select_one("a") or title_el
    query = parse_qs(urlsplit(link.get("href", "")).query)
    jk = link.get("data-jk") or query.get("jk", [""])[0]
    if not jk:
        return None

    company_el = card.select_one('[data-testid="company-name"]')
    loc_el = card.select_one('[data-testid="text-location"]')
    salary_el = card.select_one("[class*='salary-snippet-container']")
    if not salary_el:
        salary_el = next((el for el in card.select("[data-testid='attribute_snippet_testid']")
                          if re.search(r"(?:Rp\.?|IDR|\$)\s*\d", el.get_text(), re.I)), None)
    snippet_el = card.select_one("[class*='job-snippet']")

    # tanggal posting: teks bebas dalam kartu ("3 hari yang lalu", dll)
    posted_text = ""
    m = DATE_RE.search(card.get_text(" ", strip=True))
    if m:
        posted_text = m.group(0)

    return new_job(
        "indeed",
        job_id=jk,
        title=title_el.get_text(strip=True),
        company=company_el.get_text(strip=True) if company_el else "",
        location=loc_el.get_text(strip=True) if loc_el else "",
        posted_text=posted_text,
        salary=salary_el.get_text(" ", strip=True) if salary_el else "",
        url=f"{BASE}/viewjob?" + urlencode({"jk": jk}),
        description=snippet_el.get_text(" ", strip=True) if snippet_el else "",
    )


def _fetch_detail(session, job_id, pacer=None):
    url = f"{BASE}/viewjob?" + urlencode({"jk": job_id})
    detail = _get(session, url, pacer=pacer)
    if not detail:
        return {}
    page_soup = BeautifulSoup(detail.text, "lxml")
    extra = job_posting(page_soup)
    desc = page_soup.select_one("#jobDescriptionText")
    if desc:
        extra["description"] = desc.get_text("\n", strip=True)
    return extra


def scrape(keywords: str = "", location: str = "", pages: int = 1,
           details: bool = False, delay: float = 3.0,
           posted_within: str = "", work_type: str = "",
           on_progress=None) -> list[dict]:
    with closing(_session()) as session:
        pacer = Pacer(delay)
        jobs: list[dict] = []
        seen: set[str] = set()
        total_estimate = max(pages * 15, 15)
        done = 0

        for page in range(pages):
            params = {"q": keywords}
            if location:
                params["l"] = location
            if page:
                params["start"] = page * 10

            resp = _get(session, SEARCH_URL, params=params, pacer=pacer)
            if not resp:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            got_any = False
            cards = _cards(soup)
            parsed = 0

            for card in cards:
                job = _parse_card(card)
                if not job:
                    continue
                parsed += 1
                if job["job_id"] in seen:
                    continue
                seen.add(job["job_id"])
                if details:
                    pacer.wait()
                    merge_detail(job, _fetch_detail(session, job["job_id"], pacer=pacer))
                jobs.append(job)
                got_any = True
                done += 1
                if on_progress:
                    on_progress(done, total_estimate)

            if check_listing("Indeed", soup, page == 0, len(cards), parsed) or not got_any:
                break
            if page + 1 < pages:
                pacer.wait()

    return jobs


SOURCE = {
    "name": "indeed",
    "label": "Indeed Indonesia",
    "uses_location": True,
    "supports_details": True,
}
