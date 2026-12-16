"""Scraper LinkedIn (endpoint guest, tanpa login)."""
from contextlib import closing
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .details import job_posting, merge_detail, web_link
from .common import Pacer, check_listing, http_get, make_session, new_job

SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
RESULTS_PER_PAGE = 10

TPR_MAP = {"day": "r86400", "week": "r604800", "month": "r2592000"}
WT_MAP = {"onsite": 1, "remote": 2, "hybrid": 3}


CARD_SELECTOR = "li, div.base-card, div.job-search-card, [data-entity-urn*='jobPosting']"


def _cards(soup):
    """Kartu lowongan; selektor cadangan bila markup <li> berubah."""
    cards = soup.select("li")
    if not any(c.select_one("a.base-card__full-link, a[href*='/jobs/view/']") for c in cards):
        cards = soup.select(CARD_SELECTOR)
    return cards


def _parse_card(card) -> dict | None:
    link_tag = card.select_one("a.base-card__full-link") or \
               card.select_one("a[href*='/jobs/view/']")
    if not link_tag:
        return None

    href = link_tag.get("href", "").split("?")[0]
    entity = card.select_one("[data-entity-urn]") or card
    urn = entity.get("data-entity-urn", "")
    if "jobPosting" in urn:
        job_id = urn.rsplit(":", 1)[-1]
    else:
        m = re.search(r"-(\d+)$", href)
        job_id = m.group(1) if m else ""

    title_tag = card.select_one("h3.base-search-card__title") or card.select_one("h3")
    company_tag = card.select_one("h4.base-search-card__subtitle a") or \
                  card.select_one("h4.base-search-card__subtitle")
    location_tag = card.select_one("span.job-search-card__location")
    time_tag = card.select_one("time")

    return new_job(
        "linkedin",
        job_id=job_id,
        title=title_tag.get_text(strip=True) if title_tag else "",
        company=company_tag.get_text(strip=True) if company_tag else "",
        location=location_tag.get_text(strip=True) if location_tag else "",
        posted_date=(time_tag.get("datetime", "")[:10] if time_tag else ""),
        posted_text=time_tag.get_text(strip=True) if time_tag else "",
        company_url=web_link(urljoin(SEARCH_URL, company_tag["href"].split("?")[0]))
        if company_tag and company_tag.get("href") else "",
        url=web_link(urljoin(SEARCH_URL, href)) if href else "",
    )


def _fetch_detail(session, job_id: str, pacer=None) -> dict:
    extra = {}
    resp = http_get(session, DETAIL_URL.format(job_id=job_id), pacer=pacer)
    if not resp:
        return extra
    soup = BeautifulSoup(resp.text, "lxml")

    extra = job_posting(soup)
    desc = soup.select_one("div.show-more-less-html__markup")
    if desc:
        extra["description"] = desc.get_text(separator="\n", strip=True)

    applicants = soup.select_one("span.num-applicants__caption")
    if applicants:
        extra["applicants"] = applicants.get_text(strip=True)

    for li in soup.select("li.description__job-criteria-item"):
        label = li.select_one("h3.description__job-criteria-subheader")
        value = li.select_one("span.description__job-criteria-text")
        if label and value:
            key_map = {
                "Seniority level": "seniority_level",
                "Employment type": "employment_type",
                "Industries": "industry", "Job function": "job_function",
                "Tingkat senioritas": "seniority_level", "Jenis pekerjaan": "employment_type",
                "Industri": "industry", "Fungsi pekerjaan": "job_function",
            }
            field = key_map.get(label.get_text(strip=True))
            if field:
                extra[field] = value.get_text(strip=True)
    return extra


def scrape(keywords: str = "", location: str = "", pages: int = 1,
           details: bool = False, delay: float = 3.0,
           posted_within: str = "", work_type: str = "",
           on_progress=None) -> list[dict]:
    with closing(make_session()) as session:
        pacer = Pacer(delay)
        jobs: list[dict] = []
        seen: set[str] = set()
        empty_streak = 0
        total_estimate = pages * RESULTS_PER_PAGE
        done = 0

        params_base = {}
        if posted_within and posted_within in TPR_MAP:
            params_base["f_TPR"] = TPR_MAP[posted_within]
        if work_type and work_type in WT_MAP:
            params_base["f_WT"] = WT_MAP[work_type]

        for page in range(pages):
            start = page * RESULTS_PER_PAGE
            resp = http_get(session, SEARCH_URL, params={
                **params_base, "keywords": keywords, "location": location, "start": start,
            }, pacer=pacer)
            if not resp:
                break

            soup = BeautifulSoup(resp.text, "lxml")
            got_any = False
            cards = _cards(soup)
            parsed = 0
            for li in cards:
                job = _parse_card(li)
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

                if details and job["job_id"]:
                    pacer.wait()
                    merge_detail(job, _fetch_detail(session, job["job_id"], pacer=pacer))
                    if on_progress:
                        on_progress(done, total_estimate, suffix=" (+detail)")

            # Respons kosong berarti hasil habis; HTML tanpa kartu berarti markup berubah.
            if resp.text.strip() and check_listing(
                    "LinkedIn", soup, page == 0,
                    sum(1 for c in cards if c.select_one("a, h3")), parsed):
                break
            if not got_any:
                empty_streak += 1
                if empty_streak >= 2:
                    break
            else:
                empty_streak = 0
            if page + 1 < pages:
                pacer.wait()

    return jobs


SOURCE = {
    "name": "linkedin",
    "label": "LinkedIn",
    "uses_location": True,
    "supports_details": True,
}
