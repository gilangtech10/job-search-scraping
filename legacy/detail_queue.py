"""Antrean pengambilan detail sesuai pilihan pengguna."""
from PySide6.QtCore import QRunnable
from PySide6.QtWidgets import QDialog, QRadioButton

from desk_widgets import PORTALS, button, column, label, row, rule
from scrapers.enrichment import enrich, eligible
from workspace_data import job_key


class DetailTask(QRunnable):
    def __init__(self, jobs, stop, events):
        super().__init__()
        self.jobs, self.stop, self.events = jobs, stop, events

    def run(self):
        def log(source, level, message):
            self.events.log.emit(level, PORTALS[source], message)
        try:
            enrich(self.jobs, self.stop, log, self.events.detail.emit)
        except Exception as exc:
            self.events.log.emit("Gagal", "Pencarian", f"Antrean terputus • {type(exc).__name__}")
        finally:
            self.events.finished.emit()


def targets(jobs):
    return list({job_key(j): j for j in jobs if j and eligible(j)}.values())


def pick_details(parent):
    dlg = QDialog(parent)
    dlg.setWindowTitle("Ambil detail")
    dlg.setFixedWidth(472)
    area = column(dlg, 22, 14)
    area.addWidget(label("Ambil detail lowongan", "title"))
    prompt = label("Pilih cakupan pengambilan. Lowongan yang sudah diproses atau tidak punya sumber yang valid dilewati.", "status")
    prompt.setWordWrap(True)
    area.addWidget(prompt)
    options = []
    checked = parent.checked_jobs()
    scopes = [("Baris yang dicentang", checked), ("Baris aktif", [parent.current_job()]),
              ("Semua hasil yang tampil", parent.displayed())]
    for text, jobs in scopes:
        if not jobs:
            continue
        todo = targets(jobs)
        radio = QRadioButton(f"{text}   •   {len(todo)} dari {len(jobs)} bisa diambil")
        radio.setEnabled(bool(todo))
        if todo and not options and (not checked or jobs is checked):
            radio.setChecked(True)
        area.addWidget(radio)
        options.append((radio, todo))
    rule(area)
    hint = label("", "note")
    hint.setWordWrap(True)
    area.addWidget(hint)
    start = button("Mulai", dlg.accept, "download", "primary")
    row(area, None, button("Batal", dlg.reject), start)

    def update():
        count = sum(len(jobs) for radio, jobs in options if radio.isChecked())
        start.setEnabled(bool(count))
        start.setText(f"Ambil {count} detail" if count else "Ambil detail")
        hint.setText("Permintaan diproses satu per satu di latar belakang. Anda bisa menghentikan antrean kapan saja."
                     if count else "Pilih cakupan yang masih bisa diproses. Data contoh hanya tersedia secara lokal.")
    for radio, _ in options:
        radio.toggled.connect(update)
    update()
    if dlg.exec():
        return next((jobs for radio, jobs in options if radio.isChecked()), [])
    return []
