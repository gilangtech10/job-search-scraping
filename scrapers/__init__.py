"""Registry sumber scraper."""
from . import dealls, glints, indeed, jobstreet, kalibrr, linkedin, loker

# Urutan menentukan nomor di menu interaktif
SOURCES = [
    linkedin.SOURCE,
    jobstreet.SOURCE,
    loker.SOURCE,
    indeed.SOURCE,
    dealls.SOURCE,
    glints.SOURCE,
    kalibrr.SOURCE,
]

SCRAPE_FUNCS = {
    "linkedin": linkedin.scrape,
    "jobstreet": jobstreet.scrape,
    "loker": loker.scrape,
    "indeed": indeed.scrape,
    "dealls": dealls.scrape,
    "glints": glints.scrape,
    "kalibrr": kalibrr.scrape,
}
