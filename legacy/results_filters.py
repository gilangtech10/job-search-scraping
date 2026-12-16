"""Dialog filter hasil (desktop lama). Aturan murni ada di job_rules.py."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCompleter, QDialog, QGridLayout, QComboBox, QSpinBox, QCheckBox, QLineEdit

from choices import LOCATIONS
from desk_widgets import PORTALS, button, column, label, row, rule
from job_rules import accepts, mode, monthly_floor, short_pay  # noqa: F401


def choose_filters(owner):
    dlg = QDialog(owner)
    dlg.setWindowTitle("Filter hasil")
    dlg.resize(590, 450)
    layout = column(dlg, 18, 8)
    layout.addWidget(label("Filter hasil", "title"))
    layout.addWidget(label("Semua filter diterapkan pada data yang sudah dimuat.", "status"))
    form = QGridLayout()
    form.setHorizontalSpacing(14)
    form.setColumnStretch(0, 1)
    form.setColumnStretch(1, 1)
    form.setVerticalSpacing(7)
    layout.addLayout(form)
    current = owner.filters
    controls = {}

    def add(key, title, control):
        i = len(controls)
        controls[key] = control
        form.addWidget(label(title, "caption"), (i//2)*2, i%2)
        form.addWidget(control, (i//2)*2+1, i%2)
        control.setAccessibleName(title)

    def combo(key, title, items):
        widget = QComboBox()
        widget.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for name, value in items:
            widget.addItem(name, value)
            if value == current.get(key):
                widget.setCurrentIndex(widget.count()-1)
        add(key, title, widget)

    def choices(key):
        values = {str(j[key]) for j in owner.visible_jobs if j.get(key)}
        if current.get(key):
            values.add(current[key])
        return sorted(values, key=str.casefold)

    combo("source", "Portal", [("Semua portal", "")] + [(PORTALS.get(v, v), v) for v in choices("source")])
    location = QLineEdit(current.get("location", ""))
    location.setPlaceholderText("Misalnya, Bandung")
    location.setClearButtonEnabled(True)
    cities = QCompleter(LOCATIONS, location)
    cities.setFilterMode(Qt.MatchContains)
    cities.setCaseSensitivity(Qt.CaseInsensitive)
    location.setCompleter(cities)
    add("location", "Lokasi di semua portal", location)
    combo("mode", "Pola kerja", [("Semua pola", ""), ("Remote / WFH", "remote"),
                                 ("Hybrid", "hybrid"), ("Di kantor", "onsite")])
    combo("employment_type", "Tipe pekerjaan", [("Semua tipe", "")] +
          [(v, v) for v in choices("employment_type")])
    combo("days", "Tanggal posting", [("Semua waktu", 0), ("Hari ini", 1),
          ("3 hari terakhir", 3), ("7 hari terakhir", 7), ("30 hari terakhir", 30)])
    combo("detail", "Detail lowongan", [("Semua status", ""), ("Belum diambil", "Ringkas"),
          ("Sudah ada", "Tersedia|Diambil"), ("Gagal diambil", "Gagal"), ("Tidak tersedia", "Tidak tersedia")])
    minimum = QSpinBox()
    minimum.setRange(0, 2_000_000_000)
    minimum.setSingleStep(500000)
    minimum.setGroupSeparatorShown(True)
    minimum.setSpecialValueText("Tanpa batas")
    minimum.setValue(current.get("minimum", 0))
    add("minimum", "Gaji minimum (Rp per bulan)", minimum)
    score = QSpinBox()
    score.setRange(0, 100)
    score.setSuffix(" %")
    score.setSpecialValueText("Tanpa batas" if owner.cv else "Aktifkan CV dahulu")
    score.setValue(current.get("score", 0))
    score.setEnabled(bool(owner.cv))
    add("score", "Skor CV minimum", score)
    note = label("Filter tanggal memerlukan tanggal posting. Batas gaji hanya memakai angka minimum dengan mata uang IDR dan periode bulanan yang jelas.", "muted")
    note.setWordWrap(True)
    layout.addWidget(note)
    combo("deadline", "Batas lamaran", [("Semua tenggat", ""), ("Belum lewat", "today|soon|later"),
          ("Hari ini", "today"), ("7 hari termasuk hari ini", "today|soon"), ("Kedaluwarsa", "expired"),
          ("Tanpa tanggal", "unknown"), ("Sembunyikan kedaluwarsa", "today|soon|later|unknown")])
    for key, title, allowed in [
            ("untracked", "Belum dilacak di Lamaran", owner.view != 2),
            ("favorite", "Hanya favorit", owner.view != 1)]:
        if allowed:
            check = QCheckBox(title)
            check.setChecked(bool(current.get(key)))
            controls[key] = check
            layout.addWidget(check)
    rule(layout)
    row(layout, button("Reset filter", lambda: dlg.done(2), style="link"), None,
        button("Batal", dlg.reject), button("Terapkan", dlg.accept, "check", "primary"))
    result = dlg.exec()
    if result == 2:
        owner.reset_filters()
    elif result:
        settings = {}
        for key, widget in controls.items():
            if isinstance(widget, QComboBox):
                value = widget.currentData()
            elif isinstance(widget, QSpinBox):
                value = widget.value()
            elif isinstance(widget, QCheckBox):
                value = widget.isChecked()
            else:
                value = widget.text().strip()
            if value:
                settings[key] = value
        owner.filters = settings
        owner.refresh()
