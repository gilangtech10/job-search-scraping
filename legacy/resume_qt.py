"""Pratinjau dan PDF berbasis Qt untuk aplikasi desktop lama."""
from resume import normalize, to_html

PAGE_MM, MARGIN_MM = (210, 297), (16, 14)
LAYOUT_DPI = 96  # QTextDocument menata halaman dalam piksel logis 96 dpi


def qt_document(data):
    """QTextDocument berukuran area isi A4, dipakai bersama oleh pratinjau dan PDF."""
    from PySide6.QtCore import QSizeF
    from PySide6.QtGui import QFont, QTextDocument
    document = QTextDocument()
    document.setDocumentMargin(0)
    document.setDefaultFont(QFont("Segoe UI", 10))
    document.setHtml(to_html(data))
    document.setPageSize(QSizeF((PAGE_MM[0] - 2 * MARGIN_MM[0]) / 25.4 * LAYOUT_DPI,
                                (PAGE_MM[1] - 2 * MARGIN_MM[1]) / 25.4 * LAYOUT_DPI))
    return document


def save_pdf(data, path):
    """Simpan PDF A4 berteks (bisa dibaca ATS). Memerlukan QGuiApplication aktif."""
    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter
    writer = QPdfWriter(str(path))
    writer.setResolution(300)
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setPageMargins(QMarginsF(MARGIN_MM[0], MARGIN_MM[1], MARGIN_MM[0], MARGIN_MM[1]), QPageLayout.Millimeter)
    writer.setTitle(normalize(data)["name"] or "CV")
    writer.setCreator("LokerDesk")
    qt_document(data).print_(writer)
    return str(path)
