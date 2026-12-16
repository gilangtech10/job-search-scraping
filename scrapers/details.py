"""Baca informasi JobPosting yang diterbitkan pada halaman detail lowongan."""
import json
from urllib.parse import urlsplit

from .common import strip_html


def plain(value):
    if isinstance(value, list):
        return ", ".join(filter(None, map(plain, value)))
    if isinstance(value, dict):
        if value.get("monthsOfExperience") is not None:
            return f"{value['monthsOfExperience']} bulan"
        return plain(value.get("name") or value.get("credentialCategory")
                     or value.get("description") or value.get("value"))
    if isinstance(value, str):
        return strip_html(value) if "<" in value else value.strip()
    return "" if value is None else str(value)


def web_link(url):
    if not isinstance(url, str):
        return ""
    try:
        parts = urlsplit(url)
        if parts.scheme in {"https", "http"} and parts.hostname and not parts.username:
            return url
    except ValueError:
        pass
    return ""


def _postings(data):
    if isinstance(data, list):
        for item in data:
            yield from _postings(item)
    elif isinstance(data, dict):
        types = data.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if isinstance(types, list) and any(str(t).split("/")[-1] == "JobPosting" for t in types):
            yield data
        for field in ("@graph", "mainEntity"):
            if field in data:
                yield from _postings(data[field])


def salary_fields(lo, hi, currency="", period=""):
    """Pertahankan nilai numerik dan satuan asli untuk filter di Excel."""
    result = {}
    for key, raw in (("salary_min", lo), ("salary_max", hi)):
        try:
            value = float(raw)
        except (ValueError, TypeError, OverflowError):
            continue
        if 0 < value < float("inf"):
            result[key] = int(value) if value.is_integer() else value
    if result:
        result["currency"] = plain(currency)
        result["salary_period"] = plain(period)
    return result


def _structured_fields(item):
    fields = {
        "employment_type": "employmentType", "education": "educationRequirements",
        "experience": "experienceRequirements", "qualifications": "qualifications",
        "responsibilities": "responsibilities", "skills": "skills",
        "benefits": "jobBenefits", "industry": "industry",
        "openings": "totalJobOpenings", "description": "description",
        "job_function": "occupationalCategory",
    }
    extra = {key: plain(item.get(raw)) for key, raw in fields.items()}
    extra["posted_date"] = plain(item.get("datePosted"))[:10]
    extra["deadline"] = plain(item.get("validThrough"))[:10]
    arrangement = plain(item.get("jobLocationType"))
    extra["work_arrangement"] = "Remote" if arrangement == "TELECOMMUTE" else arrangement
    org = item.get("hiringOrganization")
    if isinstance(org, dict):
        extra["company_url"] = web_link(org.get("sameAs")) or web_link(org.get("url"))
        extra["company"] = plain(org.get("name"))
    base = item.get("baseSalary")
    if isinstance(base, dict):
        value = base.get("value")
        if not isinstance(value, dict):
            value = {"value": value}
        amounts = salary_fields(value.get("minValue", value.get("value")),
                                value.get("maxValue", value.get("value")),
                                base.get("currency") or item.get("salaryCurrency"),
                                value.get("unitText"))
        if amounts:
            extra.update(amounts)
            lo, hi = amounts.get("salary_min"), amounts.get("salary_max")
            if lo and hi:
                figure = f"{lo:,}" if lo == hi else f"{lo:,} – {hi:,}"
            else:
                figure = f"≥ {lo:,}" if lo else f"≤ {hi:,}"
            unit = amounts["salary_period"]
            extra["salary"] = f"{amounts['currency']} {figure}" + (f" / {unit}" if unit else "")
    return {k: v for k, v in extra.items() if v != ""}


def job_posting(soup):
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or "")
            item = next(_postings(data), None)
            if item:
                return _structured_fields(item)
        except (ValueError, TypeError, RecursionError):
            continue
    return {}


def merge_detail(job, extra):
    for key, value in extra.items():
        if key in job and value not in ("", None) and (
                key == "description" or job.get(key) in ("", None)):
            job[key] = value
