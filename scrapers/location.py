"""Penyaringan lokasi sisi klien untuk portal yang tidak menerima parameter lokasi.

LinkedIn dan Indeed menyaring lokasi di server. JobStreet menerima lokasi tetapi ikut
menyertakan area sekitar. Portal lain (Loker.id, Dealls, Glints, Kalibrr) mengembalikan
lowongan seluruh Indonesia. Hasil portal selain LinkedIn dan Indeed disaring di sini dengan mencocokkan teks lokasi, termasuk alias (DKI Jakarta,
South Jakarta, Jogja) dan provinsi dari kota-kota umum.
"""
import re

# Lokasi yang berarti "tanpa batasan"
GENERIC = {"", "indonesia", "id", "semua", "semua lokasi", "seluruh indonesia", "all",
           "anywhere", "nasional"}

# Frasa alias → bentuk kanonik. Diterapkan dari yang terpanjang.
ALIASES = {
    "daerah khusus ibukota jakarta": "jakarta", "daerah khusus jakarta": "jakarta",
    "special capital region of jakarta": "jakarta", "dki jakarta": "jakarta",
    "jakarta raya": "jakarta", "greater jakarta": "jakarta", "jabodetabek": "jakarta",
    "south jakarta": "jakarta selatan", "north jakarta": "jakarta utara",
    "west jakarta": "jakarta barat", "east jakarta": "jakarta timur",
    "central jakarta": "jakarta pusat", "jaksel": "jakarta selatan", "jakut": "jakarta utara",
    "jakbar": "jakarta barat", "jaktim": "jakarta timur", "jakpus": "jakarta pusat",
    "daerah istimewa yogyakarta": "yogyakarta", "special region of yogyakarta": "yogyakarta",
    "di yogyakarta": "yogyakarta", "diy": "yogyakarta", "jogjakarta": "yogyakarta",
    "jogja": "yogyakarta", "yogya": "yogyakarta", "surakarta": "solo",
    "tangsel": "tangerang selatan", "south tangerang": "tangerang selatan",
    "bsd city": "bsd", "west java": "jawa barat", "central java": "jawa tengah",
    "east java": "jawa timur", "north sumatra": "sumatera utara", "north sumatera": "sumatera utara",
    "west sumatra": "sumatera barat", "west sumatera": "sumatera barat",
    "south sumatra": "sumatera selatan", "south sumatera": "sumatera selatan",
    "riau islands": "kepulauan riau", "bangka belitung islands": "kepulauan bangka belitung",
    "bangka belitung": "kepulauan bangka belitung", "west nusa tenggara": "nusa tenggara barat",
    "east nusa tenggara": "nusa tenggara timur", "ntb": "nusa tenggara barat",
    "ntt": "nusa tenggara timur", "west kalimantan": "kalimantan barat",
    "central kalimantan": "kalimantan tengah", "south kalimantan": "kalimantan selatan",
    "east kalimantan": "kalimantan timur", "north kalimantan": "kalimantan utara",
    "north sulawesi": "sulawesi utara", "central sulawesi": "sulawesi tengah",
    "west sulawesi": "sulawesi barat", "south sulawesi": "sulawesi selatan",
    "southeast sulawesi": "sulawesi tenggara", "north maluku": "maluku utara",
    "west papua": "papua barat", "south papua": "papua selatan", "central papua": "papua tengah",
    "highland papua": "papua pegunungan", "southwest papua": "papua barat daya",
    "jabar": "jawa barat", "jateng": "jawa tengah", "jatim": "jawa timur",
    "sumut": "sumatera utara", "sumbar": "sumatera barat", "sumsel": "sumatera selatan",
    "kepri": "kepulauan riau", "sulsel": "sulawesi selatan", "kaltim": "kalimantan timur",
}

# Kota umum → provinsi, agar pencarian provinsi juga menangkap lowongan per kota.
CITY_REGION = {
    "jakarta": "jakarta", "bogor": "jawa barat", "depok": "jawa barat", "bekasi": "jawa barat",
    "bandung": "jawa barat", "cimahi": "jawa barat", "cikarang": "jawa barat",
    "karawang": "jawa barat", "purwakarta": "jawa barat", "cirebon": "jawa barat",
    "tasikmalaya": "jawa barat", "sukabumi": "jawa barat", "tangerang": "banten",
    "serang": "banten", "cilegon": "banten", "bsd": "banten", "gading serpong": "banten",
    "surabaya": "jawa timur", "malang": "jawa timur", "sidoarjo": "jawa timur",
    "gresik": "jawa timur", "kediri": "jawa timur", "madiun": "jawa timur",
    "jember": "jawa timur", "banyuwangi": "jawa timur", "semarang": "jawa tengah",
    "solo": "jawa tengah", "salatiga": "jawa tengah", "purwokerto": "jawa tengah",
    "magelang": "jawa tengah", "kudus": "jawa tengah", "tegal": "jawa tengah",
    "pekalongan": "jawa tengah", "yogyakarta": "yogyakarta", "sleman": "yogyakarta",
    "bantul": "yogyakarta", "medan": "sumatera utara", "makassar": "sulawesi selatan",
    "denpasar": "bali", "badung": "bali", "ubud": "bali", "batam": "kepulauan riau",
    "tanjungpinang": "kepulauan riau", "balikpapan": "kalimantan timur",
    "samarinda": "kalimantan timur", "bandar lampung": "lampung", "banda aceh": "aceh",
    "padang": "sumatera barat", "pekanbaru": "riau", "palembang": "sumatera selatan",
    "pangkalpinang": "kepulauan bangka belitung", "mataram": "nusa tenggara barat",
    "kupang": "nusa tenggara timur", "pontianak": "kalimantan barat",
    "palangka raya": "kalimantan tengah", "banjarmasin": "kalimantan selatan",
    "tarakan": "kalimantan utara", "manado": "sulawesi utara", "palu": "sulawesi tengah",
    "kendari": "sulawesi tenggara", "mamuju": "sulawesi barat", "ambon": "maluku",
    "ternate": "maluku utara", "jayapura": "papua", "sorong": "papua barat daya",
    "manokwari": "papua barat", "merauke": "papua selatan", "nabire": "papua tengah",
    "wamena": "papua pegunungan",
}

REMOTE = {"remote", "wfh", "work from home", "telecommute", "kerja dari rumah", "remote work"}

_PREFIX = re.compile(r"\b(kota|kabupaten|kab|kotamadya|city of|regency|province|provinsi|prov)\b")
_ALIAS_RE = re.compile(r"\b(" + "|".join(map(re.escape, sorted(ALIASES, key=len, reverse=True))) + r")\b")


def normalize(text) -> str:
    text = re.sub(r"[^\w\s]", " ", str(text or "").casefold())
    text = _PREFIX.sub(" ", text)
    text = " ".join(text.split())
    return " ".join(_ALIAS_RE.sub(lambda m: ALIASES[m.group(1)], text).split())


def _contains(haystack: str, phrase: str) -> bool:
    return bool(phrase) and re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", haystack) is not None


def query_term(location) -> str:
    """Bagian lokasi paling spesifik yang tidak generik ("" berarti tanpa filter)."""
    for part in str(location or "").split(","):
        term = normalize(part)
        if term not in GENERIC:
            return term
    return ""


def is_remote(job) -> bool:
    arrangement = normalize(job.get("work_arrangement"))
    return arrangement in REMOTE or any(_contains(normalize(job.get("location")), r) for r in REMOTE)


def matches(job, location) -> bool:
    """True bila lowongan relevan untuk lokasi pencarian.

    Lowongan remote dan lowongan tanpa lokasi dipertahankan karena tidak dapat
    dipastikan berada di luar wilayah yang dicari.
    """
    term = query_term(location)
    if not term:
        return True
    place = normalize(job.get("location"))
    if not place or is_remote(job):
        return True
    if _contains(place, term):
        return True
    # Pencarian provinsi: cocokkan kota yang termasuk provinsi tersebut.
    if term in set(CITY_REGION.values()):
        return any(region == term and _contains(place, city) for city, region in CITY_REGION.items())
    return False


def filter_jobs(jobs, location):
    """Kembalikan (lowongan yang cocok, jumlah yang disaring)."""
    if not query_term(location):
        return list(jobs), 0
    kept = [job for job in jobs if matches(job, location)]
    return kept, len(jobs) - len(kept)
