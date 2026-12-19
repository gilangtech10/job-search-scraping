"""Penyimpanan lokal LokerDesk berbasis SQLite."""
import json
import sqlite3
import threading
from datetime import datetime
from uuid import uuid4

import resume
from vacancies import Catalog, job_key

STAGES = ("Disiapkan", "Dilamar", "Tes", "Wawancara", "Penawaran", "Diterima", "Ditolak", "Dibatalkan")
MAX_HISTORY = 30
MAX_LOGS = 10000
MAX_RESUMES = 100


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Store:
    def __init__(self, path=":memory:"):
        # Server web memakai satu koneksi dari beberapa thread; akses dikunci lewat self.lock.
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, timeout=2, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS preferences (
                name TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, job TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
                stage TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
                updated TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, options TEXT NOT NULL,
                status TEXT NOT NULL, count INTEGER NOT NULL, results TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, run TEXT,
                level TEXT NOT NULL, source TEXT NOT NULL, message TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS resumes (
                id TEXT PRIMARY KEY, label TEXT NOT NULL, data TEXT NOT NULL, updated TEXT NOT NULL);
        """)
        self._move_single_resume()

        self.catalog = Catalog(self.db)

    def close(self):
        self.db.close()

    def preference(self, name, default=""):
        row = self.db.execute("SELECT value FROM preferences WHERE name=?", (name,)).fetchone()
        return row["value"] if row else default

    def save_preference(self, name, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences(name, value) VALUES(?,?)", (name, value))

    def _move_single_resume(self):
        """Versi lama menyimpan satu CV sebagai preferensi; pindahkan sekali ke tabel resumes."""
        try:
            data = resume.normalize(json.loads(self.preference("resume") or "null"))
        except ValueError:
            return
        with self.db:
            if not resume.is_empty(data):
                self._insert_resume(resume.DEFAULT_LABEL, data)
            self.db.execute("DELETE FROM preferences WHERE name='resume'")

    def _insert_resume(self, label, data):
        key = uuid4().hex
        self.db.execute("INSERT INTO resumes VALUES (?,?,?,?)",
                        (key, label, json.dumps(data, ensure_ascii=False), now()))
        return key

    def resumes(self):
        return [{"id": r["id"], "label": r["label"], "updated": r["updated"],
                 "resume": resume.normalize(json.loads(r["data"]))}
                for r in self.db.execute("SELECT * FROM resumes ORDER BY rowid")]

    def add_resume(self, label, data):
        """ID CV baru, atau None bila jumlah maksimal sudah tercapai."""
        if self.db.execute("SELECT count(*) FROM resumes").fetchone()[0] >= MAX_RESUMES:
            return None
        with self.db:
            return self._insert_resume(label, data)

    def save_resume(self, key, label, data):
        with self.db:
            return self.db.execute("UPDATE resumes SET label=?, data=?, updated=? WHERE id=?",
                                   (label, json.dumps(data, ensure_ascii=False), now(), key)).rowcount > 0

    def delete_resume(self, key):
        with self.db:
            self.db.execute("DELETE FROM resumes WHERE id=?", (key,))

    def record(self, job, *, favorite=None, stage=None, note=None):
        key = job_key(job)
        with self.db:
            self.db.execute("""
                INSERT INTO jobs VALUES (?, ?, coalesce(?,0), coalesce(?,''), coalesce(?,''), ?)
                ON CONFLICT(id) DO UPDATE SET job=excluded.job, updated=excluded.updated,
                    favorite=coalesce(?,favorite), stage=coalesce(?,stage), note=coalesce(?,note)
            """, (key, json.dumps(job, ensure_ascii=False), favorite, stage, note,
                  now(), favorite, stage, note))
            self.db.execute("DELETE FROM jobs WHERE id=? AND favorite=0 AND stage=''", (key,))

    def library(self):
        return {r["id"]: dict(r) for r in self.db.execute("SELECT * FROM jobs ORDER BY updated DESC, rowid DESC")}

    def archive(self, options, status, jobs):
        return self.capture(options, status, jobs)[0]

    def capture(self, options, status, jobs):
        stamp = now()
        with self.db:
            jobs, previous = self.catalog.capture(jobs, stamp)
            options = dict(options, new_count=len(jobs)-len(previous), known_count=len(previous))
            inserted = self.db.execute("INSERT INTO searches(time,options,status,count,results) VALUES(?,?,?,?,?)",
                            (stamp, json.dumps(options), status, len(jobs), json.dumps(jobs, ensure_ascii=False)))
            self.db.execute("DELETE FROM searches WHERE id NOT IN (SELECT id FROM searches ORDER BY id DESC LIMIT ?)",
                            (MAX_HISTORY,))

        return inserted.lastrowid, jobs, previous

    def enrich_results(self, history_id, jobs, updates):
        """Simpan perubahan tanpa mengubah tahap, favorit, atau catatan."""
        with self.db:
            if history_id is not None:
                self.db.execute("UPDATE searches SET results=? WHERE id=?",
                                (json.dumps(jobs, ensure_ascii=False), history_id))
            for job in updates:
                self.catalog.update_details(job)
                self.db.execute("UPDATE jobs SET job=? WHERE id=?",
                                (json.dumps(job, ensure_ascii=False), job_key(job)))

    def history(self):
        return self.db.execute("SELECT id,time,options,status,count FROM searches ORDER BY id DESC").fetchall()

    def restore(self, key):
        entry = self.db.execute("SELECT * FROM searches WHERE id=?", (key,)).fetchone()
        if entry is None:
            raise ValueError("Riwayat ini sudah dihapus.")
        return json.loads(entry["options"]), json.loads(entry["results"])

    def forget(self, key):
        with self.db:
            self.db.execute("DELETE FROM searches WHERE id=?", (key,))

    def log(self, level, source, message, run=""):
        with self.db:
            entry = self.db.execute("INSERT INTO events(time,run,level,source,message) VALUES(?,?,?,?,?)",
                                    (now(), run, level, source, message))
            self.db.execute("DELETE FROM events WHERE id<=?", (entry.lastrowid - MAX_LOGS,))

    def events(self, level="", source="", query=""):
        return self.db.execute("""
            SELECT time,level,source,run,message FROM events
            WHERE (?='' OR level=?) AND (?='' OR source=?)
              AND instr(lower(message || ' ' || run || ' ' || source || ' ' || time), lower(?))>0
            ORDER BY id DESC
        """, (level, level, source, source, query.strip())).fetchall()

    def clear_log(self):
        with self.db:
            self.db.execute("DELETE FROM events")
