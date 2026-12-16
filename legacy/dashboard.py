"""Ringkasan interaktif dari arsip lokal lowongan unik."""
from collections import Counter
from datetime import date
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QPushButton, QScrollArea, QWidget)
from desk_widgets import PORTALS, button, column, label, page_header, row
from desktop_style import set_tone
from results_filters import monthly_floor
from vacancies import deadline_state, iso_date, job_key

SALARY_BINS = ("< Rp 5 jt", "Rp 5 – < 10 jt", "Rp 10 – < 15 jt", "Rp 15 – < 20 jt", "≥ Rp 20 jt")


def salary_band(job):
    amount = monthly_floor(job)
    return SALARY_BINS[min(4, int(amount // 5_000_000))] if amount else ""


def terms(job):
    return {" ".join(term.split()).casefold() for term in
            re.split(r"[,;|\n•]", str(job.get("skills") or "")) if term.strip()}


def company(job):
    value = " ".join(str(job.get("company") or "").split()).casefold()
    return "" if value in {"pengiklan anonim", "private advertiser", "confidential", "anonymous"} else value


def metrics(jobs, today):
    counts = Counter(deadline_state(j, today) for j in jobs)
    return (len(jobs), counts["today"] + counts["soon"], counts["expired"], counts["unknown"])


def panel():
    frame = QFrame()
    frame.setObjectName("card")
    return frame, column(frame, 18, 6)


class Dashboard(QScrollArea):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setObjectName("page")
        self.body = QWidget()
        self.body.setObjectName("workspace")
        self.setWidget(self.body)
        area = column(self.body, 24, 16)
        self.portal = QComboBox()
        self.portal.addItem("Semua portal", "")
        for source, name in PORTALS.items():
            self.portal.addItem(name, source)
        self.period = QComboBox()
        for text, value in (("Seluruh arsip", 0), ("Baru hari ini", 1),
                            ("Baru 7 hari", 7), ("Baru 30 hari", 30)):
            self.period.addItem(text, value)
        self.meta = page_header(area, "Dashboard", " ", self.portal, self.period,
                                button("Buka arsip", lambda: self.open_subset(self.jobs, "Pilihan dashboard"),
                                       "folder", "primary"))
        self.grid = QGridLayout()
        self.grid.setSpacing(14)
        area.addLayout(self.grid)
        area.addStretch()
        self.period.currentIndexChanged.connect(self.refresh)
        self.portal.currentIndexChanged.connect(self.refresh)
        self.jobs = []

    def open_subset(self, jobs, name):
        self.owner.open_archive({job_key(j) for j in jobs}, name)

    def distribution(self, name, items, denominator, select, note, tone):
        frame, box = panel()
        box.addWidget(label(name, "heading"))
        explanation = label(note, "muted")
        explanation.setWordWrap(True)
        box.addWidget(explanation)
        box.addSpacing(6)
        if not items:
            empty = label("Belum ada data untuk pilihan ini.", "muted")
            empty.setMinimumHeight(75)
            empty.setAlignment(Qt.AlignCenter)
            box.addWidget(empty)
        for text, count, key in items:
            btn = QPushButton()
            btn.setObjectName("rank")
            btn.setFixedHeight(32)
            btn.setAccessibleName(f"{text}, {count} lowongan")
            btn.setToolTip(f"{text}  •  {count} lowongan  •  klik untuk membuka daftar")
            btn.setCursor(Qt.PointingHandCursor)
            line = QHBoxLayout(btn)
            line.setContentsMargins(6, 0, 6, 0)
            line.setSpacing(10)
            caption = label(text)
            caption.setFixedWidth(136)
            caption.setText(QFontMetrics(caption.font()).elidedText(text, Qt.ElideRight, 134))
            line.addWidget(caption)
            track = QFrame()
            track.setObjectName("track")
            track.setFixedHeight(8)
            segments = QHBoxLayout(track)
            segments.setContentsMargins(0, 0, 0, 0)
            segments.setSpacing(0)
            fill = QFrame()
            fill.setObjectName("fill")
            set_tone(fill, tone)
            segments.addWidget(fill, count)
            if denominator > count:
                segments.addStretch(denominator-count)
            line.addWidget(track, 1)
            value = label(str(count), "caption")
            value.setFixedWidth(41)
            value.setAlignment(Qt.AlignVCenter | Qt.AlignRight)
            line.addWidget(value)
            btn.clicked.connect(lambda _, k=key, t=text: self.open_subset(
                [j for j in self.jobs if select(j, k)], t))
            box.addWidget(btn)
        box.addStretch()
        return frame

    def refresh(self):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        today = date.today()
        source, days = self.portal.currentData(), self.period.currentData()
        entries = self.owner.store.catalog.entries()
        self.jobs = [j for j, first, _ in entries
                     if (not source or j.get("source") == source)
                     and (not days or 0 <= (today - iso_date(first)).days < days)]
        jobs = self.jobs
        last = entries[0][2][:16].replace("T", " ") if entries else "belum ada pencarian"
        self.meta.setText(f"Arsip lokal  ·  Terakhir terlihat {last}  ·  Periode mengikuti waktu pertama ditemukan. "
                          "Klik angka atau batang untuk membuka daftar.")
        names = ("Lowongan unik", "Tutup dalam 7 hari", "Kedaluwarsa", "Tanpa tanggal")
        descriptions = ("Sesuai filter", "Termasuk hari ini", "Tenggat sudah lewat", "Status belum diketahui")
        for i, (name, count) in enumerate(zip(names, metrics(jobs, today))):
            frame, box = panel()
            dot = label("", "dot")
            dot.setFixedSize(8, 8)
            set_tone(dot, str(i + 1))
            head = row(box, dot, label(name, "caption"), None)
            head.setSpacing(8)
            link = button(f"{count:,}".replace(",", "."), lambda _, n=i: self.deadlines(n), style="total")
            set_tone(link, str(i + 1))
            link.setAccessibleName(f"{count} {name}")
            link.setToolTip("Klik untuk membuka daftar")
            box.addWidget(link)
            box.addWidget(label(descriptions[i], "muted"))
            self.grid.addWidget(frame, 0, i)
            self.grid.setColumnStretch(i, 1)

        companies = Counter(company(j) for j in jobs if company(j))
        titles = {company(j): str(j["company"]) for j in jobs if company(j)}
        skills = Counter(t for j in jobs for t in sorted(terms(j)))
        labels = {}
        for j in jobs:
            for part in re.split(r"[,;|\n•]", str(j.get("skills") or "")):
                labels[" ".join(part.split()).casefold()] = part.strip()
        salary = Counter(salary_band(j) for j in jobs if salary_band(j))
        portals = Counter(j["source"] for j in jobs)
        top_companies = [(titles[k], n, k) for k, n in companies.most_common(5)]
        top_skills = [(labels[k], n, k) for k, n in skills.most_common(5)]
        top_portals = [(PORTALS.get(k, k), n, k) for k, n in portals.most_common()]
        bands = [(k, salary[k], k) for k in SALARY_BINS if salary[k]]
        self.grid.addWidget(self.distribution("Perusahaan teratas", top_companies, max(companies.values(), default=0),
           lambda j, k: company(j) == k, "Jumlah lowongan per perusahaan · lima teratas", "1"), 1, 0, 1, 2)
        self.grid.addWidget(self.distribution("Keahlian yang dicari", top_skills, max(skills.values(), default=0),
           lambda j, k: k in terms(j), f"{sum(bool(terms(j)) for j in jobs)} lowongan mencantumkan keahlian · lima teratas", "2"), 1, 2, 1, 2)
        self.grid.addWidget(self.distribution("Sumber lowongan", top_portals, max(portals.values(), default=0),
           lambda j, k: j["source"] == k, "Jumlah lowongan unik per portal", "3"), 2, 0, 1, 2)
        self.grid.addWidget(self.distribution("Gaji minimum per bulan", bands, max(salary.values(), default=0),
           lambda j, k: salary_band(j) == k, f"{sum(salary.values())} dari {len(jobs)} lowongan memiliki batas bawah bulanan IDR", "4"), 2, 2, 1, 2)

    def deadlines(self, idx):
        groups = (None, {"today", "soon"}, {"expired"}, {"unknown"})
        title = ("Semua lowongan", "Tutup dalam 7 hari", "Kedaluwarsa", "Tanpa tanggal")[idx]
        self.open_subset([j for j in self.jobs if not idx or deadline_state(j, date.today()) in groups[idx]], title)
