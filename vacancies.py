"""Identitas iklan, pembaruan ringkasan, dan tenggat kalender lokal."""
import hashlib
import json
from datetime import date
from urllib.parse import urlsplit, parse_qsl, urlencode


def job_key(job):
    # Identitas lama ini juga dipakai oleh tabel favorit dan lamaran versi 2–3.
    source = job.get("source", "")
    identity = job.get("job_id") or job.get("url") or [
        str(job.get(k) or "").strip().casefold() for k in ("title", "company", "location")
    ]
    return hashlib.sha256(json.dumps([source, str(identity)]).encode()).hexdigest()


def signature(job):
    parts = tuple(" ".join(str(job.get(k) or "").casefold().split())
                  for k in ("title", "company", "location"))
    return json.dumps(parts, ensure_ascii=False) if all(parts) else ""


def same_offer(a, b):
    """Rentang gaji yang bertentangan membedakan dua iklan lintas portal."""
    for field in ("salary_min", "salary_max"):
        x, y = a.get(field), b.get(field)
        if x not in ("", None) and y not in ("", None):
            try:
                if float(x) != float(y):
                    return False
            except (TypeError, ValueError):
                continue
    return True


def identity(job):
    if job.get("job_id") or not job.get("url"):
        return job_key(job)
    try:
        parts = urlsplit(job["url"])
        query = sorted((k, v) for k, v in parse_qsl(parts.query)
                       if not k.lower().startswith("utm_") and k.lower() not in {"trk", "ref", "trackingid"})
        url = parts._replace(netloc=parts.netloc.lower(), fragment="", query=urlencode(query),
                             path=parts.path.rstrip("/")).geturl()
        return job_key(dict(job, url=url))
    except (ValueError, TypeError, AttributeError):
        return job_key(job)


def merge_listing(old, new):
    """Ringkasan terbaru tidak boleh menghapus detail yang sudah diperoleh."""
    merged = old.copy()
    for field, value in new.items():
        if value in ("", None):
            continue
        if field in ("description", "qualifications", "responsibilities", "_detail"):
            if old.get("_detail") == "Diambil" and new.get("_detail") != "Diambil" and old.get(field):
                continue
        merged[field] = value
    return merged


def iso_date(raw):
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def deadline_state(job, today):
    due = iso_date(job.get("deadline"))
    if due is None:
        return "unknown"
    days = (due - today).days
    if days < 0:
        return "expired"
    if days == 0:
        return "today"
    return "soon" if days < 7 else "later"


DEADLINES = {"unknown": "Tanpa tanggal", "expired": "Kedaluwarsa", "today": "Hari ini",
             "soon": "1–6 hari lagi", "later": "≥ 7 hari lagi"}


class Catalog:
    """Satu baris per iklan, terpisah dari batas jumlah riwayat pencarian."""
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS listings(
              id TEXT PRIMARY KEY, signature TEXT NOT NULL, source TEXT NOT NULL,
              first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, job TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS listing_sig ON listings(signature);
            CREATE TABLE IF NOT EXISTS listing_aliases(
              alias TEXT PRIMARY KEY, listing TEXT NOT NULL);
        """)
        # Impor arsip lama tepat sekali, tanpa mengubah snapshot atau catatan.
        with db:
            if not db.execute("SELECT 1 FROM preferences WHERE name='catalog-v1'").fetchone():
                for stamp, raw in db.execute("SELECT time,results FROM searches ORDER BY id"):
                    self.capture(json.loads(raw), stamp)
                for stamp, raw in db.execute("SELECT updated,job FROM jobs"):
                    job = json.loads(raw)
                    if job.get("source") != "Demo" and not self.find(job):
                        self.capture([job], stamp)
                db.execute("INSERT INTO preferences VALUES('catalog-v1','1')")

    def find(self, job):
        key = identity(job)
        match = self.db.execute("""
            SELECT * FROM listings
            WHERE id=? OR id=(SELECT listing FROM listing_aliases WHERE alias=?)
            ORDER BY id<>? LIMIT 1""", (key, key, key)).fetchone()
        # ID asli tetap berlaku saat gaji diperbarui. Alias lintas portal lama
        # hanya dipakai bila gaji masih cocok dengan iklan yang diwakilinya.
        if match and (match["id"] == key or same_offer(json.loads(match["job"]), job)):
            return match
        sig = signature(job)
        if sig:
            # Jangan satukan dua ID berbeda dari portal yang sama.
            candidates = self.db.execute("""
                SELECT * FROM listings WHERE signature=? AND source<>?
                ORDER BY first_seen, rowid""", (sig, job["source"]))
            return next((row for row in candidates if same_offer(json.loads(row["job"]), job)), None)
        return None

    def capture(self, jobs, stamp):
        result, previous = {}, set()
        for job in jobs:
            match = self.find(job)
            original_id = identity(job)
            key = match["id"] if match else original_id
            if match:
                saved = json.loads(match["job"])
                if key not in result:
                    previous.add(job_key(saved))
                if match["source"] == job["source"]:
                    job = merge_listing(saved, job)
                    if not job.get("job_id"):
                        job["url"] = saved.get("url", "")
                else:
                    # Simpan tautan dan ID asli agar favorit dan pelacakan tetap valid.
                    job = {**job, **{k: v for k, v in saved.items() if v not in (None, "")}}
                    for k in ("source", "job_id", "url", "_detail"):
                        if k in saved:
                            job[k] = saved[k]
                        else:
                            job.pop(k, None)
                    self.db.execute("""
                        INSERT INTO listing_aliases VALUES(?,?)
                        ON CONFLICT(alias) DO UPDATE SET listing=excluded.listing""", (original_id, key))
            else:
                self.db.execute("DELETE FROM listing_aliases WHERE alias=?", (key,))
            data = json.dumps(job, ensure_ascii=False)
            self.db.execute("""
                INSERT INTO listings VALUES(?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET signature=excluded.signature,
                    last_seen=excluded.last_seen,job=excluded.job
                """, (key, signature(job), job["source"], stamp, stamp, data))
            if match:
                self.db.execute("UPDATE jobs SET job=? WHERE id=?", (data, job_key(job)))
            result[key] = job
        return list(result.values()), previous

    def update_details(self, job):
        key = identity(job)
        row = self.db.execute("SELECT job FROM listings WHERE id=?", (key,)).fetchone()
        if row:
            current = json.loads(row[0])
            merged = merge_listing(current, job)
            # Detail dari snapshot lama tidak boleh membalik tanggal yang lebih baru.
            if current.get("scraped_at", "") > job.get("scraped_at", ""):
                merged = merge_listing(merged, current)
            self.db.execute("UPDATE listings SET job=? WHERE id=?",
                            (json.dumps(merged, ensure_ascii=False), key))

    def entries(self):
        return [(json.loads(row[0]), row[1], row[2]) for row in self.db.execute(
            "SELECT job, first_seen, last_seen FROM listings ORDER BY last_seen DESC, rowid DESC")]

    def all(self):
        return [j for j, _, _ in self.entries()]
