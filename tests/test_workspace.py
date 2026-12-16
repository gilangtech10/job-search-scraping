import csv
import os
import json
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from cv_match import compare, read_cv
from scrapers import common
from tests import scratch_directory
from workspace_data import Store, job_key
import scraper

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import QApplication, QComboBox, QFileDialog, QPlainTextEdit
    from desktop import Window
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    Window = None


class StoreTests(unittest.TestCase):
    def test_reopen_and_remove_independently(self):
        with scratch_directory() as tmp:
            file = tmp / "desk.sqlite3"
            first = Store(file)
            job = common.new_job("a", job_id=123, title="A")
            first.record(job, favorite=True)
            first.record(job, stage="Tes", note="private")
            first.archive({"keywords": "analyst"}, "Selesai", [job])
            first.log("Info", "Lamaran", "Test", "abc")
            first.close()
            db = Store(file)
            key = job_key(job)
            self.assertEqual(db.library()[key]["note"], "private")
            self.assertTrue(db.library()[key]["favorite"])
            self.assertEqual(db.restore(db.history()[0]["id"])[1], [job])
            self.assertEqual(db.events(query="abc")[0]["message"], "Test")
            db.forget(db.history()[0]["id"])
            db.record(job, favorite=False)
            self.assertEqual(db.library()[key]["stage"], "Tes")
            db.record(job, stage="", note="")
            self.assertEqual(db.library(), {})
            db.close()

    def test_retention_and_search(self):
        db = Store()
        with patch("workspace_data.MAX_LOGS", 2), patch("workspace_data.MAX_HISTORY", 2):
            for i in range(4):
                db.log("Detail", "A", f"event {i}", "one")
                db.archive({}, "Selesai", [])
        self.assertEqual(len(db.history()), 2)
        self.assertEqual(len(db.events()), 2)
        self.assertEqual(len(db.events(query="Event 2")), 1)
        self.assertFalse(db.events(source="B"))
        self.assertFalse(db.events(level="Info"))
        db.clear_log()
        self.assertEqual(db.events(), [])
        db.close()

    def test_network_log_without_request_content(self):
        session = Mock()
        session.get.side_effect = [Mock(status_code=429, headers={"Retry-After": "1"}),
                                   Mock(status_code=200)]
        logs = []
        with common.portal_context(audit=lambda level, msg: logs.append(msg)), \
                patch.object(common.time, "sleep"), patch("builtins.print"):
            common.http_get(session, "https://example.org", params={"secret": "private", "page": 2})
        text = " ".join(logs)
        for expected in ("429", "Jeda", "diulang", "200", "page 2"):
            self.assertIn(expected, text)
        self.assertNotIn("private", text)
        self.assertNotIn("example.org", text)

    def test_match_boundaries_and_empty(self):
        score, found, missed = compare({"skills": "Java, SQL, C++, C#, sql"}, "JavaScript, C++, C#")
        self.assertEqual(score, 50)
        self.assertEqual(found, ["C++", "C#"])
        self.assertEqual(missed, ["Java", "SQL"])
        self.assertEqual(compare({"title": "Koordinator"}, "SQL")[0], None)
        self.assertEqual(compare({"description": "Butuh Python dan Power BI"}, "Python")[0], 50)

    def test_read_txt_docx(self):
        with scratch_directory() as tmp:
            docx = tmp / "test.docx"
            with ZipFile(docx, "w") as z:
                z.writestr("word/document.xml", '<w:document xmlns:w="urn:word"><w:p><w:r><w:t>SQL</w:t></w:r></w:p></w:document>')
            self.assertEqual(read_cv(docx), "SQL")
            txt = tmp / "test.txt"
            txt.write_text("Excel", encoding="utf8")
            self.assertEqual(read_cv(txt), "Excel")
            txt.write_text("", encoding="utf8")
            with self.assertRaises(ValueError):
                read_cv(txt)


@unittest.skipUnless(Window, "GUI tidak terpasang")
class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()

    def tearDown(self):
        self.w.close()

    def test_run_log_history_and_repeat(self):
        self.w.toggle_sources()
        self.w.checks["linkedin"].setChecked(True)
        self.w.keyword.setText("dev")
        self.w.pages.setValue(2)
        example = common.new_job("linkedin", title="test")
        fake = Mock(return_value=[example])
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": fake}):
            self.w.start()
            self.w.navigate(3)
            self.assertTrue(self.w.pool.waitForDone(2000))
            self.app.processEvents()
            self.assertEqual(self.w.history.table.rowCount(), 1)
            self.w.history.logs.click()
            self.assertTrue(self.w.activity.rows())
            self.assertTrue(all(r["run"] == self.w.run_id for r in self.w.activity.rows()))
            self.w.navigate(3)
            self.w.keyword.clear()
            self.w.history.restore.click()
            self.assertEqual(self.w.keyword.text(), "dev")
            self.assertEqual(self.w.current_job(), example)
            self.assertEqual(fake.call_count, 1)
            self.w.navigate(3)
            self.w.history.repeat.click()
            self.assertTrue(self.w.pool.waitForDone(2000))
            self.app.processEvents()
            self.assertEqual(fake.call_count, 2)
            self.assertEqual(fake.call_args.kwargs["pages"], 2)

    def test_saved_jobs_cv_and_tracker(self):
        self.w.demo()
        self.w.favorite_btn.click()
        self.w.navigate(1)
        self.assertEqual(self.w.table.rowCount(), 1)

        def update():
            dialog = self.app.activeModalWidget()
            dialog.findChild(QComboBox).setCurrentText("Tes")
            dialog.findChild(QPlainTextEdit).setPlainText("private note")
            dialog.accept()

        QTimer.singleShot(0, update)
        self.w.track_btn.click()
        self.w.favorite_btn.click()
        self.assertEqual(self.w.table.rowCount(), 0)
        self.w.navigate(2)
        self.assertEqual(self.w.table.item(0, 5).text(), "Tes")
        self.w.stage_filter.setCurrentText("Ditolak")
        self.assertEqual(self.w.table.rowCount(), 0)
        self.w.stage_filter.setCurrentIndex(0)

        def enter_cv():
            dialog = self.app.activeModalWidget()
            dialog.findChild(QPlainTextEdit).setPlainText("Python SQL private cv")
            dialog.accept()

        QTimer.singleShot(0, enter_cv)
        self.w.cv_button.click()
        self.assertEqual(self.w.table.item(0, 4).text(), "67%")
        with scratch_directory() as tmp:
            dst = tmp / "track.json"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dst), "JSON (*.json)")):
                self.w.export_btn.click()
            data = json.loads(dst.read_text(encoding="utf8"))[0]
            self.assertEqual(data["application_stage"], "Tes")
            self.assertEqual(data["cv_match"], 67)
            self.assertNotIn("private", str(data))
            self.w.navigate(4)
            dst = tmp / "app.csv"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dst), "")):
                self.w.activity.export()
            self.assertNotIn("private", dst.read_text(encoding="utf-8-sig"))

    def test_numeric_sort_and_active_query(self):
        self.w.demo()
        self.w.cv = "Excel SQL Power BI Python"
        self.w.refresh()
        self.w.table.sortItems(4, Qt.DescendingOrder)
        self.assertEqual(self.w.table.item(0, 4).text(), "100%")
        self.w.navigate(4)
        self.w.activity.source.setCurrentText("Berkas")
        self.w.activity.refresh()
        self.assertEqual(self.w.activity.table.rowCount(), 1)
        with scratch_directory() as tmp:
            path = tmp / "log.csv"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                self.w.activity.export()
            with path.open(encoding="utf-8-sig") as handle:
                self.assertEqual(len(list(csv.reader(handle))), 2)
