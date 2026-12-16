"""Aturan lowongan tanpa ketergantungan antarmuka: gaji, pola kerja, dan filter lokal."""
from math import isfinite

from scrapers.enrichment import detail_state
from vacancies import deadline_state, iso_date

PORTALS = {"linkedin": "LinkedIn", "jobstreet": "JobStreet", "loker": "Loker.id",
           "indeed": "Indeed", "dealls": "Dealls", "glints": "Glints", "kalibrr": "Kalibrr"}


def monthly_floor(job):
    if str(job.get("currency")).upper() not in {"IDR", "RP"}:
        return None
    if str(job.get("salary_period")).casefold() not in {"month", "monthly", "bulan", "per bulan", "/bulan"}:
        return None
    try:
        amount = float(job.get("salary_min"))
        return amount if isfinite(amount) and amount > 0 else None
    except (ValueError, TypeError, OverflowError):
        return None


def short_pay(job):
    low = monthly_floor(job)
    if not low:
        return ""
    try:
        high = float(job.get("salary_max"))
    except (ValueError, TypeError, OverflowError):
        return ""
    if not isfinite(high) or high < low or low < 1_000_000:
        return ""

    def fmt(amount):
        return f"{amount / 1_000_000:.6f}".rstrip("0").rstrip(".").replace(".", ",")
    bounds = fmt(low) if low == high else f"{fmt(low)}–{fmt(high)}"
    return f"Rp {bounds} jt/bln"


def mode(job):
    raw = str(job.get("work_arrangement") or "").strip().lower()
    return {"wfh": "remote", "telecommute": "remote", "work from home": "remote",
            "on-site": "onsite", "on site": "onsite", "wfo": "onsite"}.get(raw, raw)


def accepts(job, filters, record, score, today):
    for key in ("source", "employment_type"):
        if filters.get(key) and filters[key] != job.get(key):
            return False
    if filters.get("location") and filters["location"].casefold() not in str(job.get("location")).casefold():
        return False
    if filters.get("mode") and filters["mode"] != mode(job):
        return False
    if filters.get("detail") and detail_state(job) not in filters["detail"].split("|"):
        return False
    if filters.get("days"):
        posted = iso_date(job.get("posted_date"))
        if not posted or not 0 <= (today - posted).days < filters["days"]:
            return False
    if filters.get("deadline") and deadline_state(job, today) not in filters["deadline"].split("|"):
        return False
    if filters.get("active") and (iso_date(job.get("deadline")) or today) < today:
        return False
    if filters.get("favorite") and not record.get("favorite"):
        return False
    if filters.get("untracked") and record.get("stage"):
        return False
    if filters.get("minimum") and (monthly_floor(job) or 0) < filters["minimum"]:
        return False
    if filters.get("score") and (score is None or score < filters["score"]):
        return False
    return True
