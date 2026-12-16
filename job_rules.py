"""Nama portal dan aturan gaji bulanan yang dipakai server."""
from math import isfinite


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
