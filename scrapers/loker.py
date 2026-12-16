"""Scraper Loker.id (portal lowongan Indonesia)."""
from contextlib import closing
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .details import job_posting, merge_detail
from .common import Pacer, check_listing, http_get, make_session, new_job

SEARCH_URL = "https://www.loker.id/cari-lowongan-kerja"
BASE = "https://www.loker.id"


def _parse_card(card) -> dict | None:
    link_tag = card.select_one("a[href$='.html']")
    title_tag = card.select_one("h3") or card.select_one("h2")
    if not link_tag or not title_tag:
        return None

    company_tag = card.select_one("span.text-secondary-600")
    location_tag = card.select_one("span[translate='no']")

    href = urljoin(BASE, link_tag.get("href", ""))
    parsed = urlparse(href)
    if parsed.scheme != "https" or parsed.hostname not in {"loker.id", "www.loker.id"}:
        return None

    return new_job(
        "loker",
        job_id=card.get("data-id", ""),
        title=title_tag.get_text(strip=True),
        company=company_tag.get_text(strip=True) if company_tag else "",
        location=location_tag.get_text(strip=True) if location_tag else "",
        url=href,
    )


def _cards(soup):
    """Kartu lowongan; cadangan berupa <article> apa pun yang memuat tautan iklan."""
    cards = soup.select("article.card")
    if not cards:
        cards = [a for a in soup.select("article")
                 if a.select_one("a[href$='.html']") and a.select_one("h2, h3")]
    return cards


def _fetch_detail(session, url: str, pacer=None) -> dict:
    resp = http_get(session, url, pacer=pacer)
    if not resp:
        return {}
    soup = BeautifulSoup(resp.text, "lxml")
    extra = job_posting(soup)
    main = soup.select_one("main")
    if not main or extra.get("description"):
        return extra
    # buang breadcrumb & tombol agar deskripsi lebih bersih
    for noise in main.select("nav, button, a"):
        noise.decompose()
    text = main.get_text("\n", strip=True)
    lines = [ln for ln in text.splitlines() if len(ln) > 2]
    extra["description"] = "\n".join(lines)
    return extra


def scrape(keywords: str = "", location: str = "", pages: int = 1,
           details: bool = False, delay: float = 3.0,
           posted_within: str = "", work_type: str = "",
           on_progress=None) -> list[dict]:
    with closing(make_session()) as session:
        pacer = Pacer(delay)
        jobs: list[dict] = []
        seen: set[str] = set()
        total_estimate = pages * 21
        done = 0

        for page in range(1, pages + 1):
            # Loker.id mengabaikan ?page=N; halaman berikutnya ada di /page/N.
            url = SEARCH_URL if page == 1 else f"{SEARCH_URL}/page/{page}"
            # Halaman di luar jumlah hasil dijawab 404: itu akhir hasil, bukan kegagalan.
            resp = http_get(session, url, params={"q": keywords}, pacer=pacer, missing_ok=page > 1)
            if not resp:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            last = re.search(r'"last_page"\s*:\s*(\d+)', resp.text)
            last_page = int(last.group(1)) if last else pages
            got_any = False
            cards = _cards(soup)
            parsed = 0
            for card in cards:
                job = _parse_card(card)
                if not job:
                    continue
                parsed += 1
                if job["url"] in seen:
                    continue
                seen.add(job["url"])
                jobs.append(job)
                got_any = True
                done += 1
                if on_progress:
                    on_progress(done, total_estimate)

                if details:
                    pacer.wait()
                    merge_detail(job, _fetch_detail(session, job["url"], pacer=pacer))
                    if on_progress:
                        on_progress(done, total_estimate, suffix=" (+detail)")

            if check_listing("Loker.id", soup, page == 1, len(cards), parsed) or not got_any:
                break
            if page >= last_page:
                break
            if page < pages:
                pacer.wait()

    return jobs


SOURCE = {
    "name": "loker",
    "label": "Loker.id",
    "uses_location": False,
    "supports_details": True,
}
