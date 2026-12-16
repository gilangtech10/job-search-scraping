"""Scraper Dealls (dealls.com) via API backend resmi api.sejutacita.id.

Endpoint ini dipakai frontend dealls.com untuk pencarian lowongan;
dapat diakses tanpa autentikasi.
"""
from contextlib import closing
from urllib.parse import quote
from bs4 import BeautifulSoup
from .details import job_posting, merge_detail, plain, salary_fields
from .common import report_issue, Pacer, http_get, make_session, new_job

API_URL = "https://api.sejutacita.id/v1/explore-job/job"
SITE = "https://dealls.com/loker"
PAGE_SIZE = 20


def _get(session, params, pacer=None):
    return http_get(
        session, API_URL, params=params, timeout=30, pacer=pacer,
        headers={"Accept": "application/json",
                 "Origin": "https://dealls.com",
                 "Referer": "https://dealls.com/"},
    )


def _fetch_detail(session, url, pacer=None):
    detail = http_get(session, url, pacer=pacer)
    return job_posting(BeautifulSoup(detail.text, "lxml")) if detail else {}


def scrape(keywords: str = "", location: str = "", pages: int = 1,
           details: bool = False, delay: float = 3.0,
           posted_within: str = "", work_type: str = "",
           on_progress=None) -> list[dict]:
    jobs: list[dict] = []
    if pages <= 0:
        return jobs

    with closing(make_session()) as session:
        pacer = Pacer(delay)
        seen: set[str] = set()
        for page in range(1, pages + 1):
            resp = _get(session, {"search": keywords, "limit": PAGE_SIZE, "page": page},
                        pacer=pacer)
            if not resp:
                break
            try:
                payload = resp.json().get("data", {})
                docs = payload.get("docs")
                if not isinstance(docs, list):
                    raise ValueError()
            except (ValueError, AttributeError):
                report_issue("Format respons tidak dikenali")
                break
            if not docs:
                break

            total_docs = payload.get("totalDocs") or pages * PAGE_SIZE
            for idx, item in enumerate(docs):
                slug = item.get("slug", "")
                company = item.get("company") or {}
                company_slug = company.get("slug") or ""
                salary_range = {} if item.get("isSalaryHidden") else item.get("salaryRange") or {}
                city = ((item.get("city") or {}).get("name")) or ""
                country = ((item.get("country") or {}).get("name")) or ""
                loc_parts = [x for x in (city, country) if x]

                emp_types = ", ".join(item.get("employmentTypes") or [])
                workplace = item.get("workplaceType")
                arrangement = {"onSite": "On-site", "hybrid": "Hybrid",
                               "remote": "Remote"}.get(workplace, workplace or "")
                currency = salary_range.get("currency") or "IDR"
                prefix = "Rp" if currency == "IDR" else currency
                salary = ""
                if salary_range.get("start") or salary_range.get("end"):
                    lo = f"{int(salary_range['start']):,}" if salary_range.get("start") else "?"
                    hi = f"{int(salary_range['end']):,}" if salary_range.get("end") else "?"
                    salary = f"{prefix} {lo} - {prefix} {hi}".replace(",", ".")

                stats = item.get("stats") or {}
                skills = plain(item.get("skills"))
                slug = quote(slug or "", safe="")
                company_slug = quote(company_slug, safe="")
                job = new_job(
                    "dealls",
                    job_id=item.get("id", ""),
                    title=item.get("role", ""),
                    company=company.get("name", ""),
                    location=", ".join(loc_parts),
                    posted_date=(item.get("publishedAt") or "")[:10],
                    employment_type=emp_types, work_arrangement=arrangement,
                    skills=skills, tags=skills,
                    deadline=plain(item.get("expiredAt"))[:10],
                    education=plain(item.get("minimumEducation")),
                    experience=plain(item.get("experienceLevel")),
                    **salary_fields(salary_range.get("start"), salary_range.get("end"),
                                    currency, salary_range.get("period")),
                    industry=(item.get("jobRoleCategorySlug") or "").replace("-", " ").title(),
                    applicants=f"{stats['applicantCount']} pelamar" if stats.get("applicantCount") is not None else "",
                    salary=salary,
                    url=f"{SITE}/{slug}~{company_slug}" if slug and company_slug else f"{SITE}/{slug}",
                    description=plain(item.get("description")),
                    qualifications=plain(item.get("requirements")),
                )
                key = job["job_id"] or job["url"]
                if key not in seen:
                    seen.add(key)
                    if details and slug and not job["description"]:
                        pacer.wait()
                        merge_detail(job, _fetch_detail(session, job["url"], pacer=pacer))
                    jobs.append(job)
                if on_progress:
                    on_progress(min(idx + 1 + (page - 1) * PAGE_SIZE, total_docs), total_docs)

            if page * PAGE_SIZE >= total_docs:
                break
            if page < pages:
                pacer.wait()

    return jobs


SOURCE = {
    "name": "dealls",
    "label": "Dealls (fresh grad Indonesia)",
    "uses_location": False,
    "supports_details": True,
}
