"""Komponen antarmuka bersama."""
from PySide6.QtCore import QEvent, QObject, QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy,
                               QVBoxLayout, QTableWidget, QAbstractItemView, QHeaderView)
from desktop_style import TONES, color, icon, set_tone, tint

PORTALS = {"linkedin": "LinkedIn", "jobstreet": "JobStreet", "loker": "Loker.id",
           "indeed": "Indeed", "dealls": "Dealls", "glints": "Glints", "kalibrr": "Kalibrr"}

ROW_COMPACT = 40
ROW_COMFORT = 60


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    if style in ("count", "brandTag", "pill"):
        # Lencana berlatar tidak boleh melar mengikuti tinggi baris.
        widget.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return widget


def pill(text, tone="neutral"):
    widget = label(text, "pill")
    set_tone(widget, tone)
    return widget


def button(text, action, symbol="", style=""):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.PointingHandCursor)
    if symbol:
        tint(widget, symbol, "on_accent" if style == "primary" else
             "accent_text" if style == "link" else "icon")
    widget.clicked.connect(action)
    return widget


def row(parent, *items):
    layout = QHBoxLayout()
    layout.setSpacing(8)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    parent.addLayout(layout)
    return layout


def column(parent, margin=0, gap=8):
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(gap)
    return layout


def rule(layout):
    line = QFrame()
    line.setObjectName("rule")
    layout.addWidget(line)
    return line


def lead(entry, symbol):
    """Ikon di sisi kiri kotak isian yang mengikuti tema."""
    action = entry.addAction(icon(symbol, "muted"), QLineEdit.LeadingPosition)
    action.setProperty("symbol", symbol)
    action.setProperty("iconTone", "muted")
    return action


def field(title, symbol):
    entry = QLineEdit()
    entry.setAccessibleName(title)
    lead(entry, symbol)
    entry.setClearButtonEnabled(True)
    return entry


def page_header(layout, title, subtitle="", *actions):
    """Judul halaman dengan subjudul dan tombol di sisi kanan."""
    head = QHBoxLayout()
    head.setSpacing(8)
    text = QVBoxLayout()
    text.setSpacing(2)
    text.addWidget(label(title, "title"))
    sub = label(subtitle, "subtitle")
    sub.setWordWrap(True)
    sub.setVisible(bool(subtitle))
    text.addWidget(sub)
    head.addLayout(text, 1)
    for item in actions:
        head.addWidget(item, 0, Qt.AlignBottom)
    layout.addLayout(head)
    return sub


STATUS_TONES = {
    "success": ("Info", "Penawaran", "Diterima", "Diambil", "Tersedia", "Selesai"),
    "danger": ("Gagal", "Ditolak", "Kedaluwarsa"),
    "warning": ("Peringatan", "Parsial", "Tes", "Dihentikan", "Dibatasi"),
    "violet": ("Wawancara", "Dilamar"),
    "info": ("Detail", "Disiapkan", "Demo"),
}


def status_tone(text):
    return next((tone for tone, names in STATUS_TONES.items() if text in names), "neutral")


class _Resize(QObject):
    def __init__(self, widget, callback):
        super().__init__(widget)
        self.callback = callback
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.callback()
        return False


def on_resize(widget, callback):
    """Panggil callback setiap kali ukuran widget berubah."""
    return _Resize(widget, callback)


class HoverRow(QObject):
    """Melacak baris di bawah kursor agar seluruh baris disorot, bukan satu sel."""
    def __init__(self, table):
        super().__init__(table)
        self.table = table
        table.setProperty("hoverRow", -1)
        table.viewport().installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.MouseMove, QEvent.HoverMove, QEvent.Leave):
            line = -1 if kind == QEvent.Leave else self.table.rowAt(int(event.position().y()))
            if line != self.table.property("hoverRow"):
                self.table.setProperty("hoverRow", line)
                self.table.viewport().update()
        return False


class Cell(QStyledItemDelegate):
    """Dua tingkat tipografi untuk posisi, dan tanda status berwarna."""
    def __init__(self, table, kind):
        super().__init__(table)
        self.kind = kind
        self.table = table

    def paint(self, painter, option, index):
        painter.save()
        rect = option.rect
        selected = bool(option.state & QStyle.State_Selected)
        hovered = index.row() == self.table.property("hoverRow")
        painter.fillRect(rect, QColor(color("row_selected" if selected else "row_hover" if hovered else "surface")))
        painter.fillRect(rect.left(), rect.bottom(), rect.width(), 1, QColor(color("divider")))
        if selected and self.table.horizontalHeader().visualIndex(index.column()) == 0:
            painter.fillRect(rect.left(), rect.top(), 3, rect.height(), QColor(color("accent_line")))
        if index.data(Qt.CheckStateRole) is not None:
            painter.restore()
            plain = QStyleOptionViewItem(option)
            plain.state &= ~(QStyle.State_Selected | QStyle.State_MouseOver | QStyle.State_HasFocus)
            super().paint(painter, plain, index)
            return
        box = rect.adjusted(12, 1, -8, -1)
        text = str(index.data() or "")
        font = option.font
        font.setPixelSize(13)
        font.setBold(False)

        def draw(value, area, tone, center=False):
            painter.setPen(QColor(color(tone)))
            painter.setFont(font)
            fit = QFontMetrics(font).elidedText(value, Qt.ElideRight, max(1, area.width()))
            painter.drawText(area, Qt.AlignVCenter | (Qt.AlignHCenter if center else Qt.AlignLeft), fit)

        if self.kind in ("role", "location", "pay", "plain"):
            deco = index.data(Qt.DecorationRole)
            if deco:
                deco.paint(painter, QRect(box.left(), rect.center().y()-8, 16, 16))
                box.adjust(22, 0, 0, 0)
            top, _, bottom = text.partition("\n")
            if rect.height() < 50:
                bottom = ""
            font.setWeight(QFont.Weight.DemiBold if self.kind == "role" else QFont.Weight.Normal)
            part = QRect(box)
            if bottom:
                part.setHeight(20)
                part.moveTop(rect.center().y()-20)
            # Hanya nominal gaji yang diberi warna hijau; teks seperti "Kompetitif" tetap netral.
            numeric = any(ch.isdigit() for ch in top)
            tone = ("success" if self.kind == "pay" and numeric else "subtle" if top == "—"
                    else "muted" if self.kind == "pay" else "text")
            draw(top, part, tone)
            if bottom:
                font.setWeight(QFont.Weight.Normal)
                font.setPixelSize(12)
                part.translate(0, 21)
                draw(bottom, part, "muted")
        elif text in ("—", ""):
            draw(text, box, "subtle")
        else:
            tone = status_tone(text)
            if self.kind == "deadline":
                tone = ("danger" if text == "Kedaluwarsa" else
                        "warning" if text == "Hari ini" or text.endswith(" hari lagi") else
                        "neutral" if text == "Tanpa tanggal" else "success")
            elif self.kind == "score":
                number = int(text[:-1])
                tone = "success" if number >= 75 else "info" if number >= 40 else "warning"
            elif self.kind == "portal":
                tone = "neutral" if text != "Demo" else "info"
            fg, fill = TONES[tone]
            font.setPixelSize(12)
            font.setWeight(QFont.Weight.DemiBold)
            pill_rect = QRect(box.left(), rect.center().y()-11,
                              min(box.width(), QFontMetrics(font).horizontalAdvance(text)+18), 22)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color(fill)))
            painter.setRenderHint(painter.RenderHint.Antialiasing)
            painter.drawRoundedRect(pill_rect, 6, 6)
            draw(text, pill_rect, fg, True)
        painter.restore()


def grid(headers, widths, height=46):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setShowGrid(False)
    table.setMouseTracking(True)
    table.setWordWrap(False)
    table.setFocusPolicy(Qt.StrongFocus)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(height)
    table.setItemDelegate(Cell(table, "plain"))
    table.hover = HoverRow(table)
    header = table.horizontalHeader()
    header.setSortIndicator(-1, Qt.AscendingOrder)
    header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    header.setMinimumSectionSize(60)
    header.setHighlightSections(False)
    for i, width in enumerate(widths):
        if width is None:
            header.setSectionResizeMode(i, QHeaderView.Stretch)
        else:
            table.setColumnWidth(i, width)
    return table


def card(layout, margin=6):
    frame = QFrame()
    frame.setObjectName("card")
    layout.addWidget(frame, 1)
    return column(frame, margin)
