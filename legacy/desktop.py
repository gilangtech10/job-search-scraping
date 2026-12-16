"""LokerDesk • GUI desktop untuk pencarian dan ekspor lowongan."""
import json
import sys
from pathlib import Path as _Path

# Versi desktop lama berada di legacy/; modul inti tetap di folder proyek.
sys.path.append(str(_Path(__file__).resolve().parent.parent))
from argparse import Namespace
from datetime import date, datetime
from dashboard import Dashboard
from search_choices import IT_ROLES, LOCATIONS, editable_choices
from vacancies import deadline_state, DEADLINES, iso_date
from html import escape
from pathlib import Path
from threading import Event

from uuid import uuid4
import sqlite3
import time

from PySide6.QtCore import QTimer, QObject, QRunnable, QThreadPool, Qt, Signal, QUrl, QStandardPaths
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QMainWindow, QMenu, QHeaderView, QMessageBox, QProgressBar, QScrollArea, QSpinBox, QStackedWidget,
    QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget, QButtonGroup,
)

import desktop_style
from desktop_style import apply_theme, color, glyph, icon, illustration, set_tone, system_mode, tint
from desk_widgets import (Cell, PORTALS, ROW_COMFORT, ROW_COMPACT, label, pill, row, button, column,
                          rule, field, grid, card, on_resize)
from resume_page import ResumePage
from desk_pages import Activity, History, profile, track
from cv_match import compare, read_cv
from workspace_data import Store, job_key, STAGES
from export import save
from job_schema import FIELDS, LABELS
from scraper import DEFAULT_WORKERS, merge_unique, scrape_source
from scrapers.details import web_link
from scrapers.enrichment import detail_state
from results_filters import accepts, choose_filters, monthly_floor, short_pay
from detail_queue import DetailTask, pick_details, targets


VERSION = 5
TITLE_MIN = 240
# Lebar ideal per kolom (indeks sesuai self.headers) dan batas minimum saat ruang sempit.
COLUMN_WIDTHS = (TITLE_MIN, 140, 150, 100, 90, 120, 40, 170, 110, 110, 120, 115, 130, 240)
COLUMN_MIN = {1: 100, 2: 112, 3: 96, 4: 80, 5: 100, 7: 120, 8: 96, 9: 90, 10: 100, 11: 90, 12: 122, 13: 120}


class Events(QObject):
    progress = Signal(str, str)
    done = Signal(str, list, str, float)
    log = Signal(str, str, str)
    detail = Signal(dict, str)
    finished = Signal()


class SearchTask(QRunnable):
    def __init__(self, portal, args, stop, signals):
        super().__init__()
        self.portal, self.args, self.stop, self.events = portal, args, stop, signals

    def run(self):
        def trace(level, message):
            self.events.log.emit(level, PORTALS[self.portal], message)

        def update(done, total, suffix=""):
            trace("Detail", f"Lowongan {done} diproses" + (" • detail" if suffix else ""))
            self.events.progress.emit(self.portal, f"{done} • {'Detail' if suffix else 'Diproses'}")
        self.events.progress.emit(self.portal, "Mencari…")
        trace("Info", "Pencarian portal dimulai")
        jobs, elapsed, error = scrape_source(self.portal, self.args, update, self.stop, trace)
        self.events.done.emit(self.portal, jobs, error, elapsed)


def display(job, key):
    value = job.get(key, "")
    if key == "source":
        value = PORTALS.get(str(value), value)
    if key == "posted_date" and not value:
        value = job.get("posted_text", "")
    return str(value) if value not in (None, "") else "—"


def show_details(parent, job):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Detail lowongan")
    dialog.resize(720, min(720, parent.height()))
    layout = column(dialog, 24, 12)
    title = label(display(job, "title"), "title")
    title.setWordWrap(True)
    layout.addWidget(title)
    meta = label(display(job, "company") + "   ·   " + display(job, "location"), "subtitle")
    meta.setWordWrap(True)
    layout.addWidget(meta)
    due = deadline_state(job, date.today())
    tags = row(layout)
    tags.setSpacing(6)
    tags.addWidget(pill(display(job, "source"), "info"))
    deadline = "Batas lamaran tidak tercantum" if due == "unknown" else \
        f"Batas lamaran {display(job, 'deadline')}  ·  {DEADLINES[due]}"
    tags.addWidget(pill(deadline, {"expired": "danger", "today": "warning", "soon": "warning",
                                   "later": "success"}.get(due, "neutral")))
    if job.get("work_arrangement"):
        tags.addWidget(pill(display(job, "work_arrangement")[:30]))
    if job.get("salary"):
        pay = short_pay(job) or display(job, "salary")
        tags.addWidget(pill(pay if len(pay) <= 34 else pay[:33] + "…", "success"))
    tags.addStretch()
    layout.addSpacing(4)
    content = QTextBrowser()
    content.setOpenExternalLinks(True)
    content.document().setDefaultStyleSheet(
        f"p {{ margin:0 0 14px 0; color:{color('text')}; line-height:145%; }}"
        f".k {{ color:{color('muted')}; font-size:11px; font-weight:700; letter-spacing:0.5px; }}"
        f"h3 {{ color:{color('accent_text')}; font-size:14px; margin:4px 0 6px 0; }}")
    keys = ["salary", "work_arrangement", "employment_type", "deadline", "education",
            "experience", "skills", "qualifications", "responsibilities", "benefits", "description"]
    keys.extend(k for k in FIELDS if k not in keys and k not in ("title", "company", "location", "url", "company_url"))
    sections = []
    score, found, missing = parent.score(job)
    if score is not None:
        sections.append(f"<h3>Kecocokan keahlian · {score}%</h3>"
                        f"<p><b>Ditemukan</b>　{escape(', '.join(found) or '—')}<br>"
                        f"<b>Belum ditemukan</b>　{escape(', '.join(missing) or '—')}</p>")
    for key in keys:
        if key == "deadline":
            continue
        if job.get(key) in (None, "") or (key == "tags" and job[key] == job.get("skills")):
            continue
        text = escape(display(job, key)).replace("\n", "<br>")
        sections.append(f'<p><span class="k">{escape(LABELS[key].upper())}</span><br>{text}</p>')
    content.setHtml("".join(sections))
    layout.addWidget(content)
    saved = parent.library.get(job_key(job), {})
    favorite = button("Hapus favorit" if saved.get("favorite") else "Favorit", lambda: dialog.done(2), "bookmark")
    actions = row(layout, favorite, button(saved.get("stage") or "Lacak", lambda: dialog.done(3), "track"), None)
    for key, text in (("company_url", "Profil perusahaan"), ("url", "Buka lowongan")):
        url = web_link(job.get(key))
        if url:
            open_link = button(text, lambda checked=False, link=url: QDesktopServices.openUrl(QUrl(link)),
                               "open", "primary" if key == "url" else "")
            open_link.setToolTip(url)
            actions.addWidget(open_link)
    result = dialog.exec()
    if result == 2:
        parent.favorite(job)
    elif result == 3:
        track(parent, job)


class DeadlineCell(QTableWidgetItem):
    def __lt__(self, other):
        return self.data(Qt.UserRole + 1) < other.data(Qt.UserRole + 1)


class SalaryCell(QTableWidgetItem):
    def __lt__(self, other):
        mine = self.data(Qt.UserRole + 1)
        theirs = other.data(Qt.UserRole + 1)
        if mine is None and theirs is None:
            return self.text() < other.text()
        return (mine or -1) < (theirs or -1)


class ScoreCell(QTableWidgetItem):
    def __lt__(self, other):
        def value(cell):
            return int(cell.text()[:-1]) if cell.text().endswith("%") else -1
        return value(self) < value(other)


class Window(QMainWindow):
    def __init__(self, store=None):
        super().__init__()
        self.store = store or Store()
        self.view = 0
        self.cv = ""
        self.scores = {}
        self.run_id = ""
        self.library = self.store.library()
        self.visible_jobs = []
        self.search_status = "Siap mencari"
        self.setWindowTitle(f"LokerDesk {VERSION}  •  Pencarian lowongan")
        self.setWindowIcon(icon("case", "#2563eb"))
        self.resize(1220, 824)
        self.setMinimumSize(975, 580)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(DEFAULT_WORKERS)
        self.events = Events(self)
        self.events.progress.connect(self.portal_status)
        self.events.done.connect(self.receive)
        self.events.log.connect(self.trace)
        self.events.detail.connect(self.receive_detail)
        self.events.finished.connect(self.finish_details)
        self.filters = {}
        self.marked = set()
        self.history_id = None
        self.enriching = False
        self.compact = True
        self.hidden_panel = False
        self.stop = Event()
        self.running = False
        self.closing = False
        self.jobs = []
        self.prior = set()
        self.archive_subset = None
        self.archive_name = ""
        self.archive_rows = []
        self.checks, self.states = {}, {}
        root = QWidget()
        self.setCentralWidget(root)
        layout = column(root, gap=0)
        bar = QFrame()
        bar.setObjectName("bar")
        bar.setFixedHeight(60)
        nav = QHBoxLayout(bar)
        nav.setContentsMargins(18, 0, 16, 0)
        nav.setSpacing(4)
        mark = label("", "mark")
        mark.setFixedSize(34, 34)
        mark.setAlignment(Qt.AlignCenter)
        glyph(mark, "case", 20, "on_accent")
        nav.addWidget(mark)
        nav.addSpacing(6)
        nav.addWidget(label("LokerDesk", "brand"))
        nav.addSpacing(6)
        nav.addWidget(label(f"v{VERSION}", "brandTag"))
        nav.addSpacing(22)
        self.tabs = QButtonGroup(self)
        for idx, (text, symbol, key) in enumerate([
                ("Pencarian", "search", "1"), ("Favorit", "bookmark", "2"), ("Lamaran", "track", "3"),
                ("Riwayat", "history", "4"), ("Log", "log", "5"), ("Dashboard", "dashboard", "6"),
                ("Buat CV", "document", "7")]):
            tab = button(text, lambda _, n=idx: self.navigate(n), style="nav")
            tint(tab, symbol, "muted", "accent_text")
            tab.setCheckable(True)
            tab.setToolTip(f"{text}  (Ctrl+{key})")
            QShortcut(QKeySequence(f"Ctrl+{key}"), self, lambda n=idx: self.navigate(n))
            self.tabs.addButton(tab, idx)
            nav.addWidget(tab)
        self.tabs.button(0).setChecked(True)
        nav.addStretch()
        self.theme_btn = button("", self.toggle_theme, style="iconButton")
        self.theme_btn.setAccessibleName("Ganti tema terang atau gelap")
        QShortcut(QKeySequence("Ctrl+Shift+L"), self, self.toggle_theme)
        nav.addWidget(self.theme_btn)
        nav.addSpacing(4)
        self.cv_button = button("Cocokkan CV", self.edit_cv, style="profile")
        tint(self.cv_button, "cv", "icon", "success")
        self.cv_button.setCheckable(True)
        self.cv_button.setToolTip("Bandingkan keahlian di CV dengan setiap lowongan")
        nav.addWidget(self.cv_button)
        layout.addWidget(bar)
        self.sync_theme_button()
        self.pages_stack = QStackedWidget()
        layout.addWidget(self.pages_stack, 1)
        content = QWidget()
        self.pages_stack.addWidget(content)
        body = QHBoxLayout(content)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.build_sidebar(body)
        self.build_workspace(body)
        self.history = History(self)
        self.activity = Activity(self)
        self.dashboard = Dashboard(self)
        self.resume = ResumePage(self)
        for page in (self.history, self.activity, self.dashboard, self.resume):
            page.setObjectName("workspace")
            self.pages_stack.addWidget(page)
        self.audit("Info", "Sistem", "LokerDesk dibuka")
        self.refresh()
        self.keyword.setFocus()
        # Jangan biarkan jendela lebih sempit dari isi header agar label tidak terpotong.
        self.setMinimumWidth(max(980, self.minimumSizeHint().width()))
        self.calendar_day = date.today()
        self.calendar_timer = QTimer(self)
        self.calendar_timer.timeout.connect(self.update_day)
        self.calendar_timer.start(60000)

    def update_day(self):
        if date.today() != self.calendar_day:
            self.calendar_day = date.today()
            self.refresh()
            if self.pages_stack.currentWidget() == self.dashboard:
                self.dashboard.refresh()

    def sync_theme_button(self):
        dark = desktop_style.mode() == "dark"
        tint(self.theme_btn, "sun" if dark else "moon")
        self.theme_btn.setToolTip(("Mode terang" if dark else "Mode gelap") + "  (Ctrl+Shift+L)")

    def toggle_theme(self):
        name = "light" if desktop_style.mode() == "dark" else "dark"
        apply_theme(QApplication.instance(), name)
        try:
            self.store.save_preference("theme", name)
        except sqlite3.Error:
            pass
        self.sync_theme_button()
        self.refresh()
        if self.pages_stack.currentWidget() == self.dashboard:
            self.dashboard.refresh()

    def build_sidebar(self, body):
        scroll = QScrollArea()
        scroll.setObjectName("sidebar")
        scroll.setFixedWidth(290)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sidebar = self.sidebar = QFrame()
        sidebar.setObjectName("sidePanel")
        body.addWidget(sidebar)
        side_layout = column(sidebar, gap=0)
        side_layout.addWidget(scroll, 1)
        side = QWidget()
        side.setObjectName("side")
        scroll.setWidget(side)
        panel = column(side, 20, 8)
        panel.setContentsMargins(20, 20, 20, 6)
        self.form = QWidget()
        panel.addWidget(self.form)
        form = column(self.form, gap=6)
        form.addWidget(label("Pencarian baru", "heading"))
        subtitle = label("Cari lowongan dari tujuh portal sekaligus.", "muted")
        subtitle.setWordWrap(True)
        form.addWidget(subtitle)
        form.addSpacing(10)
        self.keywords_box = editable_choices("Kata kunci", "search", IT_ROLES,
                                             placeholder="Pilih posisi IT atau ketik…")
        self.locations_box = editable_choices("Lokasi", "pin", LOCATIONS, "Indonesia",
                                              "Pilih atau ketik lokasi…")
        self.keyword = self.keywords_box.lineEdit()
        self.location = self.locations_box.lineEdit()
        self.keyword.textChanged.connect(self.keywords_box.setToolTip)
        self.location.textChanged.connect(self.locations_box.setToolTip)
        form.addWidget(label("KATA KUNCI", "kicker"))
        form.addWidget(self.keywords_box)
        form.addSpacing(6)
        form.addWidget(label("LOKASI", "kicker"))
        form.addWidget(self.locations_box)
        form.addWidget(label("Portal tanpa filter lokasi disaring dari teks lokasi", "muted"))
        form.addSpacing(8)
        rule(form)
        form.addSpacing(4)
        self.choose = button("Hapus semua", self.toggle_sources, style="link")
        row(form, label("PORTAL", "kicker"), None, self.choose)
        portals = QGridLayout()
        portals.setVerticalSpacing(1)
        portals.setColumnStretch(0, 1)
        form.addLayout(portals)
        for i, (name, title) in enumerate(PORTALS.items()):
            check = QCheckBox(title)
            check.setChecked(True)
            check.setCursor(Qt.PointingHandCursor)
            check.toggled.connect(self.sync_sources)
            self.checks[name] = check
            self.states[name] = label("", "portalState")
            self.states[name].setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            portals.addWidget(check, i, 0)
            portals.addWidget(self.states[name], i, 1)
        form.addSpacing(4)
        rule(form)
        form.addSpacing(4)
        self.pages = QSpinBox()
        self.pages.setAccessibleName("Halaman per portal")
        self.pages.setRange(1, 100)
        self.pages.setMinimumWidth(52)
        self.pages.setAlignment(Qt.AlignCenter)
        self.pages.setButtonSymbols(QSpinBox.NoButtons)
        minus = button("−", self.pages.stepDown, style="step")
        plus = button("+", self.pages.stepUp, style="step")
        minus.setAccessibleName("Kurangi halaman")
        plus.setAccessibleName("Tambah halaman")
        row(form, label("Halaman per portal", "caption"), None, minus, self.pages, plus).setSpacing(4)
        form.addSpacing(6)
        note = label("Tip: cari ringkasan dahulu, lalu pilih baris dan klik Ambil detail.", "note")
        note.setWordWrap(True)
        form.addWidget(note)
        form.addSpacing(2)
        self.more = button("Filter LinkedIn", self.toggle_more, "sliders")
        form.addWidget(self.more)
        self.advanced = QWidget()
        filters = column(self.advanced, gap=6)
        filters.setContentsMargins(0, 4, 0, 0)
        self.age, self.mode = QComboBox(), QComboBox()
        self.age.addItems(["Semua waktu", "24 jam terakhir", "7 hari terakhir", "30 hari terakhir"])
        self.mode.addItems(["Semua pola kerja", "Di kantor", "Remote", "Hybrid"])
        filters.addWidget(self.age)
        filters.addWidget(self.mode)
        form.addWidget(self.advanced)
        self.advanced.hide()
        self.search = button("Cari lowongan", self.start, "search", "primary")
        self.search.setMinimumHeight(42)
        self.search.setToolTip("Mulai pencarian  (Ctrl+Enter)")
        QShortcut(QKeySequence("Ctrl+Return"), self,
                  lambda: self.start() if self.view == 0 and self.pages_stack.currentIndex() == 0 else None)
        footer = QVBoxLayout()
        footer.setContentsMargins(20, 12, 20, 18)
        footer.addWidget(self.search)
        side_layout.addLayout(footer)
        panel.addStretch()
        self.scroll = scroll

    def build_workspace(self, body):
        work = QWidget()
        work.setObjectName("workspace")
        body.addWidget(work, 1)
        area = column(work, 20, 10)
        area.setContentsMargins(20, 16, 20, 12)
        self.count = label("0", "count")
        self.title = label("Lowongan", "heading")
        self.title.setStyleSheet("font-size:18px;")
        self.load_btn = button("Buka JSON", self.load_results, "folder", "tool")
        self.load_btn.setToolTip("Buka hasil pencarian yang pernah diekspor ke JSON")
        self.export_btn = button("Ekspor", self.export_results, "download", "primary")
        self.panel_btn = button("", self.toggle_panel, "layout", "tool")
        self.panel_btn.setToolTip("Tampilkan atau sembunyikan panel pencarian")
        self.panel_btn.setAccessibleName("Panel pencarian")
        self.columns = button("Tabel", self.table_options, "columns", "tool")
        self.columns.setToolTip("Atur kolom dan kerapatan baris")
        # Model pilihan tampilan; ditampilkan sebagai kontrol segmen di bawah.
        self.scope = QComboBox(work)
        self.scope.hide()
        self.scope.addItems(["Hanya baru", "Semua hasil", "Arsip lokal"])
        self.scope.setAccessibleName("Tampilan lowongan")
        self.scope.currentIndexChanged.connect(self.change_scope)
        self.segment = QFrame()
        self.segment.setObjectName("segment")
        segments = QHBoxLayout(self.segment)
        segments.setContentsMargins(3, 3, 3, 3)
        segments.setSpacing(2)
        self.scope_buttons = QButtonGroup(self)
        for idx, (text, tip) in enumerate([
                ("Baru", "Hanya iklan yang belum pernah ditemukan sebelumnya"),
                ("Semua", "Semua hasil dari pencarian ini"),
                ("Arsip", "Arsip lokal: lowongan unik dari seluruh pencarian")]):
            seg = button(text, lambda _, n=idx: self.scope.setCurrentIndex(n), style="seg")
            seg.setCheckable(True)
            seg.setToolTip(tip)
            self.scope_buttons.addButton(seg, idx)
            segments.addWidget(seg)
        self.scope_buttons.button(0).setChecked(True)
        self.scope.currentIndexChanged.connect(lambda n: self.scope_buttons.button(n).setChecked(True))
        heading = row(area, self.panel_btn, self.title, self.count)
        heading.addSpacing(8)
        heading.addWidget(self.segment)
        heading.addStretch()
        for widget in (self.columns, self.load_btn, self.export_btn):
            heading.addWidget(widget)
        self.caption = label("", "hint")
        self.caption.setWordWrap(True)
        area.addWidget(self.caption)
        self.filter = field("Saring hasil", "search")
        self.filter.setPlaceholderText("Saring posisi, perusahaan, lokasi, atau keahlian")
        # Data besar disaring setelah jeda singkat agar mengetik tetap lancar.
        self.filter_timer = QTimer(self)
        self.filter_timer.setSingleShot(True)
        self.filter_timer.timeout.connect(self.refresh)
        self.filter.textChanged.connect(
            lambda: self.filter_timer.start(200) if len(self.visible_jobs) > 300 else self.refresh())
        self.salary = QCheckBox("Gaji tercantum")
        self.salary.toggled.connect(self.refresh)
        self.stage_filter = QComboBox()
        self.stage_filter.addItems(["Semua tahap", *STAGES])
        self.stage_filter.currentIndexChanged.connect(self.refresh)
        self.stage_filter.hide()
        self.filters_btn = button("Filter", lambda: choose_filters(self), "filter", "tool")
        self.reset_btn = button("Reset", self.reset_filters, style="link")
        row(area, self.filter, self.stage_filter, self.salary, self.filters_btn, self.reset_btn)
        box = card(area, 5)
        self.stack = QStackedWidget()
        box.addWidget(self.stack, 1)
        blank = QWidget()
        center = column(blank, 24, 8)
        center.addStretch()
        art = label("")
        art.setProperty("art", True)
        art.setPixmap(illustration())
        self.empty_title = label("", "heading")
        self.empty_text = label("", "status")
        self.empty_text.setWordWrap(True)
        for widget in (art, self.empty_title, self.empty_text):
            widget.setAlignment(Qt.AlignCenter)
            center.addWidget(widget)
        self.quick = QWidget()
        quick = column(self.quick, gap=12)
        quick.addSpacing(8)
        quick.addWidget(label("CONTOH KATA KUNCI", "kicker"), 0, Qt.AlignCenter)
        picks = row(quick, None)
        for text in ("Data Analyst", "IT Support", "Web Developer", "UI/UX Designer"):
            picks.addWidget(button(text, lambda _, term=text: self.quick_fill(term), "search", "chip"))
        picks.addStretch()
        row(quick, None, button("Coba data contoh", self.demo, "folder", "link"), None)
        center.addWidget(self.quick)
        center.addStretch()
        self.stack.addWidget(blank)
        self.headers = ["Posisi", "Lokasi", "Gaji", "Portal", "Skor CV", "Tahap", "✓",
                        "Perusahaan", "Diposting", "Pola kerja", "Detail", "Tipe kerja", "Batas lamaran", "Keahlian"]
        self.preferred = dict(enumerate(COLUMN_WIDTHS))
        self.fitting = False
        self.table = grid(self.headers, list(COLUMN_WIDTHS), ROW_COMPACT)
        self.table.setSortingEnabled(False)
        head = self.table.horizontalHeader()
        head.setMinimumSectionSize(32)
        head.setStretchLastSection(False)
        self.table.setColumnWidth(6, 40)
        head.setSectionResizeMode(6, QHeaderView.Fixed)
        try:
            saved = json.loads(self.store.preference("column_widths", "{}"))
        except (sqlite3.Error, ValueError):
            saved = {}
        for col, width in saved.items():
            if col.isdigit() and int(col) not in (0, 6) and int(col) < len(self.headers):
                self.preferred[int(col)] = max(COLUMN_MIN.get(int(col), 80), min(int(width), 600))
        head.sectionResized.connect(self.column_resized)
        # Viewport menerima ukuran final, termasuk saat scrollbar vertikal muncul atau hilang.
        on_resize(self.table.viewport(), self.fit_columns)
        for pos, idx in enumerate((6, 0, 7, 1, 12, 2, 3, 4, 5, 8, 9, 10, 11, 13)):
            head.moveSection(head.visualIndex(idx), pos)
        self.table.horizontalHeaderItem(6).setToolTip("Centang baris untuk mengambil detail atau ekspor")
        self.table.itemChanged.connect(self.check_changed)
        layout = self.store.table_layout()
        self.compact = layout.get("compact", True)
        self.optional_columns = set(layout.get("columns", [7, 1, 2, 3, 4, 5]))
        if not layout.get("deadline_column"):
            self.optional_columns.add(12)
        kinds = ("role", "location", "pay", "portal", "score", "stage", None, "plain",
                 "plain", "plain", "detail", "plain", "deadline", "plain")
        for idx, kind in enumerate(kinds):
            if kind:
                self.table.setItemDelegateForColumn(idx, Cell(self.table, kind))
        self.table.cellActivated.connect(lambda _, col: self.view_job() if col != 6 else None)
        self.table.horizontalHeaderItem(2).setToolTip("Urutkan menurut gaji minimum bulanan IDR bila tersedia")
        self.table.itemSelectionChanged.connect(self.selection_changed)
        self.stack.addWidget(self.table)
        self.actions = QWidget()
        actions = column(self.actions, gap=0)
        rule(actions)
        actions.setContentsMargins(0, 0, 0, 0)
        self.detail_btn = button("Lihat detail", self.view_job, "list", "primary")
        self.favorite_btn = button("Favorit", self.favorite_selection, "bookmark")
        self.track_btn = button("Lacak lamaran", lambda: track(self, self.current_job()), "track")
        self.mark_all = QCheckBox("Semua")
        self.mark_all.setToolTip("Centang atau lepas semua baris yang tampil")
        self.mark_all.clicked.connect(self.check_visible)
        self.fetch = button("Ambil detail", self.choose_details, "download", "tool")
        self.fetch.setToolTip("Ambil data tambahan dari portal untuk pilihan Anda")
        self.favorite_btn.setObjectName("tool")
        self.track_btn.setObjectName("tool")
        bar = row(actions, self.mark_all, self.fetch, None, self.favorite_btn, self.track_btn, self.detail_btn)
        bar.setContentsMargins(10, 8, 6, 3)
        box.addWidget(self.actions)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.hide()
        area.addWidget(self.progress)
        self.status = label("Siap mencari", "status")
        self.status.setWordWrap(True)
        self.cancel = button("Hentikan", self.cancel_search, "stop", "cancel")
        self.cancel.hide()
        self.log_link = button("Lihat log", lambda: self.show_run(self.run_id), "log", "link")
        row(area, self.status, self.log_link, self.cancel).setStretch(0, 1)

    def toggle_panel(self):
        self.hidden_panel = not self.hidden_panel
        self.sidebar.setVisible(not self.hidden_panel)

    def table_options(self):
        menu = QMenu()
        density = menu.addAction("Baris ringkas")
        density.setCheckable(True)
        density.setChecked(self.compact)
        menu.addSeparator()
        actions = {}
        for col in (7, 1, 2, 3, 8, 9, 10, 11, 12, 13, 4, 5):
            if (col == 4 and not self.cv) or (col == 5 and not self.view):
                continue
            action = menu.addAction(self.headers[col])
            action.setCheckable(True)
            action.setChecked(col in self.optional_columns)
            actions[action] = col
        menu.addSeparator()
        reset = menu.addAction("Tampilan awal")
        chosen = menu.exec(self.columns.mapToGlobal(self.columns.rect().bottomLeft()))
        if chosen == reset:
            self.compact = True
            self.optional_columns = {7, 1, 2, 3, 4, 5, 12}
        elif chosen == density:
            self.compact = density.isChecked()
            if self.compact:
                self.optional_columns.add(7)
            else:
                self.optional_columns.discard(7)
        elif chosen in actions:
            self.optional_columns.symmetric_difference_update({actions[chosen]})
        else:
            return
        self.store.save_layout(self.compact, self.optional_columns)
        self.refresh()

    def fit_columns(self):
        """Posisi mengisi sisa ruang. Bila sempit, kolom lain menyusut sampai batas minimumnya,
        baru setelah itu tabel digulir ke samping."""
        if self.fitting:
            return
        flexible = [c for c in range(1, len(self.headers)) if c != 6 and not self.table.isColumnHidden(c)]
        room = self.table.viewport().width() - (0 if self.table.isColumnHidden(6) else self.table.columnWidth(6))
        # Bagi ruang secara proporsional; kolom yang mentok di batas minimum dikunci,
        # lalu sisa ruang dibagi ulang ke kolom lainnya.
        widths, free, budget = {}, list(flexible), room - TITLE_MIN
        while free:
            pool = budget - sum(widths.values())
            wanted = sum(self.preferred[c] for c in free)
            scale = min(1.0, max(0.0, pool) / wanted) if wanted else 1.0
            clamped = [c for c in free if self.preferred[c] * scale < COLUMN_MIN.get(c, 80)]
            if not clamped:
                widths.update({c: int(self.preferred[c] * scale) for c in free})
                break
            widths.update({c: COLUMN_MIN.get(c, 80) for c in clamped})
            free = [c for c in free if c not in clamped]
        self.fitting = True
        try:
            for col, width in widths.items():
                if width != self.table.columnWidth(col):
                    self.table.setColumnWidth(col, width)
            self.table.setColumnWidth(0, max(TITLE_MIN, room - sum(widths.values())))
        finally:
            self.fitting = False

    def column_resized(self, col, old, new):
        # old == 0 berarti kolom baru ditampilkan lagi, bukan diseret pengguna.
        if self.fitting or col in (0, 6) or new <= 0 or old <= 0:
            return
        self.preferred[col] = max(COLUMN_MIN.get(col, 80), new)
        self.fit_columns()

    def apply_columns(self):
        self.table.verticalHeader().setDefaultSectionSize(ROW_COMPACT if self.compact else ROW_COMFORT)
        self.table.horizontalHeaderItem(0).setText("Posisi" if self.compact else "Posisi dan perusahaan")
        for col in range(1, len(self.headers)):
            if col != 6:
                hide = (col not in self.optional_columns or (col == 4 and not self.cv)
                        or (col == 5 and not self.view))
                self.table.setColumnHidden(col, bool(hide))
        self.fit_columns()

    def change_scope(self):
        if self.scope.currentIndex() == 2:
            self.archive_rows = self.store.catalog.all()
        else:
            self.archive_rows = []
        self.marked.clear()
        self.reset_filters()

    def open_archive(self, keys, title):
        self.navigate(0)
        self.scope.setCurrentIndex(2)
        self.change_scope()
        self.archive_subset = keys
        self.archive_name = title
        self.hidden_panel = True
        self.sidebar.hide()
        self.refresh()

    def reset_filters(self):
        self.archive_subset = None
        self.filters = {}
        self.filter.clear()
        self.salary.setChecked(False)
        self.stage_filter.setCurrentIndex(0)
        self.refresh()

    def displayed(self):
        return [self.job_at(r) for r in range(self.table.rowCount())]

    def checked_jobs(self):
        return [job for job in self.displayed() if job_key(job) in self.marked]

    def check_visible(self, checked):
        self.marked = {job_key(j) for j in self.displayed()} if checked else set()
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            self.table.item(r, 6).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.table.blockSignals(False)
        self.sync_checks()

    def check_changed(self, item):
        if item.column() != 6:
            return
        key = job_key(self.job_at(item.row()))
        if item.checkState() == Qt.Checked:
            self.marked.add(key)
        else:
            self.marked.discard(key)
        self.sync_checks()

    def sync_checks(self):
        n = len(self.marked)
        self.mark_all.setChecked(bool(n) and n == self.table.rowCount())
        self.mark_all.setText(f"{n} dipilih" if n else "Semua")
        self.favorite_btn.setToolTip("Tambahkan semua yang dicentang ke favorit" if n else "Ubah favorit baris aktif")
        self.favorite_btn.setText("Favorit +" if n else ("Hapus favorit" if
                                  self.library.get(job_key(self.current_job() or {}), {}).get("favorite") else "Favorit"))
        self.export_btn.setText(f"Ekspor ({n})" if n else "Ekspor")

    def choose_details(self):
        if not self.running:
            jobs = pick_details(self)
            if jobs:
                self.start_details(jobs)

    def start_details(self, jobs):
        batch = targets(jobs)
        if self.running or not batch:
            return
        self.enriching = True
        self.stop.clear()
        self.started = time.monotonic()
        self.detail_total = len(batch)
        self.detail_errors = 0
        self.detail_updates = {}
        self.progress.setRange(0, len(batch))
        self.progress.setValue(0)
        self.set_running(True)
        if not self.run_id:
            self.run_id = uuid4().hex[:8]
        self.search_status = f"Mengambil detail untuk {len(batch)} lowongan…"
        self.status.setText(self.search_status)
        self.trace("Info", "Pencarian", self.search_status)
        self.pool.start(DetailTask(batch, self.stop, self.events))

    def receive_detail(self, updated, error):
        key = job_key(updated)
        source = PORTALS[updated["source"]]
        self.detail_updates[key] = updated
        self.detail_errors += bool(error)
        count = len(self.detail_updates)
        self.progress.setValue(count)
        self.trace("Gagal" if error else "Info", source,
                   f"Detail {count}/{self.detail_total} • {key[:8]} • {error or 'Selesai'}")
        self.search_status = f"Detail {count}/{self.detail_total}   •   {source}   •   {self.detail_errors} gagal"
        self.status.setText(self.search_status)

    def finish_details(self):
        count = len(self.detail_updates)
        result = "Dihentikan" if self.stop.is_set() else "Terputus" if count < self.detail_total else "Selesai"
        self.jobs = [self.detail_updates.get(job_key(j), j) for j in self.jobs]
        self.search_status = (f"{result}   •   {count-self.detail_errors} detail diambil   •   "
                              f"{self.detail_errors} gagal   •   {self.detail_total-count} tersisa")
        try:
            self.store.enrich_results(self.history_id, self.jobs, self.detail_updates.values())
            if self.scope.currentIndex() == 2:
                self.archive_rows = self.store.catalog.all()
            self.library = self.store.library()
        except sqlite3.Error as exc:
            self.search_status += "   •   Penyimpanan gagal"
            self.trace("Gagal", "Riwayat", type(exc).__name__)
        self.trace("Info", "Pencarian", f"{self.search_status} • {time.monotonic()-self.started:.1f} dtk")
        self.marked.difference_update(k for k, j in self.detail_updates.items() if j["_detail"] == "Diambil")
        self.detail_updates.clear()
        self.scores.clear()
        self.enriching = False
        self.set_running(False)
        if self.closing:
            self.close()
            QApplication.quit()
            return
        if self.pages_stack.currentWidget() == self.history:
            self.history.refresh()
        if self.pages_stack.currentWidget() == self.dashboard:
            self.dashboard.refresh()
        self.refresh()
        self.status.setText(self.search_status)

    def audit(self, level, source, message, run=""):
        try:
            self.store.log(level, source, message, run)
            self.activity.changed()
        except sqlite3.Error:
            self.statusBar().showMessage("Log tidak dapat disimpan. Periksa ruang dan izin penyimpanan.")

    def trace(self, level, source, message):
        self.audit(level, source, message, self.run_id)

    def show_run(self, run_id):
        self.activity.level.setCurrentIndex(0)
        self.activity.source.setCurrentIndex(0)
        self.activity.query.setText(run_id)
        self.activity.page = 0
        self.navigate(4)

    def edit_cv(self):
        self.cv_button.setChecked(bool(self.cv))
        profile(self)

    def set_cv(self, text):
        """Aktifkan teks CV untuk pencocokan, misalnya dari halaman Buat CV."""
        self.cv = text.strip()
        self.scores.clear()
        if not self.cv:
            self.filters.pop("score", None)
        self.cv_button.setChecked(bool(self.cv))
        self.cv_button.setText("CV aktif" if self.cv else "Cocokkan CV")
        self.audit("Info", "CV", "Pencocokan diaktifkan dari CV builder" if self.cv else "Pencocokan dinonaktifkan")
        self.refresh()

    def score(self, job):
        if not self.cv:
            return None, [], []
        key = (job_key(job), str(job.get("skills")), str(job.get("description")), str(job.get("qualifications")))
        if key not in self.scores:
            self.scores[key] = compare(job, self.cv)
        return self.scores[key]

    def quick_fill(self, text):
        self.keywords_box.setCurrentText(text)
        self.keyword.setFocus()

    def demo(self):
        self.import_data(Path(__file__).resolve().parent.parent / "contoh-offline.json", demo=True)

    def navigate(self, index):
        self.tabs.button(index).setChecked(True)
        self.pages_stack.setCurrentIndex(max(0, index - 2))
        if index >= 3:
            (self.history, self.activity, self.dashboard, self.resume)[index - 3].refresh()
            return
        if index == self.view:
            self.library = self.store.library()
            self.refresh()
            return
        self.view = index
        self.sidebar.setVisible(index == 0 and not self.hidden_panel)
        self.panel_btn.setVisible(index == 0)
        self.segment.setVisible(index == 0)
        self.archive_subset = None
        self.filters = {}
        self.marked.clear()
        self.load_btn.setVisible(index == 0)
        self.stage_filter.setVisible(index == 2)
        self.title.setText(["Lowongan", "Favorit", "Lamaran saya"][index])
        self.library = self.store.library()
        self.filter.clear()
        self.stage_filter.setCurrentIndex(0)
        self.salary.setChecked(False)
        self.refresh()

    def update_library(self):
        self.library = self.store.library()
        self.refresh()

    def favorite_selection(self):
        if not self.marked:
            self.favorite(self.current_job())
            return
        jobs = self.checked_jobs()
        self.store.add_favorites(jobs)
        self.marked.clear()
        self.audit("Info", "Favorit", f"{len(jobs)} lowongan ditandai")
        self.update_library()
        self.status.setText(f"{len(jobs)} lowongan disimpan di Favorit")

    def favorite(self, job):
        if not job:
            return
        key = job_key(job)
        add = not self.library.get(key, {}).get("favorite")
        self.store.record(job, favorite=add)
        self.audit("Info", "Favorit", f"{key[:8]} • " + ("Ditambahkan" if add else "Dihapus"))
        self.update_library()

    def restore_search(self, options, jobs, repeat, history_id=None):
        self.history_id = history_id
        self.run_id = options.get("run", "")
        self.keywords_box.setCurrentText(options["keywords"])
        self.locations_box.setCurrentText(options["location"])
        if options.get("details"):
            for job in jobs:
                if job.get("description"):
                    job.setdefault("_detail", "Diambil")
        self.pages.setValue(options["pages"])
        self.age.setCurrentIndex(["", "day", "week", "month"].index(options["posted_within"]))
        self.mode.setCurrentIndex(["", "onsite", "remote", "hybrid"].index(options["work_type"]))
        for name, check in self.checks.items():
            check.setChecked(name in options["sources"])
            self.portal_status(name, "")
        self.jobs = jobs
        self.prior.clear()
        self.scope.setCurrentIndex(1)
        self.scores.clear()
        self.issues = {}
        self.stop.clear()
        self.search_status = f"Riwayat   •   {len(jobs)} lowongan"
        self.marked.clear()
        self.reset_filters()
        self.navigate(0)
        self.audit("Info", "Riwayat", "Pencarian diulang" if repeat else "Hasil dibuka")
        if repeat:
            self.start()

    def toggle_more(self):
        self.advanced.setVisible(self.advanced.isHidden())
        self.more.setText("Tutup filter LinkedIn" if self.advanced.isVisible() else "Filter LinkedIn")
        if self.advanced.isVisible():
            self.scroll.ensureWidgetVisible(self.mode)

    def sync_sources(self):
        all_on = all(c.isChecked() for c in self.checks.values())
        self.choose.setText("Hapus semua" if all_on else "Pilih semua")
        self.more.setEnabled(self.checks["linkedin"].isChecked())
        self.advanced.setEnabled(self.more.isEnabled())

    def toggle_sources(self):
        enable = not all(c.isChecked() for c in self.checks.values())
        for check in self.checks.values():
            check.setChecked(enable)

    def start(self):
        if self.running:
            return
        self.selected = [name for name, check in self.checks.items() if check.isChecked()]
        if not self.keyword.text().strip() or not self.selected:
            QMessageBox.information(self, "Pencarian", "Isi kata kunci dan pilih minimal satu portal.")
            return
        args = Namespace(keywords=self.keyword.text().strip(), location=self.location.text().strip(),
                         pages=self.pages.value(), details=False, delay=3.0,
                         posted_within=["", "day", "week", "month"][self.age.currentIndex()],
                         work_type=["", "onsite", "remote", "hybrid"][self.mode.currentIndex()])
        self.run_id = uuid4().hex[:8]
        self.started = time.monotonic()
        self.options = dict(vars(args), sources=self.selected, run=self.run_id)
        self.scores.clear()
        self.trace("Info", "Pencarian", f"Mulai • {', '.join(self.selected)} • {args.pages} halaman • "
                   f"detail {'aktif' if args.details else 'nonaktif'} • {DEFAULT_WORKERS} pekerja")
        self.stop.clear()
        self.results, self.issues = {}, {}
        self.prior.clear()
        self.archive_subset = None
        self.scope.setCurrentIndex(0)
        self.filters = {}
        self.marked.clear()
        self.history_id = None
        self.jobs = []
        self.set_running(True)
        self.filter.clear()
        self.salary.setChecked(False)
        self.progress.setRange(0, len(self.selected))
        self.progress.setValue(0)
        self.search_status = f"Mencari di {len(self.selected)} portal…"
        self.refresh()
        for name in self.states:
            self.portal_status(name, "Menunggu" if name in self.selected else "")
        for name in self.selected:
            self.pool.start(SearchTask(name, args, self.stop, self.events))

    def set_running(self, active):
        self.running = active
        self.progress.setVisible(active)
        self.cancel.setVisible(active)
        self.cancel.setEnabled(active)
        self.form.setDisabled(active)
        self.search.setDisabled(active)
        self.load_btn.setDisabled(active)
        self.search.setText(("Mengambil detail…" if self.enriching else "Mencari…") if active else "Cari lowongan")
        self.fetch.setDisabled(active)
        self.quick.setDisabled(active)

    def cancel_search(self):
        self.stop.set()
        self.cancel.setEnabled(False)
        self.trace("Info", "Pencarian", "Penghentian diminta")
        self.search_status = "Menghentikan proses setelah permintaan aktif selesai…"
        self.status.setText(self.search_status)

    def portal_status(self, name, text, issue=""):
        state = self.states[name]
        state.setText(text)
        state.setToolTip(issue)
        set_tone(state, "bad" if issue or text == "Gagal" else "ok" if text.endswith("hasil")
                 else "busy" if text and text != "Dihentikan" else "")

    def receive(self, name, jobs, error, elapsed):
        self.results[name] = jobs
        state = f"{len(jobs)} hasil"
        if error == "Dihentikan":
            state = error
        elif error:
            self.issues[name] = error
            state = f"{len(jobs)} • Parsial" if jobs else "Gagal"
        if error and error != "Dihentikan":
            # Pesan mentah dari server dapat memuat parameter URL.
            self.trace("Peringatan", PORTALS[name], "Pengambilan data belum lengkap.")
        if name == "jobstreet" and error and "HTTP 4" in error:
            state = f"{len(jobs)} • " + ("Dibatasi" if "429" in error else "Ditolak" if "403" in error else "Gagal")
        self.portal_status(name, state, error)
        level = "Info" if not error or self.stop.is_set() else "Peringatan" if jobs else "Gagal"
        self.trace(level, PORTALS[name], f"{state} • {elapsed:.2f} dtk")

        self.progress.setValue(len(self.results))
        self.jobs = merge_unique((portal, self.results.get(portal, [])) for portal in self.selected)
        if len(self.results) < len(self.selected):
            self.prior.update(job_key(j) for j in jobs if self.store.catalog.find(j))
        if len(self.results) == len(self.selected):
            self.set_running(False)
            result = ("Dihentikan" if self.stop.is_set() else
                      "Gagal" if self.issues and not self.jobs else "Parsial" if self.issues else "Selesai")
            elapsed = time.monotonic() - self.started
            failure = ""
            try:
                self.history_id, self.jobs, self.prior = self.store.capture(self.options, result, self.jobs)
                self.library = self.store.library()
                if self.scope.currentIndex() == 2:
                    self.archive_rows = self.store.catalog.all()
            except sqlite3.Error as exc:
                failure = "   •   Arsip gagal disimpan"
                self.trace("Gagal", "Riwayat", type(exc).__name__)
            duplicate = sum(map(len, self.results.values())) - len(self.jobs)
            new_count = len(self.jobs) - len(self.prior)
            self.search_status = f"{result}   •   {new_count} baru   •   {len(self.prior)} sudah ada   •   {elapsed:.1f} dtk"
            if self.issues:
                self.search_status += f"   •   {len(self.issues)} portal bermasalah"
            self.search_status += failure
            self.trace("Gagal" if result == "Gagal" else "Info", "Pencarian",
                       f"{self.search_status} • {duplicate} duplikat dalam sesi")
            if self.closing:
                self.close()
                QApplication.quit()
                return
            if self.pages_stack.currentWidget() == self.history:
                self.history.refresh()
            if self.pages_stack.currentWidget() == self.dashboard:
                self.dashboard.refresh()
        elif not self.stop.is_set():
            self.search_status = f"{len(self.results)} dari {len(self.selected)} portal selesai"
        self.refresh()

    def current_job(self):
        if self.table.selectedItems() and self.table.currentRow() >= 0:
            return self.job_at(self.table.currentRow())
        return None

    def refresh(self):
        previous = job_key(self.current_job() or {})
        archive_mode = self.view == 0 and self.scope.currentIndex() == 2
        new_only = self.view == 0 and self.scope.currentIndex() == 0
        if self.view == 0:
            jobs = self.archive_rows if archive_mode else self.jobs
            caption = "Cari dari tujuh portal dan bandingkan peluang yang sesuai."
        else:
            flag = "favorite" if self.view == 1 else "stage"
            jobs = [json.loads(r["job"]) for r in self.library.values() if r[flag]]
            caption = "Lowongan yang Anda tandai disimpan di perangkat ini."
            if self.view == 2:
                stages = [r["stage"] for r in self.library.values() if r["stage"]]
                caption = "     •     ".join(f"{step}  {stages.count(step)}" for step in STAGES if step in stages)
                caption = caption or "Kelola tahap dan catatan untuk setiap lamaran."
        subset = archive_mode and self.archive_subset is not None
        self.caption.setText(f"Dashboard   •   {self.archive_name}" if subset else caption)
        self.caption.setVisible(self.view == 2 or subset)
        self.filters_btn.setText(f"Filter ({len(self.filters)})" if self.filters else "Filter")
        self.reset_btn.setVisible(bool(subset or self.filters or self.filter.text() or self.salary.isChecked()
                                      or self.stage_filter.currentIndex()))
        today = date.today()
        self.status.setText(self.search_status if self.running or (not self.view and not archive_mode)
                            else "Disimpan di perangkat ini")
        self.export_btn.setToolTip("Ekspor baris yang dicentang atau semua yang tampil" + (" beserta skor CV" if self.cv else "")
                                   + (" dan tahap lamaran, tanpa catatan" if self.view == 2 else ""))
        query = self.filter.text().casefold().strip()
        shown = []
        for idx, job in enumerate(jobs):
            if new_only and self.prior and job_key(job) in self.prior:
                continue
            if subset and job_key(job) not in self.archive_subset:
                continue
            if self.filters and not accepts(job, self.filters, self.library.get(job_key(job), {}),
                                            self.score(job)[0] if self.filters.get("score") else None, today):
                continue
            if self.salary.isChecked() and not job.get("salary"):
                continue
            if self.view == 2 and self.stage_filter.currentIndex() and (
                    self.library[job_key(job)]["stage"] != self.stage_filter.currentText()):
                continue
            if query and not any(query in str(job.get(k, "")).casefold() for k in
                                 ("title", "company", "location", "skills", "tags", "source", "work_arrangement")):
                continue
            shown.append(idx)
        self.count.setText(str(len(shown)) if len(shown) == len(jobs) else f"{len(shown)} dari {len(jobs)}")
        self.export_btn.setEnabled(bool(shown))
        self.actions.setVisible(bool(shown))
        self.detail_btn.setEnabled(False)
        self.stack.setCurrentIndex(int(bool(shown)))
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        self.table.clearSelection()
        self.visible_jobs = jobs
        self.table.setRowCount(len(shown))
        self.marked.intersection_update(job_key(jobs[i]) for i in shown)
        self.apply_columns()
        selected = None
        for r, idx in enumerate(shown):
            job = jobs[idx]
            key = job_key(job)
            record = self.library.get(key, {})
            score = self.score(job)[0]
            texts = [display(job, "title") + "\n" + display(job, "company"),
                     display(job, "location"), display(job, "salary"), display(job, "source"),
                     "—" if score is None else f"{score}%", record.get("stage") or "—"]
            texts.extend(["", display(job, "company"), display(job, "posted_date"),
                          display(job, "work_arrangement"), detail_state(job),
                          display(job, "employment_type"), display(job, "deadline"), display(job, "skills")])
            state = deadline_state(job, today)
            due = iso_date(job.get("deadline"))
            texts[12] = due.strftime("%d/%m/%Y") if state == "later" else DEADLINES[state]
            if state == "soon":
                texts[12] = f"{(due-today).days} hari lagi"
            if self.compact:
                texts[0] = display(job, "title")
                texts[2] = short_pay(job) or texts[2]
            if not self.compact and len(texts[2]) > 20 and " - " in texts[2]:
                texts[2] = texts[2].replace(" - ", " –\n", 1)
            elif not self.compact and len(texts[2]) > 20 and " – " in texts[2]:
                texts[2] = texts[2].replace(" – ", " –\n", 1)
            if not self.compact and job.get("work_arrangement"):
                texts[1] += "\n" + str(job["work_arrangement"])
            for col, text in enumerate(texts):
                if self.table.isColumnHidden(col):
                    self.table.takeItem(r, col)
                    continue
                item = ScoreCell(text) if col == 4 else SalaryCell(text) if col == 2 else QTableWidgetItem(text)
                if col == 12:
                    item = DeadlineCell(text)
                    item.setData(Qt.UserRole + 1, due.toordinal() if due else date.max.toordinal())
                if col == 2:
                    item.setData(Qt.UserRole + 1, monthly_floor(job))
                if col == 6:
                    item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
                    item.setCheckState(Qt.Checked if key in self.marked else Qt.Unchecked)
                item.setData(Qt.UserRole, idx)
                tooltip = display(job, "salary") if col == 2 else text
                if col == 12 and due:
                    tooltip = f"{due.isoformat()} • {DEADLINES[state]}"
                item.setToolTip("Pilih untuk detail atau ekspor" if col == 6 else escape(tooltip))
                if col == 0:
                    if key == previous:
                        selected = item
                    if record.get("favorite"):
                        item.setIcon(icon("bookmark", "accent_text"))
                self.table.setItem(r, col, item)
        header = self.table.horizontalHeader()
        order = header.sortIndicatorSection()
        if order >= 0 and self.table.isColumnHidden(order):
            header.setSortIndicator(-1, Qt.AscendingOrder)
        self.table.setSortingEnabled(True)
        self.table.blockSignals(False)
        self.sync_checks()
        if shown:
            self.table.selectRow(selected.row() if selected is not None else 0)
            self.selection_changed()
            return
        title, hint = "Mulai pencarian Anda", "Isi kata kunci di panel kiri atau pilih salah satu contoh."
        self.quick.setVisible(not self.view and not self.running and not jobs and not archive_mode)
        if new_only and jobs and len(self.prior) == len(jobs):
            title, hint = "Tidak ada lowongan baru", "Semua hasil sudah ada di arsip. Pilih tampilan Semua untuk melihatnya."
        elif archive_mode and not jobs:
            title, hint = "Arsip masih kosong", "Mulai pencarian untuk menyimpan hasil pertama."
        elif jobs:
            title, hint = "Tidak ada yang cocok", "Sesuaikan filter untuk menampilkan lowongan lain."
        elif self.view == 1:
            title, hint = "Belum ada favorit", "Pilih lowongan di Pencarian lalu klik Favorit."
        elif self.view == 2:
            title, hint = "Belum ada lamaran", "Pilih lowongan yang ingin dipantau, lalu klik Lacak."
        elif self.running:
            title, hint = "Mencari lowongan…", "Hasil muncul setelah masing-masing portal selesai."
        elif getattr(self, "issues", {}):
            title, hint = "Pencarian belum berhasil", "Lihat log aktivitas untuk memeriksa kendala setiap portal."
        elif self.stop.is_set():
            title, hint = "Pencarian dihentikan", "Klik Cari lowongan untuk mencoba lagi."
        elif hasattr(self, "results") or self.search_status.startswith("Riwayat"):
            title, hint = "Belum ada hasil", "Coba kata kunci lain atau pilih lebih banyak portal."
        self.empty_title.setText(title)
        self.empty_text.setText(hint)

    def selection_changed(self):
        job = self.current_job()
        self.actions.setEnabled(bool(job))
        self.detail_btn.setEnabled(bool(job))
        if job:
            info = self.library.get(job_key(job), {})
            self.favorite_btn.setText("Favorit +" if self.marked else "Hapus favorit" if info.get("favorite") else "Favorit")
            self.track_btn.setText("Ubah tahap" if info.get("stage") else "Lacak")

    def job_at(self, index):
        return self.visible_jobs[self.table.item(index, 0).data(Qt.UserRole)]

    def view_job(self):
        job = self.current_job()
        if job:
            self.audit("Detail", "Sistem", f"Detail lowongan dibuka • {job_key(job)[:8]}")
            show_details(self, job)

    def load_results(self):
        path, _ = QFileDialog.getOpenFileName(self, "Buka hasil pencarian", "", "Hasil JSON (*.json)")
        if not path:
            return
        self.import_data(Path(path))

    def import_data(self, path, demo=False):
        try:
            jobs = json.loads(Path(path).read_text(encoding="utf-8-sig"))
            if not isinstance(jobs, list) or not jobs or not all(
                    isinstance(j, dict) and "title" in j for j in jobs):
                raise ValueError("Pilih JSON berisi daftar lowongan dengan kolom title.")
        except (ValueError, OSError, RecursionError) as exc:
            self.audit("Gagal", "Berkas", f"Impor gagal • {type(exc).__name__}")
            QMessageBox.warning(self, "Gagal membuka", str(exc))
            return
        self.prior.clear()
        self.scope.setCurrentIndex(1)
        self.archive_subset = None
        self.jobs = [{k: job.get(k, "") for k in FIELDS} for job in jobs]
        for job, original in zip(self.jobs, jobs):
            if original.get("detail_status") == "Diambil":
                job["_detail"] = "Diambil"
        self.history_id = None
        self.marked.clear()
        self.filters = {}
        self.scores.clear()
        self.run_id = ""
        self.issues = {}
        self.stop.clear()
        self.search_status = "Data contoh   •   3 lowongan fiktif" if demo else f"{len(jobs)} lowongan dari {Path(path).name}"
        self.audit("Info", "Berkas", "Data contoh dibuka" if demo else f"Impor JSON • {len(jobs)} lowongan")
        self.filter.clear()
        self.salary.setChecked(False)
        for name in self.states:
            self.portal_status(name, "")
        self.refresh()

    def export_results(self):
        rows = [job.copy() for job in (self.checked_jobs() or self.displayed())]
        for job in rows:
            if job.pop("_detail", None) == "Diambil":
                job["detail_status"] = "Diambil"
            if self.view == 2:
                job["application_stage"] = self.library[job_key(job)]["stage"]
            if self.cv:
                job["cv_match"] = self.score(job)[0]
        if not rows:
            return
        formats = {"Excel (*.xlsx)": "xlsx", "CSV (*.csv)": "csv", "JSON (*.json)": "json"}
        default = datetime.now().strftime("lowongan_%Y%m%d_%H%M%S")
        path, choice = QFileDialog.getSaveFileName(
            self, f"Ekspor {len(rows)} lowongan", default, ";;".join(formats))
        if not path:
            return
        fmt = formats.get(choice, "xlsx")
        if not path.lower().endswith("." + fmt):
            path += "." + fmt
            if Path(path).exists() and QMessageBox.question(
                    self, "Timpa file?", f"Ganti file {path}?") != QMessageBox.Yes:
                return
        try:
            out = save(rows, fmt, str(Path(path).resolve()))
        except Exception as exc:
            self.audit("Gagal", "Berkas", f"Ekspor gagal • {type(exc).__name__}")
            QMessageBox.warning(self, "Ekspor gagal", str(exc))
            return
        self.audit("Info", "Berkas", f"Ekspor {fmt.upper()} • {len(rows)} lowongan")
        self.status.setText(f"{len(rows)} lowongan tersimpan di {out}")

    def closeEvent(self, event):
        self.activity.timer.stop()
        if self.running:
            self.closing = True
            self.cancel_search()
            self.hide()
            event.ignore()
            return
        self.audit("Info", "Sistem", "LokerDesk ditutup")
        try:
            widths = {str(c): w for c, w in self.preferred.items()
                      if c not in (0, 6) and w != COLUMN_WIDTHS[c]}
            self.store.save_preference("column_widths", json.dumps(widths))
        except sqlite3.Error:
            pass
        self.resume.flush()
        self.store.close()
        self.stop.set()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("LokerDesk")
    system = system_mode(app)
    app.setStyle("Fusion")
    problem = False
    if "--self-test" in sys.argv:
        store = Store()
    else:
        try:
            directory = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
            directory.mkdir(exist_ok=True, parents=True)
            store = Store(directory / "lokerdesk.sqlite3")
        except (OSError, sqlite3.Error):
            store = Store()
            problem = True
    theme = "dark" if "--dark" in sys.argv else "light" if "--light" in sys.argv else None
    try:
        theme = theme or store.preference("theme") or system
    except sqlite3.Error:
        theme = theme or system
    apply_theme(app, theme)
    window = Window(store)
    if problem:
        window.statusBar().showMessage("Penyimpanan tidak tersedia. Data hanya bertahan selama sesi ini.")
    screen = app.primaryScreen().availableGeometry()
    window.resize(min(1220, screen.width() - 30), min(824, screen.height() - 65))
    if "--self-test" in sys.argv:
        import curl_cffi.requests
        import openpyxl
        from bs4 import BeautifulSoup
        import pypdf
        window.demo()
        window.filters = {"mode": "hybrid"}
        window.refresh()
        if window.table.rowCount() != 1:
            return 4
        window.reset_filters()
        if len(window.jobs) != 3:
            return 2
        window.favorite(window.jobs[0])
        window.navigate(1)
        if window.table.rowCount() != 1:
            return 3
        window.navigate(4)
        window.navigate(5)
        window.grab()
        window.toggle_theme()
        window.navigate(0)
        window.grab()
        window.toggle_theme()
        window.navigate(6)
        window.grab()
        if not window.resume.data()["experience"]:
            return 5
        import tempfile
        import resume
        from resume_page import SAMPLE
        with tempfile.TemporaryDirectory() as folder:
            pdf, docx = Path(folder) / "cv.pdf", Path(folder) / "cv.docx"
            resume.save_pdf(SAMPLE, pdf)
            resume.save_docx(SAMPLE, docx)
            if not pdf.read_bytes().startswith(b"%PDF") or "Rina" not in read_cv(docx):
                return 6
        return int(not BeautifulSoup("<p>ok</p>", "lxml").p)
    def error_handler(exc_type, exc, traceback):
        window.audit("Gagal", "Sistem", f"Kesalahan aplikasi • {exc_type.__name__}")
        QMessageBox.warning(window, "Operasi gagal",
                            f"{exc_type.__name__} • Perubahan terakhir mungkin belum tersimpan. Periksa log aktivitas.")
    sys.excepthook = error_handler
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
