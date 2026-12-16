import os
import json
from pathlib import Path
from tests import scratch_directory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import scraper
from scrapers.common import new_job, pause

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QFileDialog, QTextBrowser
    from PySide6.QtCore import QTimer, Qt
    from desktop import Window
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    Window = None


@skipUnless(Window, "Instal requirements-desktop.txt untuk uji GUI")
class DesktopTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.keyword.setText("data")
        self.w.toggle_sources()
        self.w.checks["linkedin"].setChecked(True)

    def tearDown(self):
        self.w.close()

    def wait(self):
        self.assertTrue(self.w.pool.waitForDone(4000))
        self.app.processEvents()
        self.assertFalse(self.w.running)

    def test_search_select_filter_details_and_export(self):
        jobs = [new_job("linkedin", title="B", skills="SQL", salary="IDR 99", description="<b>X</b>"),
                new_job("linkedin", title="A", company="Co", location="Jakarta")]
        self.w.checks["dealls"].setChecked(True)
        self.w.mode.setCurrentIndex(2)
        self.w.age.setCurrentIndex(1)
        with patch.dict(scraper.SCRAPE_FUNCS, {
                "linkedin": lambda **kw: jobs if kw["work_type"] == "remote" and kw["posted_within"] == "day" else [],
                # Posisi, perusahaan, dan lokasi lengkap & sama: duplikat lintas portal.
                "dealls": lambda **kw: [new_job("dealls", title="A", company="Co", location="Jakarta")]}):
            self.w.search.click()
            self.wait()
        self.assertEqual(self.w.table.rowCount(), 2)
        self.w.table.sortItems(0, Qt.AscendingOrder)
        self.assertEqual(self.w.job_at(0)["title"], "A")
        self.assertEqual(self.w.job_at(0)["source"], "linkedin")
        self.w.filter.setText("sql")
        self.assertEqual(self.w.table.rowCount(), 1)
        self.w.filter.clear()
        self.w.salary.click()
        self.assertEqual(self.w.table.rowCount(), 1)
        self.assertTrue(self.w.detail_btn.isEnabled())
        captured = []

        def close_detail():
            dialog = self.app.activeModalWidget()
            captured.append(dialog.findChild(QTextBrowser).toPlainText())
            dialog.accept()

        QTimer.singleShot(0, close_detail)
        self.w.detail_btn.click()
        self.assertIn("<b>X</b>", captured[0])
        with scratch_directory() as tmp:
            target = Path(tmp) / "hasil.json"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "JSON (*.json)")):
                self.w.export_btn.click()
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), jobs[:1])
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(target), "")):
                self.w.load_btn.click()
            self.assertEqual(self.w.jobs, jobs[:1])

    def test_failure_shows_status(self):
        def fail(**kwargs):
            raise ValueError("Format tidak dikenali")
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": fail}):
            self.w.start()
            self.wait()
        self.assertEqual(self.w.states["linkedin"].text(), "Gagal")
        self.assertIn("Format", self.w.states["linkedin"].toolTip())
        self.assertFalse(self.w.export_btn.isEnabled())

    def test_cancel_interrupts_wait(self):
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": lambda **kw: pause(30)}):
            self.w.start()
            self.w.cancel.click()
            self.wait()
        self.assertEqual(self.w.states["linkedin"].text(), "Dihentikan")
        self.assertTrue(self.w.search.isEnabled())
