"""
Multi-Portal Jobs Scraper (tanpa Playwright)
============================================
Gabungkan lowongan dari beberapa portal sekaligus:
  LinkedIn, JobStreet, Loker.id, Indeed, Dealls, Glints, Kalibrr.

Penggunaan:
    python scraper.py                          # mode interaktif
    python scraper.py -k "data analyst" -l "Jakarta" --sources all
    python scraper.py -k "devops" --sources linkedin,loker -p 2
"""

import argparse
import math
import re
import sys
import time
from concurrent.futures import CancelledError, ThreadPoolExecutor, as_completed

import debuglog
from export import print_table, save
from scrapers import SCRAPE_FUNCS, SOURCES
from scrapers.common import pause, portal_context
from scrapers.location import filter_jobs
from vacancies import identity, same_offer, signature

SOURCE_NAMES = [s["name"] for s in SOURCES]
SOURCE_LABELS = {s["name"]: s["label"] for s in SOURCES}
SOURCE_BY_NUM = {str(i + 1): s["name"] for i, s in enumerate(SOURCES)}
SERVER_LOCATION = {s["name"] for s in SOURCES if s.get("uses_location")}

DEFAULT_WORKERS = 3
DEFAULT_TABLE_LIMIT = 30

LAST_OUTPUT_DIR = None  # folder hasil terakhir, dipakai menu "Buka folder hasil"


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("harus minimal 1")
    return parsed


def worker_count(value: str) -> int:
    parsed = positive_int(value)
    if parsed > len(SOURCE_NAMES):
        raise argparse.ArgumentTypeError(
            f"maksimal {len(SOURCE_NAMES)} (jumlah portal yang tersedia)"
        )
    return parsed


def non_negative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("tidak boleh negatif")
    return parsed


def non_negative_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed) or parsed < 0:
        raise argparse.ArgumentTypeError("harus angka finite dan tidak negatif")
    return parsed


# ------------------------------------------------------------- interaktif

def ask(prompt: str, default: str = "") -> str:
    value = input(prompt).strip()
    return value if value else default


def ask_int(prompt: str, default: int) -> int:
    raw = input(prompt).strip()
    try:
        return max(1, int(raw)) if raw else default
    except ValueError:
        return default


def ask_yes_no(prompt: str, default: bool = False) -> bool:
    suffix = "(Y/t)" if default else "(y/T)"
    raw = input(f"{prompt} {suffix}: ").strip().lower()
    if not raw:
        return default
    return raw in ("y", "ya", "yes")


def ask_sources() -> list[str]:
    print("\nSumber lowongan:")
    for num, src in enumerate(SOURCES, 1):
        print(f"  [{num}] {src['label']}")
    print("Masukkan nomor dipisah koma (contoh: 1,3,5) atau Enter untuk semua.")
    while True:
        raw = input("Sumber [Enter=semua]: ").strip()
        if not raw:
            return SOURCE_NAMES
        picks = []
        ok = True
        for token in raw.replace(" ", "").split(","):
            name = SOURCE_BY_NUM.get(token) or (token if token in SOURCE_NAMES else None)
            if not name:
                print(f"  [!] '{token}' tidak dikenal, coba lagi.")
                ok = False
                break
            if name not in picks:
                picks.append(name)
        if ok and picks:
            return picks


def interactive_setup() -> argparse.Namespace:
    print("=" * 60)
    print("     MULTI-PORTAL JOBS SCRAPER - Mode Interaktif")
    print("=" * 60)

    sources = ask_sources()
    keywords = ask("\nKata kunci pekerjaan [software engineer]: ", "software engineer")
    location = ask("Lokasi [Indonesia]: ", "Indonesia")
    pages = ask_int("Halaman per portal, ~10-30 hasil/hal [10]: ", 10)

    print("\nFilter waktu posting (LinkedIn saja):")
    print("  1. 24 jam   2. Minggu ini   3. Bulan ini   [Enter] Semua")
    tpr_choice = ask("Pilihan [Enter=semua]: ")
    posted_within = {"1": "day", "2": "week", "3": "month"}.get(tpr_choice, "")

    details = ask_yes_no("\nAmbil detail lengkap tiap lowongan? "
                         "(lebih lambat, sesuai ketersediaan portal)",
                         default=False)

    print("\nFormat output:")
    print("  1. Excel (xlsx)   2. CSV   3. JSON")
    fmt_map = {"": "xlsx", "1": "xlsx", "2": "csv", "3": "json"}
    fmt = fmt_map.get(ask("Pilihan [Enter=Excel]: ").lower(), "xlsx")
    output = ask("Nama file tanpa ekstensi [Enter=otomatis]: ")

    print()
    return argparse.Namespace(
        keywords=keywords, location=location, sources=",".join(sources),
        pages=pages, details=details, delay=3.0, format=fmt, output=output,
        posted_within=posted_within, work_type="", quiet=False, location_filter=True,
        workers=DEFAULT_WORKERS, table_limit=DEFAULT_TABLE_LIMIT,
    )


# ------------------------------------------------------------------ core

def make_progress(label: str, quiet: bool):
    def progress(done: int, total: int, suffix: str = "") -> None:
        if quiet:
            return
        bar_w = 24
        filled = int(bar_w * min(done / max(total, 1), 1))
        bar = "#" * filled + "-" * (bar_w - filled)
        sys.stdout.write(f"\r    [{bar}] {done}{suffix}   ")
        sys.stdout.flush()
        if done >= max(total, 1):
            sys.stdout.write("\n")
    return progress


def scrape_source(name: str, args: argparse.Namespace, on_progress=None, stop=None, audit=None):
    """Jalankan satu portal tanpa menyentuh state agregasi bersama."""
    started = time.perf_counter()
    with debuglog.bind(portal=name):
        debuglog.write("portal_start", "info", pages=getattr(args, "pages", None),
                       details=bool(getattr(args, "details", False)),
                       keywords=getattr(args, "keywords", None), location=getattr(args, "location", None))
        jobs, error, dropped = _scrape_source(name, args, on_progress, stop, audit)
        elapsed = time.perf_counter() - started
        debuglog.write("portal_end", "warning" if error else "info", count=len(jobs),
                       filtered=dropped, elapsed=round(elapsed, 2), error=error)
        return jobs, elapsed, error


def _scrape_source(name, args, on_progress, stop, audit):
    """Kembalikan (lowongan, ringkasan masalah, jumlah yang disaring lokasi)."""
    dropped = 0
    try:
        kwargs = {}
        if name == "linkedin":
            kwargs = {
                "posted_within": getattr(args, "posted_within", "") or "",
                "work_type": getattr(args, "work_type", "") or "",
            }
        with portal_context(stop, audit) as issues:
            pause()
            jobs = SCRAPE_FUNCS[name](
                keywords=args.keywords, location=args.location,
                pages=args.pages, details=args.details, delay=args.delay,
                on_progress=on_progress, **kwargs,
            )
            jobs = [job for job in (jobs or []) if isinstance(job, dict)]
            if name not in SERVER_LOCATION and getattr(args, "location_filter", True):
                # Portal ini tidak menerima parameter lokasi: saring di sisi klien.
                jobs, dropped = filter_jobs(jobs, args.location)
                if dropped and audit:
                    audit("Info", f"Filter lokasi • {dropped} lowongan di luar lokasi disembunyikan")
        return jobs, ", ".join(issues), dropped
    except Exception as exc:
        if not isinstance(exc, CancelledError):
            debuglog.exception(f"scrape_source {name}", exc)
        if audit and not (stop and stop.is_set()):
            audit("Gagal", f"Kesalahan portal • {type(exc).__name__}")
        return [], str(exc) or type(exc).__name__, dropped


class Deduper:
    """Hapus duplikat tanpa membuang iklan berbeda.

    - Dalam satu portal identitas memakai portal + ID iklan (atau URL bersih).
      Dua iklan dengan posisi, perusahaan, dan lokasi sama tetapi ID berbeda tetap
      dipertahankan.
    - Antarportal, iklan disatukan hanya bila posisi, perusahaan, dan lokasi
      lengkap dan sama, serta gajinya tidak bertentangan.
    """

    def __init__(self):
        self.ids: set[str] = set()
        self.roles: dict[str, list[tuple[str, dict]]] = {}

    def add(self, portal: str, job: dict) -> bool:
        key = identity(job)
        if key in self.ids:
            return False
        role = signature(job)
        offers = self.roles.get(role, [])
        if any(source != portal and same_offer(offer, job) for source, offer in offers):
            return False
        self.ids.add(key)
        if role:
            self.roles.setdefault(role, offers).append((portal, job))
        return True


def merge_unique(results) -> list[dict]:
    """Gabungkan pasangan (portal, daftar lowongan) sesuai urutan, tanpa duplikat."""
    deduper = Deduper()
    return [job for portal, jobs in results for job in jobs if deduper.add(portal, job)]


def run(args: argparse.Namespace) -> int:
    requested = ([s.strip() for s in args.sources.split(",") if s.strip()]
                 if args.sources != "all" else SOURCE_NAMES)
    selected = list(dict.fromkeys(requested))
    if not selected:
        print("[!] Pilih minimal satu sumber.")
        return 1
    invalid = [s for s in selected if s not in SCRAPE_FUNCS]
    if invalid:
        print(f"[!] Sumber tidak dikenal: {', '.join(invalid)}")
        print(f"    Pilihan valid: {', '.join(SOURCE_NAMES)}, all")
        return 1

    all_jobs: list[dict] = []
    deduper = Deduper()

    total_start = time.perf_counter()
    results = {}
    workers = max(1, min(getattr(args, "workers", DEFAULT_WORKERS), len(selected)))

    if workers == 1:
        for name in selected:
            print(f"\n[{SOURCE_LABELS.get(name, name)}]")
            results[name] = scrape_source(
                name, args, make_progress(name, args.quiet)
            )
    else:
        print(f"\nMencari di {len(selected)} portal dengan maksimal "
              f"{workers} worker paralel...")
        with ThreadPoolExecutor(max_workers=workers,
                                thread_name_prefix="job-scraper") as executor:
            futures = {
                executor.submit(scrape_source, name, args): name
                for name in selected
            }
            for future in as_completed(futures):
                name = futures[future]
                try:
                    results[name] = future.result()
                except Exception as exc:
                    results[name] = ([], 0.0, str(exc))

    for name in selected:
        jobs, elapsed, error = results[name]
        if workers > 1:
            print(f"\n[{SOURCE_LABELS.get(name, name)}]")
        if error:
            status = "Hasil parsial" if jobs else "Gagal"
            print(f"    [!] {status} - {name}: {error}")
            if not jobs:
                continue
        new_count = 0
        for job in jobs:
            if deduper.add(name, job):
                all_jobs.append(job)
                new_count += 1

        print(f"    -> {len(jobs)} hasil ({new_count} baru) "
              f"dalam {elapsed:.1f}s")

    elapsed = time.perf_counter() - total_start
    print(f"\n{'=' * 50}")
    print(f"TOTAL: {len(all_jobs)} lowongan unik dalam {elapsed:.1f}s")

    out_file = None
    if all_jobs:
        safe_keyword = re.sub(r"[^A-Za-z0-9._-]+", "_", args.keywords[:40])
        safe_keyword = safe_keyword.strip("._") or "hasil"
        out_file = save(all_jobs, args.format, args.output,
                        prefix=f"jobs_{safe_keyword}")
        global LAST_OUTPUT_DIR
        LAST_OUTPUT_DIR = out_file.parent
        print(f"Tersimpan ke: {out_file.resolve()}")
        print_table(all_jobs, limit=getattr(args, "table_limit", DEFAULT_TABLE_LIMIT))
    elif any(error for _, _, error in results.values()):
        print("Tidak ada hasil tersimpan. Periksa koneksi dan status portal di atas.")
    else:
        print("Tidak ada data. Coba kata kunci lain atau naikkan halaman/delay.")

    return 0 if all_jobs else 1


def main() -> int:
    if len(sys.argv) == 1:
        args = interactive_setup()
        while True:
            run(args)
            print("\n[1] Cari lagi   [2] Buka folder hasil   [Enter] Keluar")
            choice = input("Pilihan: ").strip()
            if choice == "1":
                args = interactive_setup()
                continue
            if choice == "2":
                import os
                os.startfile(LAST_OUTPUT_DIR or ".")
                continue
            return 0
    args = build_parser().parse_args()
    if args.debug:
        print(f"[i] Log debug: {debuglog.enable()}")
    return run(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Multi-Portal Jobs Scraper")
    parser.add_argument("--keywords", "-k", default="software engineer",
                        help="Kata kunci pekerjaan")
    parser.add_argument("--location", "-l", default="Indonesia",
                        help="Lokasi. LinkedIn dan Indeed menyaring di server, "
                             "portal lain disaring dari teks lokasi hasil")
    parser.add_argument("--no-location-filter", dest="location_filter",
                        action="store_false",
                        help="Jangan saring lokasi pada portal tanpa filter lokasi server")
    parser.add_argument("--sources", "-s", default="all",
                        help=f"Sumber dipisah koma atau 'all'. "
                             f"Pilihan: {', '.join(SOURCE_NAMES)}")
    parser.add_argument("--pages", "-p", type=positive_int, default=10,
                        help="Jumlah halaman per portal (default: 10)")
    parser.add_argument("--details", action="store_true",
                        help="Ambil deskripsi lengkap pada portal yang mendukung")
    parser.add_argument("--format", "-f", choices=["xlsx", "csv", "json"],
                        default="xlsx", help="Format output (default: xlsx)")
    parser.add_argument("--output", "-o", default="", help="Nama file tanpa ekstensi")
    parser.add_argument("--delay", "-d", type=non_negative_float, default=3.0,
                        help="Jeda antar request detik (default: 3)")
    parser.add_argument("--workers", type=worker_count, default=DEFAULT_WORKERS,
                        help=f"Portal paralel, 1-{len(SOURCE_NAMES)} "
                             f"(default: {DEFAULT_WORKERS})")
    parser.add_argument("--table-limit", type=non_negative_int,
                        default=DEFAULT_TABLE_LIMIT,
                        help="Jumlah hasil di tabel terminal; 0 untuk sembunyikan "
                             f"(default: {DEFAULT_TABLE_LIMIT})")
    parser.add_argument("--posted-within", choices=["day", "week", "month"],
                        help="Filter usia posting (LinkedIn saja)")
    parser.add_argument("--work-type", choices=["onsite", "remote", "hybrid"],
                        help="Filter jenis kerja (LinkedIn saja)")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="Sembunyikan progress bar")
    parser.add_argument("--debug", action="store_true",
                        help="Tulis log debug JSONL ke folder logs/ (lihat debuglog.py)")
    return parser


if __name__ == "__main__":
    sys.exit(main())
