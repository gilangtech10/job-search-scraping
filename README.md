# LokerDesk: job search across seven portals

**English** · [Bahasa Indonesia](README.id.md)

![LokerDesk](.github/assets/banner.webp)

<p>
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/FastAPI-backend-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-TypeScript-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React + TypeScript">
  <img src="https://img.shields.io/badge/SQLite-local_archive-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite">
</p>

LokerDesk searches seven job portals at once (LinkedIn, JobStreet, Loker.id, Indeed, Dealls, Glints and Kalibrr), keeps a local archive of every unique vacancy, matches vacancies against your CV and helps you write an ATS-friendly CV. It is a **FastAPI** backend (`server.py`) with a **React** frontend (`web/`), and both run on your own computer. The interface is in Indonesian.

| Search | Dashboard |
| --- | --- |
| ![One search across seven portals](.github/assets/search.webp) | ![Archive dashboard](.github/assets/dashboard.webp) |
| **Applications** | **CV builder** |
| ![Kanban board of applications](.github/assets/applications.webp) | ![ATS-friendly CV with A4 preview](.github/assets/cv.webp) |

<sub>Screenshots use the built-in demo data. Every vacancy, company and person in them is fictional.</sub>

## Quick start

Requirements: **Python 3.10+** and **Node.js 20.19+ or 22.12+**.

On Windows, double-click **`MULAI WEB.bat`**. It installs missing Python packages, builds the web interface if `web/dist` is missing and opens `http://127.0.0.1:8765/`.

Manually:

```powershell
python -m pip install -r requirements-web.txt
cd web; npm install; npm run build; cd ..
python server.py            # opens http://127.0.0.1:8765/
```

Server options: `--port`, `--db` (default `%LOCALAPPDATA%\LokerDesk\lokerdesk.sqlite3`), `--no-browser`, `--debug`.

To try it offline, click **Coba data contoh** (try sample data) on the search page. When the frontend is served without the backend (static hosting, for example), it switches to a demo mode with fictional data.

## Features

| Page | Shortcut | What it does |
|---|---|---|
| **Search** | Alt+1 | Searches several portals at once. **New** hides ads seen before, **All** shows this session, **Archive** holds unique vacancies across sessions. |
| **Favourites** | Alt+2 | Vacancies marked to review later. |
| **Applications** | Alt+3 | Tracks each application's stage with private notes, as a board or a table. The app never sends applications. |
| **Dashboard** | Alt+4 | Archive overview: deadlines, companies, skills, portals and salary spread. Click a number or bar to see the vacancies behind it. |
| **History** | Alt+5 | The last 30 searches, reopenable offline. |
| **Activity log** | Alt+6 | The last 10,000 events, filterable and exportable to CSV. Never stores URLs, CV text or notes. |
| **CV builder** | Alt+7 | Keep several CVs, start from samples for different fields, pick a template and colour, then export to PDF or DOCX. |

**Ctrl+K** opens the command menu.

- **Search options.** 169 IT job titles and 115 locations to pick from, or free text. Location filtering runs on the portal's server where it is supported (LinkedIn, Indeed, JobStreet), and every result is filtered again on the client, including aliases such as DKI Jakarta or Jogja. Remote vacancies and ones without a location stay visible.
- **Fetch details** for the selected rows after a search. Requests go out one at a time with a per-portal delay. **Stop** cancels the rest of the queue and keeps what finished.
- **CV matching.** Upload a text PDF, DOCX or TXT, or paste your CV (up to 10 MB). The score is the share of the vacancy's skill terms found in the CV, with synonyms (JS = JavaScript, k8s = Kubernetes) and specific skills counting for general ones (PostgreSQL for SQL). It does not predict your chances. CV text is kept only while the tab is open.
- **CV builder.** Eight templates with an optional photo. The seven single-column ones (Klasik, Modern, Formal, Ringkas, Minimalis, Linimasa, Spanduk) suit ATS; Dua Kolom, with its side column, is better sent straight to a recruiter. Photos are cropped to 3:4 in the browser. **Tata letak** adjusts text size, spacing, margins and typeface within safe limits, for the preview, PDF and Word alike. Sections can be reordered or hidden, and skills can be grouped per line, such as `Alat: Excel, Canva`. Optional sections include publications, awards and one with a free title. **Periksa CV** gives simple rule-based writing tips and flags leftover sample content; it does not predict your chances. **Unduh CV** offers PDF and Word. Page markers in the preview are estimates, and the PDF is authoritative.
- **Export and import** to Excel, CSV or JSON, optionally with application stages and CV scores. Private notes are never exported. **Buka JSON** reloads an export offline.
- **De-duplication.** An ad's identity comes from its portal and ad ID, or else its URL without tracking parameters, or else title, company and location. Ads from different portals are merged only when all three match and their salaries do not conflict.

## Data sources

| Source | Coverage | Notes |
|--------|---------|---------|
| LinkedIn | Global | Guest endpoint, location and posting-date filters |
| JobStreet | Indonesia | List and detail, server-side location, rupiah salaries when listed, backs off when limited |
| Loker.id | Indonesia | Local vacancies across categories |
| Indeed | Global | Location filter, rupiah salaries when listed |
| Dealls | Indonesia (fresh graduates) | Backend API with salary, applicant count and skills |
| Glints | Indonesia | Internal GraphQL gateway, 50 vacancies per keyword without login |
| Kalibrr | Indonesia | Job board API, rupiah salaries, quota, WFH/hybrid |

Hover a portal card marked **Gagal** (failed) or **parsial** (partial) to see why. If a portal's page no longer contains a list the parser recognises, the portal is marked failed with "page structure probably changed" rather than reporting zero results. Use each site within its terms.

## Being a polite client

- At most three portals are searched in parallel. Requests to the same portal stay sequential, three seconds apart.
- HTTP 429 and temporary server errors are retried up to five times with growing delays; 404 is not retried.
- Delays adapt per portal: each 429 raises that portal's delay (up to 45 seconds), and it eases off once the portal is healthy again.
- JobStreet stops at once on HTTP 403 or a Cloudflare browser challenge (`cf-mitigated: challenge`), keeps the pages it already has and pauses JobStreet for at least 120 seconds. One or two pages per search is the most reliable.

## Access from other devices

By default the server only accepts connections from `127.0.0.1` and rejects API requests from other origins. Network access requires a TLS certificate, an allowed host and an access code:

```powershell
python server.py --host 0.0.0.0 --allowed-host lokerdesk.example --tls-cert cert.pem --tls-key key.pem
```

A random access code is printed at startup unless `LOKERDESK_TOKEN` or `--token` is set (use at least 24 random characters). Browser sessions last eight hours, and everyone signed in shares one workspace.

## Storage

The archive, last 30 searches, activity log, favourites, applications and CV are stored in `%LOCALAPPDATA%\LokerDesk\lokerdesk.sqlite3`, **unencrypted**, so don't keep passwords in notes. If the database cannot be opened, the server falls back to memory.

## Development

```powershell
python server.py --no-browser --debug   # backend on :8765
cd web; npm run dev                     # frontend on :5173, /api proxied to :8765
```

Before committing:

```powershell
python -m unittest discover -s tests    # backend tests (portal responses are simulated)
cd web; npm run lint; npm run build     # lint, type check and build the frontend
```

### Code structure

```
server.py             # FastAPI backend: API, search/detail jobs, serves web/dist
scraper.py            # Portal orchestration + terminal CLI
vacancies.py          # SQLite archive, ad identity and deadlines
workspace_data.py     # SQLite storage: history, favourites, applications, log, preferences
cv_match.py           # CV parsing and matching
resume.py             # CV model, PDF and DOCX export (templates: web/src/lib/resume-spec.json)
export.py             # xlsx/csv/json export
job_schema.py         # Shared columns and labels
job_rules.py          # Portal names and salary rules
choices.py            # IT job title and location suggestions
debuglog.py           # JSONL debug log + CLI summary
scrapers/
├── common.py         # Session, retries, delays, schema helpers
├── enrichment.py     # Per-vacancy detail fetching
├── details.py        # Structured JobPosting data and salaries
├── location.py       # Client-side location filter and region aliases
└── linkedin.py, jobstreet.py, loker.py, indeed.py, dealls.py, glints.py, kalibrr.py
web/src/
├── pages/            # One file per page (lazy-loaded, except Search)
├── components/       # App components; ui/ holds shadcn components
└── lib/              # API client, demo mode, store and utilities
```

To add a portal, create a module in `scrapers/` that exports `SOURCE` and a `scrape(...)` function, then register it in `scrapers/__init__.py`.

### Debug log

```powershell
python server.py --debug                     # or: set LOKERDESK_DEBUG=1
python debuglog.py summary                   # latest problems per portal
python debuglog.py tail --run <session-id> -n 50
python debuglog.py tail --portal indeed --level warning
```

`logs/debug-YYYYMMDD.jsonl` holds one JSON event per line. When the parser does not recognise a page, its raw HTML is saved to `logs/snapshots/` (latest 50). Logs include search keywords and response excerpts but never headers, cookies, tokens, CV text or notes, and are deleted after seven days.

### Terminal mode (optional)

The scraper also runs without the web interface. Install `requirements.txt`, then:

```bash
python scraper.py                                         # interactive
python scraper.py -k "data analyst" -l "Indonesia" --sources all
python scraper.py -k "devops" --sources linkedin,loker -p 3 --details
python scraper.py -k "analyst" --posted-within week --work-type remote
```

More options: `--format xlsx|csv|json`, `--output`, `--delay`, `--workers`, `--no-location-filter`, `--table-limit`, `--quiet`, `--debug`. Results are saved in a dated folder. See `python scraper.py --help`.
