"""Riwayat, log aktivitas, CV, dan pelacakan lamaran."""
import csv
import json
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QComboBox, QFileDialog, QDialog, QMessageBox, QPlainTextEdit, QTableWidgetItem,
)

from desk_widgets import Cell, PORTALS, button, card, column, field, grid, label, page_header, row
from cv_match import read_cv
from workspace_data import STAGES, MAX_HISTORY, MAX_LOGS, job_key


def stamp(value):
    return datetime.fromisoformat(value).strftime("%d/%m/%Y   %H.%M.%S")


def set_cells(table, r, values):
    for c, value in enumerate(values):
        cell = QTableWidgetItem(str(value))
        cell.setToolTip(str(value))
        table.setItem(r, c, cell)


class History(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        area = column(self, 24, 14)
        self.restore = button("Buka hasil", self.load, "folder")
        self.repeat = button("Cari ulang", lambda: self.load(True), "refresh", "primary")
        self.remove = button("Hapus", self.forget, "trash")
        self.logs = button("Log sesi", self.log_session, "log")
        page_header(area, "Riwayat pencarian",
                    f"{MAX_HISTORY} pencarian terakhir disimpan di komputer ini. "
                    "Pilih baris untuk membuka hasil tanpa internet.",
                    self.remove, self.logs, self.restore, self.repeat)
        self.table = grid(["Waktu", "Kata kunci", "Lokasi", "Portal", "Hasil", "Status"],
                          [173, None, 150, 80, 75, 132], 48)
        self.table.setItemDelegateForColumn(5, Cell(self.table, "status"))
        self.table.cellActivated.connect(lambda *_: self.load())
        self.empty = label("Belum ada pencarian tersimpan. Hasil pencarian akan muncul di sini.", "status")
        self.empty.setAlignment(Qt.AlignCenter)
        box = card(area)
        box.addWidget(self.empty)
        box.addWidget(self.table)
        self.info = label("", "status")
        self.info.setWordWrap(True)
        area.addWidget(self.info)
        self.items = []
        self.table.itemSelectionChanged.connect(self.selection)

    def refresh(self):
        self.items = self.owner.store.history()
        self.table.setRowCount(len(self.items))
        self.empty.setVisible(not self.items)
        self.table.setVisible(bool(self.items))
        for i, entry in enumerate(self.items):
            opt = json.loads(entry["options"])
            set_cells(self.table, i, [stamp(entry["time"]), opt["keywords"], opt["location"],
                                       len(opt["sources"]), entry["count"], entry["status"]])
        if self.items:
            self.table.selectRow(0)
        self.selection()

    def selection(self):
        idx = self.table.currentRow()
        selected = bool(self.table.selectedItems()) and 0 <= idx < len(self.items)
        self.logs.setEnabled(selected)
        for btn in (self.restore, self.repeat, self.remove):
            btn.setEnabled(selected and not self.owner.running)
        text = ""
        if selected:
            opt = json.loads(self.items[idx]["options"])
            names = ", ".join(PORTALS.get(k, k) for k in opt["sources"])
            text = f"{names}   •   {opt['pages']} halaman   •   " + ("Detail lengkap" if opt["details"] else "Ringkasan")
            if "new_count" in opt:
                text += f"   •   {opt['new_count']} baru   •   {opt['known_count']} sudah ada"
        self.info.setText("Tunggu pencarian aktif selesai." if self.owner.running else text)

    def log_session(self):
        opt = json.loads(self.items[self.table.currentRow()]["options"])
        self.owner.show_run(opt.get("run", ""))

    def load(self, repeat=False):
        if self.owner.running or not self.table.selectedItems():
            return
        try:
            options, jobs = self.owner.store.restore(self.items[self.table.currentRow()]["id"])
        except ValueError as exc:
            QMessageBox.warning(self, "Riwayat", str(exc))
            self.refresh()
            return
        self.owner.restore_search(options, jobs, repeat, self.items[self.table.currentRow()]["id"])

    def forget(self):
        if QMessageBox.question(self, "Hapus riwayat", "Hapus riwayat sesi ini? Arsip, favorit, dan lamaran tetap tersimpan.") == QMessageBox.Yes:
            self.owner.store.forget(self.items[self.table.currentRow()]["id"])
            self.owner.audit("Info", "Riwayat", "Satu pencarian dihapus")
            self.refresh()


class Activity(QWidget):
    HEADERS = ["Waktu", "Level", "Sumber", "Sesi", "Aktivitas"]

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        area = column(self, 24, 14)
        self.count = label("", "count")
        page_header(area, "Log aktivitas",
                    f"{MAX_LOGS:,} kejadian terbaru disimpan lokal. Pilih baris untuk melihat pesan lengkap.".replace(",", "."),
                    self.count, button("Bersihkan", self.clear, "trash"),
                    button("Ekspor CSV", self.export, "download", "primary"))
        self.query = field("Cari log", "search")
        self.query.setPlaceholderText("Cari aktivitas, sesi, atau kode HTTP")
        self.level = QComboBox()
        self.level.addItems(["Semua level", "Info", "Detail", "Peringatan", "Gagal"])
        self.source = QComboBox()
        self.source.addItems(["Semua sumber", *PORTALS.values(), "Sistem", "Pencarian", "Favorit",
                              "Lamaran", "Riwayat", "CV", "Berkas"])
        row(area, self.query, self.level, self.source, button("Segarkan", self.refresh, "refresh"))
        self.table = grid(self.HEADERS, [174, 114, 126, 99, None], 40)
        self.table.setItemDelegateForColumn(1, Cell(self.table, "status"))
        card(area).addWidget(self.table)
        self.page = 0
        self.prev = button("Lebih baru", lambda: self.turn(-1), style="mini")
        self.next = button("Lebih lama", lambda: self.turn(1), style="mini")
        self.range = label("", "muted")
        row(area, self.range, None, self.prev, self.next)
        self.detail = label("", "note")
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.detail.setWordWrap(True)
        self.detail.setMinimumHeight(38)
        area.addWidget(self.detail)
        self.table.itemSelectionChanged.connect(self.selection)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        self.query.textChanged.connect(self.filter_changed)
        self.level.currentIndexChanged.connect(self.filter_changed)
        self.source.currentIndexChanged.connect(self.filter_changed)

    def filter_changed(self):
        self.page = 0
        self.timer.start(180)

    def turn(self, step):
        self.page += step
        self.refresh()

    def changed(self):
        if self.isVisible() and not self.timer.isActive():
            self.timer.start(450)

    def rows(self):
        return self.owner.store.events(self.level.currentText() if self.level.currentIndex() else "",
                                       self.source.currentText() if self.source.currentIndex() else "",
                                       self.query.text())

    def refresh(self):
        records = self.rows()
        self.count.setText(str(len(records)))
        self.table.setUpdatesEnabled(False)
        self.page = max(0, min(self.page, (len(records)-1)//250))
        start = self.page * 250
        visible = records[start:start+250]
        self.prev.setEnabled(self.page > 0)
        self.next.setEnabled(start+250 < len(records))
        self.range.setText(f"{start+1}–{start+len(visible)} dari {len(records)} aktivitas" if records else "")
        self.table.setRowCount(len(visible))
        for i, (time, level, source, run, message) in enumerate(visible):
            set_cells(self.table, i, [stamp(time), level, source, run or "—", message])
        self.table.setUpdatesEnabled(True)
        if records and not self.table.selectedItems():
            self.table.selectRow(0)
        self.selection()

    def selection(self):
        if self.table.selectedItems():
            self.detail.setText(self.table.item(self.table.currentRow(), 4).text())
        else:
            self.detail.setText("Tidak ada log yang sesuai.")

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor log tersaring", "aktivitas.csv", "CSV (*.csv)")
        if not path:
            return
        records = self.rows()
        try:
            with Path(path).open("w", newline="", encoding="utf-8-sig") as out:
                writer = csv.writer(out)
                writer.writerow(self.HEADERS)
                for record in records:
                    writer.writerow(["'" + s if s.startswith(("=", "-", "@", "+")) else s for s in record])
        except OSError as exc:
            self.owner.audit("Gagal", "Berkas", f"Ekspor log gagal • {type(exc).__name__}")
            QMessageBox.warning(self, "Ekspor gagal", str(exc))
            return
        self.owner.audit("Info", "Berkas", f"Log diekspor • {len(records)} baris")

    def clear(self):
        if QMessageBox.question(self, "Bersihkan log", "Hapus seluruh log aktivitas, termasuk baris yang tidak tampil?") == QMessageBox.Yes:
            self.owner.store.clear_log()
            self.refresh()


def profile(owner):
    dialog = QDialog(owner)
    dialog.setWindowTitle("Pencocokan CV")
    dialog.resize(640, 535)
    layout = column(dialog, 24, 12)
    text = QPlainTextEdit()
    text.setPlainText(owner.cv)
    text.setPlaceholderText("Tempel teks CV atau tulis keahlian, misalnya SQL, Python, Excel…")

    def load():
        path, _ = QFileDialog.getOpenFileName(dialog, "Pilih CV", "", "Dokumen (*.pdf *.docx *.txt)")
        if path:
            try:
                text.setPlainText(read_cv(path))
            except Exception as exc:
                owner.audit("Gagal", "CV", f"Dokumen tidak terbaca • {type(exc).__name__}")
                QMessageBox.warning(dialog, "Gagal membaca CV", str(exc) if isinstance(exc, ValueError)
                                    else "Coba dokumen lain atau tempel teks CV secara manual.")

    row(layout, label("Cocokkan CV", "title"), None, button("Pilih dokumen", load, "folder"))
    layout.addWidget(label("PDF berbasis teks, DOCX, atau TXT hingga 10 MB. PDF dibaca sampai halaman 30.", "muted"))
    layout.addWidget(text)
    hint = label("Skor menunjukkan persentase istilah keahlian lowongan yang ditemukan di CV. "
                 "Jika keahlian tidak dicantumkan, aplikasi mencari istilah umum dalam teks lowongan. "
                 "Teks CV hanya dipakai di komputer ini selama aplikasi terbuka.", "note")
    hint.setWordWrap(True)
    layout.addWidget(hint)
    row(layout, button("Kosongkan", text.clear), None, button("Batal", dialog.reject),
        button("Terapkan", dialog.accept, "check", "primary"))
    if dialog.exec():
        owner.cv = text.toPlainText().strip()
        owner.scores.clear()
        if not owner.cv:
            owner.filters.pop("score", None)
        owner.cv_button.setChecked(bool(owner.cv))
        owner.cv_button.setText("CV aktif" if owner.cv else "Cocokkan CV")
        owner.audit("Info", "CV", "Pencocokan diaktifkan" if owner.cv else "Pencocokan dinonaktifkan")
        owner.refresh()


def track(owner, job):
    existing = owner.library.get(job_key(job), {})
    dialog = QDialog(owner)
    dialog.setWindowTitle("Lacak lamaran")
    dialog.resize(510, 380)
    layout = column(dialog, 22, 12)
    title = label(str(job.get("title") or "Lowongan"), "heading")
    title.setWordWrap(True)
    layout.addWidget(title)
    if job.get("company"):
        layout.addWidget(label(str(job["company"]), "subtitle"))
    layout.addSpacing(6)
    layout.addWidget(label("Tahap lamaran", "caption"))
    stage = QComboBox()
    stage.addItems(STAGES)
    stage.setCurrentText(existing.get("stage") or STAGES[0])
    layout.addWidget(stage)
    layout.addWidget(label("Catatan pribadi", "caption"))
    notes = QPlainTextEdit()
    notes.setPlaceholderText("Tanggal wawancara, kontak, atau langkah berikutnya…")
    notes.setPlainText(existing.get("note", ""))
    layout.addWidget(notes)
    remove = button("Hapus pelacakan", lambda: dialog.done(2), "trash")
    remove.setVisible(bool(existing.get("stage")))
    row(layout, remove, None, button("Batal", dialog.reject), button("Simpan", dialog.accept, "check", "primary"))
    result = dialog.exec()
    if not result:
        return
    if result == 2 and QMessageBox.question(owner, "Hapus pelacakan", "Hapus tahap dan catatan lamaran ini?") != QMessageBox.Yes:
        return
    new = stage.currentText() if result == 1 else ""
    owner.store.record(job, stage=new, note=notes.toPlainText().strip() if new else "")
    owner.audit("Info", "Lamaran", f"{job_key(job)[:8]} • {existing.get('stage') or 'Baru'} → {new or 'Dihapus'}")
    owner.update_library()
