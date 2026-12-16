"""Halaman Buat CV: formulir di kiri, pratinjau A4 yang sama dengan PDF di kanan."""
import json
import re
import sqlite3
from collections import Counter

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAbstractTextDocumentLayout, QColor, QImage, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget)

import resume
import resume_qt
from desk_widgets import button, column, label, page_header, row

SAMPLE = {
    "name": "Rina Putri Lestari", "headline": "Data Analyst · SQL, Python, Power BI",
    "email": "rina.lestari@email.com", "phone": "0812-3456-7890", "location": "Bandung, Jawa Barat",
    "links": "linkedin.com/in/rinalestari\ngithub.com/rinalestari",
    "summary": "Data analyst dengan pengalaman 3 tahun mengolah data penjualan dan operasional. "
               "Terbiasa membangun dashboard Power BI dan otomatisasi laporan dengan Python sehingga "
               "keputusan bisnis dapat diambil lebih cepat.",
    "experience": [
        {"role": "Data Analyst", "org": "PT Contoh Niaga Digital", "place": "Jakarta (Hybrid)",
         "start": "Mar 2023", "end": "",
         "details": "Membangun 12 dashboard Power BI untuk tim penjualan dan keuangan\n"
                    "Mengotomatiskan laporan mingguan dengan Python, menghemat 6 jam kerja per minggu\n"
                    "Menganalisis churn pelanggan dan menurunkan angka churn 8% dalam dua kuartal"},
        {"role": "Junior Data Analyst", "org": "CV Contoh Retail", "place": "Bandung",
         "start": "Jan 2022", "end": "Feb 2023",
         "details": "Menyusun query SQL untuk laporan stok harian 40 cabang\nMembersihkan dan memvalidasi data transaksi"},
    ],
    "education": [{"degree": "S1 Sistem Informasi", "school": "Universitas Contoh", "place": "Bandung",
                   "start": "2017", "end": "2021", "details": "IPK 3,62 / 4,00"}],
    "projects": [{"role": "Dashboard Harga Pangan", "org": "Proyek pribadi", "place": "", "start": "2024",
                  "end": "2024", "details": "Mengolah data harga dari 34 provinsi dan menyajikannya di Tableau Public"}],
    "skills": "SQL, Python, Power BI, Tableau, Excel, Statistik, Data Cleaning, Komunikasi",
    "certifications": "Google Data Analytics Professional Certificate (2023)\nMicrosoft PL-300 Power BI Data Analyst (2024)",
    "languages": "Indonesia — penutur asli\nInggris — profesional (TOEFL ITP 560)",
}

PLACEHOLDERS = {
    "experience": {"role": "Posisi, mis. Data Analyst", "org": "Perusahaan", "place": "Kota / Remote",
                   "start": "Mulai, mis. Jan 2023", "end": "Selesai (kosong = sekarang)",
                   "details": "Satu pencapaian per baris. Mulai dengan kata kerja dan cantumkan angka bila ada."},
    "education": {"degree": "Gelar & jurusan, mis. S1 Informatika", "school": "Kampus / sekolah", "place": "Kota",
                  "start": "Masuk", "end": "Lulus", "details": "IPK, prestasi, atau tugas akhir (opsional)"},
    "projects": {"role": "Nama proyek atau peran", "org": "Organisasi / klien (opsional)", "place": "Kota (opsional)",
                 "start": "Mulai", "end": "Selesai", "details": "Apa yang Anda kerjakan dan hasilnya. Satu poin per baris."},
}
TITLES = {"experience": "Pengalaman", "education": "Pendidikan", "projects": "Proyek"}


def text_box(placeholder, height):
    box = QPlainTextEdit()
    box.setPlaceholderText(placeholder)
    box.setFixedHeight(height)
    box.setTabChangesFocus(True)
    return box


def line(placeholder):
    entry = QLineEdit()
    entry.setPlaceholderText(placeholder)
    entry.setAccessibleName(placeholder)
    entry.setToolTip(placeholder)
    return entry


def page_images(data, width, ratio=1.0):
    """Gambar setiap halaman A4 dengan skala tertentu, sama seperti hasil PDF."""
    doc = resume_qt.qt_document(data)
    body = doc.pageSize()
    dpi = resume.LAYOUT_DPI
    page_w, page_h = resume.PAGE_MM[0] / 25.4 * dpi, resume.PAGE_MM[1] / 25.4 * dpi
    margin_x, margin_y = resume.MARGIN_MM[0] / 25.4 * dpi, resume.MARGIN_MM[1] / 25.4 * dpi
    scale = width / page_w
    images = []
    for index in range(max(1, doc.pageCount())):
        image = QImage(int(width * ratio), int(page_h * scale * ratio), QImage.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(QColor("#ffffff"))
        painter = QPainter(image)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        painter.scale(scale, scale)
        painter.translate(margin_x, margin_y - index * body.height())
        context = QAbstractTextDocumentLayout.PaintContext()
        context.palette.setColor(QPalette.Text, QColor("#111827"))
        context.clip = QRectF(0, index * body.height(), body.width(), body.height())
        painter.setClipRect(context.clip)
        doc.documentLayout().draw(painter, context)
        painter.end()
        images.append(image)
    return images


class Entry(QFrame):
    changed = Signal()
    move = Signal(object, int)
    remove = Signal(object)

    def __init__(self, kind, values):
        super().__init__()
        self.kind = kind
        self.setObjectName("entry")
        hints = PLACEHOLDERS[kind]
        keys = resume.ENTRY_LISTS[kind]
        area = column(self, 12, 8)
        self.caption = label("", "kicker")
        self.up = button("", lambda: self.move.emit(self, -1), "up", "iconMini")
        self.down = button("", lambda: self.move.emit(self, 1), "chevron", "iconMini")
        drop = button("", lambda: self.remove.emit(self), "trash", "iconMini")
        self.up.setToolTip("Pindah ke atas")
        self.down.setToolTip("Pindah ke bawah")
        drop.setToolTip("Hapus entri ini")
        row(area, self.caption, None, self.up, self.down, drop).setSpacing(4)
        self.fields = {key: line(hints[key]) for key in keys if key != "details"}
        self.fields["details"] = text_box(hints["details"], 100)
        grid = QGridLayout()
        grid.setSpacing(8)
        grid.addWidget(self.fields[keys[0]], 0, 0, 1, 3)
        grid.addWidget(self.fields[keys[1]], 1, 0, 1, 3)
        grid.addWidget(self.fields["place"], 2, 0)
        grid.addWidget(self.fields["start"], 2, 1)
        grid.addWidget(self.fields["end"], 2, 2)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(2, 2)
        area.addLayout(grid)
        area.addWidget(self.fields["details"])
        for key, widget in self.fields.items():
            if isinstance(widget, QPlainTextEdit):
                widget.setPlainText(values.get(key, ""))
            else:
                widget.setText(values.get(key, ""))
            widget.textChanged.connect(self.changed)

    def value(self):
        return {key: (w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text())
                for key, w in self.fields.items()}


class EntryList(QWidget):
    changed = Signal()

    def __init__(self, kind, add_text):
        super().__init__()
        self.kind = kind
        area = column(self, gap=10)
        self.holder = QVBoxLayout()
        self.holder.setSpacing(10)
        area.addLayout(self.holder)
        self.empty = label("Belum ada entri.", "muted")
        area.addWidget(self.empty)
        row(area, button(add_text, lambda: self.add(focus=True), "plus", "link"), None)
        self.items = []

    def set_entries(self, values):
        for item in self.items:
            item.setParent(None)
            item.deleteLater()
        self.items = []
        for value in values:
            self.add(value, notify=False)
        self.sync()

    def add(self, value=None, notify=True, focus=False):
        item = Entry(self.kind, value or resume.blank_entry(self.kind))
        item.changed.connect(self.changed)
        item.move.connect(self.shift)
        item.remove.connect(self.drop)
        self.items.append(item)
        self.holder.addWidget(item)
        self.sync()
        if focus:
            next(iter(item.fields.values())).setFocus()
        if notify:
            self.changed.emit()

    def shift(self, item, step):
        index = self.items.index(item)
        target = index + step
        if 0 <= target < len(self.items):
            self.items.insert(target, self.items.pop(index))
            self.holder.insertWidget(target, item)
            self.sync()
            self.changed.emit()

    def drop(self, item):
        if any(v.strip() for v in item.value().values()) and QMessageBox.question(
                self, "Hapus entri", "Hapus entri ini dari CV?") != QMessageBox.Yes:
            return
        self.items.remove(item)
        item.setParent(None)
        item.deleteLater()
        self.sync()
        self.changed.emit()

    def sync(self):
        self.empty.setVisible(not self.items)
        for i, item in enumerate(self.items):
            item.caption.setText(f"{TITLES[self.kind].upper()} {i + 1}")
            item.up.setEnabled(i > 0)
            item.down.setEnabled(i < len(self.items) - 1)

    def values(self):
        return [item.value() for item in self.items]


def section(layout, title, hint=""):
    frame = QFrame()
    frame.setObjectName("card")
    box = column(frame, 18, 8)
    box.addWidget(label(title, "heading"))
    if hint:
        note = label(hint, "muted")
        note.setWordWrap(True)
        box.addWidget(note)
    box.addSpacing(4)
    layout.addWidget(frame)
    return box


class ResumePage(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.loading = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.update_preview)
        self.dirty = False
        area = column(self, 24, 14)
        self.clear_btn = button("Kosongkan", self.clear, "trash")
        self.sample_btn = button("Isi contoh", self.fill_sample, "document", "link")
        self.use_btn = button("Pakai untuk Cocokkan CV", self.use_for_match, "check")
        self.use_btn.setToolTip("Gunakan CV ini untuk menghitung skor kecocokan di tabel lowongan")
        self.docx_btn = button("DOCX", lambda: self.export("docx"), "download")
        self.docx_btn.setToolTip("Simpan sebagai dokumen Word yang bisa disunting")
        self.pdf_btn = button("Ekspor PDF", lambda: self.export("pdf"), "download", "primary")
        page_header(area, "Buat CV", "Susun CV yang rapi dan ramah ATS. Perubahan tersimpan otomatis di komputer ini.",
                    self.sample_btn, self.clear_btn, self.use_btn, self.docx_btn, self.pdf_btn)
        body = QHBoxLayout()
        body.setSpacing(18)
        area.addLayout(body, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(440)
        form_host = QWidget()
        form_host.setObjectName("workspace")
        scroll.setWidget(form_host)
        form = column(form_host, gap=14)
        form.setContentsMargins(0, 0, 10, 0)
        body.addWidget(scroll, 5)

        box = section(form, "Data diri")
        self.fields = {}
        for key, title, hint in (("name", "Nama lengkap", "mis. Rina Putri Lestari"),
                                 ("headline", "Judul profesional", "mis. Data Analyst · SQL, Python"),
                                 ("email", "Email", "nama@email.com"), ("phone", "Telepon", "08xx-xxxx-xxxx"),
                                 ("location", "Domisili", "Kota, Provinsi")):
            self.fields[key] = line(hint)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(5)
        for i, (key, title) in enumerate((("name", "Nama lengkap"), ("headline", "Judul profesional"))):
            grid.addWidget(label(title, "caption"), i * 2, 0, 1, 2)
            grid.addWidget(self.fields[key], i * 2 + 1, 0, 1, 2)
        grid.addWidget(label("Email", "caption"), 4, 0)
        grid.addWidget(label("Telepon", "caption"), 4, 1)
        grid.addWidget(self.fields["email"], 5, 0)
        grid.addWidget(self.fields["phone"], 5, 1)
        grid.addWidget(label("Domisili", "caption"), 6, 0, 1, 2)
        grid.addWidget(self.fields["location"], 7, 0, 1, 2)
        box.addLayout(grid)
        box.addWidget(label("Tautan (satu per baris)", "caption"))
        self.fields["links"] = text_box("linkedin.com/in/nama\ngithub.com/nama atau portofolio", 62)
        box.addWidget(self.fields["links"])
        self.email_hint = label("", "muted")
        box.addWidget(self.email_hint)

        box = section(form, "Ringkasan", "2–4 kalimat tentang keahlian utama dan nilai yang Anda bawa.")
        self.fields["summary"] = text_box("Contoh: Data analyst dengan 3 tahun pengalaman…", 96)
        box.addWidget(self.fields["summary"])
        self.summary_count = label("", "muted")
        box.addWidget(self.summary_count)

        self.lists = {}
        for kind, title, hint, add_text in (
                ("experience", "Pengalaman kerja", "Urutkan dari yang terbaru. Tulis pencapaian, bukan sekadar tugas.",
                 "Tambah pengalaman"),
                ("education", "Pendidikan", "Cantumkan pendidikan terakhir yang relevan.", "Tambah pendidikan"),
                ("projects", "Proyek & organisasi", "Opsional, berguna untuk fresh graduate atau portofolio.",
                 "Tambah proyek")):
            box = section(form, title, hint)
            self.lists[kind] = EntryList(kind, add_text)
            self.lists[kind].changed.connect(self.schedule)
            box.addWidget(self.lists[kind])

        box = section(form, "Keahlian", "Pisahkan dengan koma. Gunakan istilah yang sama dengan lowongan.")
        self.fields["skills"] = text_box("SQL, Python, Power BI, Komunikasi", 70)
        box.addWidget(self.fields["skills"])
        self.suggest_title = label("SERING DICARI DI LOWONGAN ANDA", "kicker")
        box.addWidget(self.suggest_title)
        self.suggest_holder = QWidget()
        self.suggest_layout = QGridLayout(self.suggest_holder)
        self.suggest_layout.setContentsMargins(0, 0, 0, 0)
        self.suggest_layout.setSpacing(6)
        box.addWidget(self.suggest_holder)

        box = section(form, "Sertifikasi & bahasa", "Satu item per baris.")
        box.addWidget(label("Sertifikasi", "caption"))
        self.fields["certifications"] = text_box("mis. Google Data Analytics (2023)", 66)
        box.addWidget(self.fields["certifications"])
        box.addWidget(label("Bahasa", "caption"))
        self.fields["languages"] = text_box("mis. Inggris — profesional", 66)
        box.addWidget(self.fields["languages"])
        form.addStretch()

        side = QVBoxLayout()
        side.setSpacing(10)
        body.addLayout(side, 6)
        self.template = QComboBox()
        for key, name in resume.TEMPLATES.items():
            self.template.addItem(name, key)
        self.template.setToolTip("ATS klasik paling aman untuk sistem penyaring otomatis")
        self.lang = QComboBox()
        self.lang.addItem("Judul bagian: Indonesia", "id")
        self.lang.addItem("Section titles: English", "en")
        self.pages_label = label("", "muted")
        row(side, label("Pratinjau", "heading"), self.pages_label, None, self.template, self.lang)
        self.canvas = QScrollArea()
        self.canvas.setObjectName("canvas")
        self.canvas.setWidgetResizable(True)
        self.canvas.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setObjectName("canvasBody")
        self.paper = column(holder, 18, 14)
        self.canvas.setWidget(holder)
        side.addWidget(self.canvas, 1)
        self.status = label("", "muted")
        side.addWidget(self.status)

        for key, widget in self.fields.items():
            widget.textChanged.connect(self.schedule)
        self.template.currentIndexChanged.connect(self.schedule)
        self.lang.currentIndexChanged.connect(self.schedule)
        self.load()

    # ---- data ----
    def data(self):
        values = {key: (w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text())
                  for key, w in self.fields.items()}
        values.update({kind: lst.values() for kind, lst in self.lists.items()})
        values["template"] = self.template.currentData()
        values["lang"] = self.lang.currentData()
        return resume.normalize(values)

    def set_data(self, data):
        data = resume.normalize(data)
        self.loading = True
        for key, widget in self.fields.items():
            if isinstance(widget, QPlainTextEdit):
                widget.setPlainText(data[key])
            else:
                widget.setText(data[key])
        for kind, lst in self.lists.items():
            lst.set_entries(data[kind])
        self.template.setCurrentIndex(max(0, self.template.findData(data["template"])))
        self.lang.setCurrentIndex(max(0, self.lang.findData(data["lang"])))
        self.loading = False
        self.update_preview()

    def load(self):
        try:
            stored = json.loads(self.owner.store.preference("resume", "{}"))
        except (sqlite3.Error, ValueError):
            stored = {}
        data = resume.normalize(stored)
        if not stored:
            data["experience"] = [resume.blank_entry("experience")]
            data["education"] = [resume.blank_entry("education")]
        self.set_data(data)

    def flush(self):
        if not self.dirty:
            return
        try:
            self.owner.store.save_preference("resume", json.dumps(self.data(), ensure_ascii=False))
            self.dirty = False
        except sqlite3.Error:
            self.status.setText("CV belum tersimpan. Periksa izin penyimpanan.")

    # ---- reaksi ----
    def schedule(self):
        if self.loading:
            return
        self.dirty = True
        self.timer.start(300)

    def update_preview(self):
        data = self.data()
        self.flush()
        while self.paper.count():
            widget = self.paper.takeAt(0).widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        width = max(360, min(680, self.canvas.viewport().width() - 40))
        ratio = self.devicePixelRatioF() or 1.0
        images = page_images(data, width, ratio)
        for image in images:
            sheet = QLabel()
            sheet.setObjectName("sheet")
            sheet.setPixmap(QPixmap.fromImage(image))
            self.paper.addWidget(sheet, 0, Qt.AlignHCenter)
        self.paper.addStretch()
        self.pages_label.setText(f"{len(images)} halaman" + ("  ·  idealnya 1–2 halaman" if len(images) > 2 else ""))
        email = data["email"].strip()
        self.email_hint.setText("Format email tampaknya belum benar." if email and not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email) else "")
        words = len(data["summary"].split())
        self.summary_count.setText(f"{words} kata" + ("  ·  sebaiknya di bawah 80 kata" if words > 80 else ""))
        self.suggest(data)
        self.status.setText("Tersimpan otomatis" if not self.dirty else "")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.isVisible():
            self.timer.start(150)

    def demanded(self):
        try:
            entries = self.owner.store.catalog.entries()
        except sqlite3.Error:
            return []
        counts, names = Counter(), {}
        for job, *_ in entries:
            for part in re.split(r"[,;|\n•]", str(job.get("skills") or "")):
                term = " ".join(part.split())
                if 1 < len(term) <= 40:
                    counts[term.casefold()] += 1
                    names.setdefault(term.casefold(), term)
        return [names[key] for key, _ in counts.most_common(40)]

    def suggest(self, data):
        while self.suggest_layout.count():
            widget = self.suggest_layout.takeAt(0).widget()
            widget.setParent(None)
            widget.deleteLater()
        terms = resume.missing_skills(data, self.demanded(), 8)
        self.suggest_title.setVisible(bool(terms))
        self.suggest_holder.setVisible(bool(terms))
        for i, term in enumerate(terms):
            chip = button(f"+ {term}", lambda _, t=term: self.add_skill(t), style="chip")
            chip.setToolTip("Tambahkan ke keahlian bila memang Anda kuasai")
            self.suggest_layout.addWidget(chip, i // 3, i % 3)

    def add_skill(self, term):
        box = self.fields["skills"]
        current = box.toPlainText().rstrip().rstrip(",")
        box.setPlainText(f"{current}, {term}" if current else term)

    def refresh(self):
        self.update_preview()

    # ---- aksi ----
    def fill_sample(self):
        if not resume.is_empty(self.data()) and QMessageBox.question(
                self, "Isi contoh", "Ganti isi CV saat ini dengan contoh fiktif?") != QMessageBox.Yes:
            return
        self.set_data(dict(SAMPLE, template=self.template.currentData(), lang=self.lang.currentData()))
        self.dirty = True
        self.flush()

    def clear(self):
        if QMessageBox.question(self, "Kosongkan CV", "Hapus seluruh isi CV? Tindakan ini tidak bisa dibatalkan.") \
                != QMessageBox.Yes:
            return
        self.set_data(dict(resume.blank(), template=self.template.currentData(), lang=self.lang.currentData()))
        self.dirty = True
        self.flush()
        self.owner.audit("Info", "CV", "Isi CV builder dikosongkan")

    def use_for_match(self):
        data = self.data()
        if resume.is_empty(data):
            QMessageBox.information(self, "Cocokkan CV", "Isi CV terlebih dahulu.")
            return
        self.owner.set_cv(resume.to_text(data))
        self.status.setText("CV dipakai untuk pencocokan. Skor tampil di kolom Skor CV pada Pencarian.")

    def export(self, fmt):
        data = self.data()
        if not data["name"].strip():
            QMessageBox.information(self, "Ekspor CV", "Isi nama lengkap terlebih dahulu.")
            self.fields["name"].setFocus()
            return
        base = re.sub(r"[^\w\- ]", "", data["name"]).strip().replace(" ", "_") or "CV"
        filters = {"pdf": "PDF (*.pdf)", "docx": "Dokumen Word (*.docx)"}
        path, _ = QFileDialog.getSaveFileName(self, "Simpan CV", f"CV_{base}.{fmt}", filters[fmt])
        if not path:
            return
        if not path.lower().endswith("." + fmt):
            path += "." + fmt
        try:
            (resume.save_pdf if fmt == "pdf" else resume.save_docx)(data, path)
        except Exception as exc:
            self.owner.audit("Gagal", "CV", f"Ekspor CV gagal • {type(exc).__name__}")
            QMessageBox.warning(self, "Ekspor gagal", str(exc) or type(exc).__name__)
            return
        self.owner.audit("Info", "CV", f"CV diekspor • {fmt.upper()}")
        self.status.setText(f"CV tersimpan di {path}")
