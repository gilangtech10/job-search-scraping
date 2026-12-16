"""Utilitas output: tabel terminal + simpan xlsx/csv/json."""
import csv
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from job_schema import FIELDS, LABELS
from scrapers.details import web_link

WIDTHS = {"source": 10, "job_id": 12, "title": 38, "company": 26,
          "location": 30, "posted_date": 12, "posted_text": 14,
          "employment_type": 15, "seniority_level": 17,
          "industry": 24, "applicants": 15, "salary": 20, "tags": 30,
          "url": 50, "description": 90}

_ILLEGAL_XML_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _spreadsheet_value(value) -> str:
    text = _ILLEGAL_XML_RE.sub("", str("" if value is None else value))[:32767]
    return "'" + text if text.startswith(_FORMULA_PREFIXES) else text


def default_filename(prefix: str = "jobs") -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return Path(f"{prefix}_{stamp}")


# ---------------------------------------------------------------- tabel

def _wrap(text: str, width: int) -> list[str]:
    words = str(text or "-").split()
    if not words:
        return [""]
    lines, current = [], words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def print_table(jobs: list[dict], limit: int | None = None) -> None:
    """Tampilkan preview hasil tanpa membatasi data yang disimpan."""
    if not jobs:
        return
    shown = jobs if limit is None else jobs[:max(limit, 0)]
    if not shown:
        print("\nTabel terminal disembunyikan (--table-limit 0).")
        return

    term_w = shutil.get_terminal_size((110, 24)).columns
    headers = ["No", "Sumber", "Posisi", "Perusahaan", "Lokasi", "Tanggal"]
    widths = [4, 9, 22, 16, 18, 10]
    keys = [None, "source", "title", "company", "location", "posted_date"]

    optional = [
        ("Diposting", "posted_text", 12),
        ("Tipe", "employment_type", 11),
        ("Gaji", "salary", 18),
        ("Pelamar", "applicants", 14),
        ("Industri", "industry", 16),
    ]
    for header, key, width in optional:
        if any(j.get(key) for j in shown):
            headers.append(header)
            widths.append(width)
            keys.append(key)

    overhead = len(widths) * 3 + 1
    extra = max(0, term_w - sum(widths) - overhead)
    if extra:
        share_a, share_b = int(extra * 0.40), int(extra * 0.25)
        widths[2] += share_a
        widths[3] += share_b
        widths[4] += extra - share_a - share_b

    grid = []
    for idx, job in enumerate(shown, 1):
        cells = []
        for key in keys:
            value = idx if key is None else (job.get(key) or "-")
            col_w = widths[len(cells)]
            cells.append([str(value)] if key is None else _wrap(value, col_w))
        grid.append(cells)

    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def fmt_line(line_cells: list[str]) -> str:
        return "|" + "|".join(
            f" {line:<{w}} " for line, w in zip(line_cells, widths)
        ) + "|"

    print()
    print(sep)
    print(fmt_line(headers))
    print(sep)
    for row_cells in grid:
        n_lines = max(len(c) for c in row_cells)
        for i in range(n_lines):
            parts = [c[i] if i < len(c) else "" for c in row_cells]
            print(fmt_line(parts))
        print(sep)

    print("\nTautan lowongan:")
    for idx, job in enumerate(shown, 1):
        print(f"  [{idx}] [{job.get('source', '-')}] {job.get('url', '')}")
    if len(shown) < len(jobs):
        print(f"\nMenampilkan {len(shown)} dari {len(jobs)} hasil. "
              "Semua hasil tetap tersimpan di file.")


# ---------------------------------------------------------------- simpan

OPTIONAL = {"detail_status": "Status Detail", "application_stage": "Tahap Lamaran", "cv_match": "Kecocokan CV (%)"}


def columns(jobs):
    return FIELDS + [key for key in OPTIONAL if any(key in job for job in jobs)]


def save_xlsx(jobs: list[dict], out_file: Path) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError("Modul openpyxl belum terpasang") from exc

    wb = Workbook()
    ws = wb.active
    ws.title = "Lowongan"

    fields = columns(jobs)
    headers = ["No"] + fields
    ws.append([LABELS.get(h, OPTIONAL.get(h, h)) for h in headers])

    linkedin_blue = PatternFill("solid", fgColor="0A66C2")
    wrapped = {"description", "qualifications", "benefits", "responsibilities", "skills"}
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = linkedin_blue
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for idx, job in enumerate(jobs, 1):
        ws.append([idx] + [
            job[f] if f in {"salary_min", "salary_max", "openings", "cv_match"}
            and isinstance(job.get(f), (int, float)) else _spreadsheet_value(job.get(f))
            for f in fields
        ])
        row_num = idx + 1
        for col in range(1, len(headers) + 1):
            ws.cell(row=row_num, column=col).alignment = \
                Alignment(vertical="top", wrap_text=headers[col - 1] in wrapped)

        for key in ("url", "company_url"):
            url = web_link(job.get(key))
            if url:
                link_cell = ws.cell(row=row_num, column=headers.index(key) + 1)
                link_cell.hyperlink = url
                link_cell.font = Font(color="0563C1", underline="single")

    for i, name in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(i)].width = WIDTHS.get(name, 48 if name in wrapped else 23)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(out_file)


def save(jobs: list[dict], out_format: str, filename: str = "",
         prefix: str = "jobs") -> Path:
    path = Path(filename) if filename else default_filename(prefix)
    if path.suffix.lower() != f".{out_format}":
        path = path.with_name(f"{path.name}.{out_format}")
    if path.parent == Path("."):
        # Tanpa direktori eksplisit: simpan ke folder tanggal scraping agar
        # hasil dari hari berbeda tidak tercampur.
        path = Path(datetime.now().strftime("%Y-%m-%d")) / path
    path.parent.mkdir(parents=True, exist_ok=True)

    if out_format == "json":
        out_file = path
        out_file.write_text(
            json.dumps(jobs, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    elif out_format == "xlsx":
        out_file = path
        save_xlsx(jobs, out_file)
    else:
        out_file = path
        with open(out_file, "w", newline="", encoding="utf-8-sig") as f:
            fields = columns(jobs)
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(
                {field: _spreadsheet_value(job.get(field)) for field in fields}
                for job in jobs
            )

    return out_file
