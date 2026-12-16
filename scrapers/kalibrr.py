"""Scraper Kalibrr (kalibrr.com) via endpoint JSON internal job board.

Endpoint `/kjs/job_board/search` dipakai frontend kalibrr.com untuk
pencarian lowongan; dapat diakses tanpa autentikasi.
"""
from contextlib import closing
from .details import plain, salary_fields
from .common import report_issue, Pacer, http_get, make_session, new_job, strip_html

API_URL = "https://www.kalibrr.com/kjs/job_board/search"
SITE = "https://www.kalibrr.com"
PAGE_SIZE = 20

INTERVAL_SUFFIX = {
    "month": "/bulan", "hour": "/jam", "day": "/hari",
    "week": "/minggu", "year": "/tahun",
}


def _get(session, params, pacer=None):
    return http_get(
        session, API_URL, params=params, timeout=30, pacer=pacer,
        headers={"Accept": "application/json", "Referer": f"{SITE}/job-board"},
    )


def _salary(item: dict) -> str:
    lo, hi = item.get("base_salary"), item.get("maximum_salary")
    if not lo and not hi:
        return ""
    fmt = lambda v: f"{int(v):,}".replace(",", ".")
    parts = []
    cur = item.get("currency") or "IDR"
    prefix = "Rp" if cur == "IDR" else cur
    if lo and hi:
        parts.append(f"{prefix} {fmt(lo)} - {prefix} {fmt(hi)}")
    elif lo:
        parts.append(f"{prefix} {fmt(lo)}+")
    else:
        parts.append(f"<= {prefix} {fmt(hi)}")
    interval = INTERVAL_SUFFIX.get(item.get("salary_interval") or "", "")
    return parts[0] + interval


def _location(item: dict) -> str:
    addr = ((item.get("google_location") or {}).get("address_components")) or {}
    parts = [x for x in (addr.get("city"), addr.get("region"),
                         addr.get("country")) if x]
    return ", ".join(parts)


def _work_type(item: dict) -> str:
    if item.get("is_hybrid"):
        return "Hybrid"
    return "WFH" if item.get("is_work_from_home") else ""


def _tags(item: dict) -> str:
    tags = [s.get("name") for s in (item.get("job_sds_skills") or [])
            if isinstance(s, dict) and s.get("name")]
    if item.get("is_open_to_fresh_grads"):
        tags.append("Fresh Grad")
    return ", ".join(tags)


def scrape(keywords: str = "", location: str = "", pages: int = 1,
           details: bool = False, delay: float = 3.0,
           posted_within: str = "", work_type: str = "",
           on_progress=None) -> list[dict]:
    jobs: list[dict] = []
    if pages <= 0:
        return jobs

    with closing(make_session()) as session:
        pacer = Pacer(delay)
        seen: set[int] = set()
        target = pages * PAGE_SIZE
        offset = 0
        total = 0

        while offset < target:
            resp = _get(session, {"text": keywords, "limit": PAGE_SIZE,
                                  "offset": offset}, pacer=pacer)
            if not resp:
                break
            try:
                payload = resp.json()
                batch = payload.get("jobs")
                if not isinstance(batch, list):
                    raise ValueError()
            except (ValueError, AttributeError):
                report_issue("Format respons tidak dikenali")
                break
            if not batch:
                break

            total = payload.get("count") or (offset + len(batch))
            cap = min(total, target)

            for idx, item in enumerate(batch):
                company = item.get("company") or {}
                code = company.get("code") or ""
                jid = item.get("id")

                job = new_job(
                    "kalibrr",
                    job_id=jid,
                    title=item.get("name", ""),
                    company=item.get("company_name", ""),
                    location=_location(item),
                    posted_date=(item.get("activation_date") or "")[:10],
                    employment_type=item.get("tenure") or "",
                    work_arrangement=_work_type(item),
                    skills=plain(item.get("job_sds_skills")),
                    education=plain(item.get("education_requirement")),
                    deadline=plain(item.get("application_end_date") or item.get("expiration_date"))[:10],
                    qualifications=strip_html(item.get("qualifications")),
                    benefits=plain(item.get("benefits")),
                    **salary_fields(item.get("base_salary"), item.get("maximum_salary"),
                                    item.get("currency") or "IDR", item.get("salary_interval")),
                    industry=plain(company.get("industry")),
                    openings=item.get("number_of_openings"),
                    salary=_salary(item),
                    url=f"{SITE}/c/{code}/jobs/{jid}/{item.get('slug')}"
                        if code and jid else f"{SITE}/job-board",
                    description=strip_html(item.get("description")),
                )
                job["tags"] = _tags(item)

                if job["job_id"] not in seen:
                    seen.add(job["job_id"])
                    jobs.append(job)
                if on_progress:
                    on_progress(min(offset + idx + 1, cap), cap)

            offset += len(batch)
            if offset >= min(total, target):
                break
            pacer.wait()

    return jobs


SOURCE = {
    "name": "kalibrr",
    "label": "Kalibrr (Indonesia)",
    "uses_location": False,
    "supports_details": True,
}
