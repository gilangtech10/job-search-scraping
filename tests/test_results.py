import json
import os
from threading import Event
from datetime import date
import unittest
from unittest.mock import patch, Mock

from scrapers import common, linkedin, dealls, kalibrr
from scrapers.enrichment import target, enrich, eligible
from tests import scratch_directory
from workspace_data import job_key
import scraper

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import QApplication, QFileDialog, QComboBox, QRadioButton
    from desktop import Window
    from results_filters import accepts, short_pay
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    Window = None


def jobs():
    return [common.new_job("linkedin", title=name, job_id=str(i), location="Jakarta")
            for i, name in enumerate(["Data Analyst", "Engineer", "Admin"], 1)]


class QueueTest(unittest.TestCase):
    def test_reject_unsafe_destinations(self):
        for source, url in [("dealls", "https://dealls.com.example.org/loker/foo"),
                            ("loker", "https://elsewhere.example/offer.html"),
                            ("loker", "file:///secret.html"),
                            ("dealls", "https://dealls.com/loker/"),
                            ("linkedin", "")]:
            self.assertFalse(target({"source": source, "job_id": "../", "url": url}))
        self.assertEqual(target({"source": "dealls", "url": "https://dealls.com/loker/test?private"}),
                         "https://dealls.com/loker/test")
        self.assertFalse(eligible({"source": "Demo"}))

    def test_cancel_after_one_and_skip_completed(self):
        stop = Event()
        updated = []
        def result(job, error):
            updated.append(job)
            stop.set()
        with patch.object(linkedin, "_fetch_detail", return_value={"description": "full"}) as detail:
            enrich(jobs(), stop, Mock(), result, delay=0)
        self.assertEqual(detail.call_count, 1)
        self.assertEqual(len(updated), 1)
        self.assertFalse(eligible(updated[0]))

    def test_error_does_not_erase_summary_or_stop_next(self):
        batch = jobs()
        batch[0]["description"] = "short"
        callback = Mock()
        with patch.object(linkedin, "_fetch_detail", side_effect=[ValueError(), {}, {"skills": "SQL"}]), \
                patch("scrapers.enrichment.make_session") as session:
            enrich(batch, Event(), Mock(), callback, delay=0)
        session.return_value.close.assert_called_once()
        data = [call.args[0] for call in callback.call_args_list]
        self.assertEqual(data[0]["description"], "short")
        self.assertTrue(eligible(data[1]))
        self.assertEqual(data[2]["skills"], "SQL")

    def test_cross_portal_dispatch_and_reuse(self):
        from contextlib import ExitStack
        from scrapers.enrichment import MODULES
        batch = [common.new_job(source, job_id="123", url=link) for source, link in (
            ("linkedin", ""), ("jobstreet", ""), ("indeed", ""), ("glints", ""),
            ("dealls", "https://dealls.com/loker/data-analyst"),
            ("loker", "https://www.loker.id/data.html"))]
        callback = Mock()
        with ExitStack() as stack:
            calls = [stack.enter_context(patch.object(module, "_fetch_detail", autospec=True,
                     return_value={"description": "data"})) for module in MODULES.values()]
            enrich(batch, Event(), Mock(), callback, delay=0)
        self.assertEqual(callback.call_count, 6)
        self.assertTrue(all(c.call_count == 1 for c in calls))
        self.assertTrue(all(call.args[0]["description"] == "data" for call in callback.call_args_list))

    def test_reuse_inline_details(self):
        response = Mock()
        response.json.return_value = {"jobs": [{"id": 1, "name": "Test", "description": "<p>full</p>"}]}
        with patch.object(kalibrr, "_get", return_value=response):
            item, = kalibrr.scrape(details=False)
        self.assertEqual(item["description"], "full")
        response.json.return_value = {"data": {"docs": [{"id": 1, "slug": "role", "description": "full"}]}}
        with patch.object(dealls, "_get", return_value=response), patch.object(dealls, "_fetch_detail") as get:
            item, = dealls.scrape(details=False)
        get.assert_not_called()
        self.assertFalse(eligible(item))


@unittest.skipUnless(Window, "GUI tidak terpasang")
class ResultsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.jobs = jobs()
        self.w.refresh()

    def tearDown(self):
        self.w.close()

    def wait(self):
        self.assertTrue(self.w.pool.waitForDone(3000))
        self.app.processEvents()
        self.assertFalse(self.w.running)

    def test_search_then_checked_after_sort_and_restore(self):
        self.w.toggle_sources()
        self.w.checks["linkedin"].setChecked(True)
        self.w.keyword.setText("analyst")
        fake = Mock(return_value=jobs())
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": fake}):
            self.w.start()
            self.wait()
        self.assertFalse(fake.call_args.kwargs["details"])
        self.w.table.sortItems(0, Qt.AscendingOrder)
        self.w.table.item(0, 6).setCheckState(Qt.Checked)
        expected, = self.w.checked_jobs()
        self.assertEqual(expected["job_id"], "3")
        self.w.store.record(expected, favorite=True, stage="Tes", note="Private")
        checked = []
        def choose():
            dlg = self.app.activeModalWidget()
            checked.extend(r.text() for r in dlg.findChildren(QRadioButton) if r.isChecked())
            dlg.accept()
        with patch.object(linkedin, "_fetch_detail",
                          return_value={"skills": "SQL", "description": "Lengkap"}) as detail:
            QTimer.singleShot(0, choose)
            self.w.fetch.click()
            self.wait()
        self.assertIn("dicentang", checked[0])
        detail.assert_called_once()
        self.assertEqual(detail.call_args.args[1], "3")
        self.assertFalse(self.w.jobs[0]["skills"])
        self.assertEqual(self.w.jobs[2]["skills"], "SQL")
        self.assertFalse(eligible(self.w.jobs[2]))
        self.assertEqual(self.w.library[job_key(expected)]["note"], "Private")
        self.assertEqual(json.loads(self.w.library[job_key(expected)]["job"])["skills"], "SQL")
        self.w.navigate(3)
        self.w.history.restore.click()
        self.assertEqual(self.w.jobs[2]["skills"], "SQL")
        self.assertFalse(self.w.running)

    def test_combined_filters_and_units(self):
        self.w.demo()
        item = self.w.jobs[0].copy()
        item.update(work_arrangement="WFH", posted_date="2026-12-14", deadline="2026-12-15")
        settings = dict(mode="remote", days=3, active=True, location="Jakarta", minimum=6000000,
                        source="Demo", untracked=True, score=60)
        def ok():
            return accepts(item, settings, {}, 70, date(2026, 12, 15))
        self.assertTrue(ok())
        self.assertEqual(short_pay(item), "Rp 7–9 jt/bln")
        item["currency"] = "USD"
        self.assertFalse(ok())
        item.update(currency="IDR", salary_period="HOUR")
        self.assertFalse(ok())
        item.update(salary_period="MONTH", deadline="2026-12-14")
        self.assertFalse(ok())
        item.update(deadline="", posted_date="2026-12-12")
        self.assertFalse(ok())

    def test_filters_modal_and_reset(self):
        self.w.demo()
        def apply():
            dlg = self.app.activeModalWidget()
            dlg.findChildren(QComboBox)[1].setCurrentIndex(2)
            dlg.accept()
        QTimer.singleShot(0, apply)
        self.w.filters_btn.click()
        self.assertEqual(self.w.table.rowCount(), 1)
        self.assertEqual(self.w.job_at(0)["work_arrangement"], "Hybrid")
        self.w.reset_btn.click()
        self.assertEqual(self.w.table.rowCount(), 3)

    def test_export_and_batch_favorites_only_visible_checks(self):
        self.w.mark_all.click()
        self.w.filter.setText("Admin")
        self.assertEqual(len(self.w.marked), 1)
        self.w.filter.clear()
        with scratch_directory() as tmp:
            out = tmp / "one.json"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(out), "JSON (*.json)")):
                self.w.export_btn.click()
            self.assertEqual(json.loads(out.read_text(encoding="utf8")), self.w.jobs[2:])
        self.w.favorite_btn.click()
        self.w.navigate(1)
        self.assertEqual(self.w.table.rowCount(), 1)
        self.assertEqual(self.w.job_at(0)["title"], "Admin")

    def test_filter_scope_and_persist_detail_marker(self):
        self.w.filter.setText("Admin")
        with patch.object(linkedin, "_fetch_detail",
                          return_value={"education": "S1", "description": "Lengkap"}) as detail:
            self.w.start_details(self.w.displayed())
            self.wait()
            self.assertEqual(detail.call_args.args[1], "3")
            self.assertEqual(detail.call_count, 1)
        self.assertEqual(self.w.job_at(0)["education"], "S1")
        with scratch_directory() as tmp:
            out = tmp / "admin.json"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(out), "JSON (*.json)")):
                self.w.export_results()
            self.w.import_data(out)
            self.assertEqual(self.w.job_at(0)["education"], "S1")
            self.assertFalse(eligible(self.w.job_at(0)))

    def test_numeric_salary_sort(self):
        self.w.demo()
        self.w.jobs[0]["salary_min"] = 11000000
        self.w.refresh()
        self.w.table.sortItems(2, Qt.DescendingOrder)
        self.assertEqual(self.w.job_at(0)["salary_min"], 11000000)
        self.assertEqual(self.w.job_at(1)["salary_min"], 5500000)

    def test_columns_and_compact_mode(self):
        self.w.compact = False
        self.w.optional_columns.add(8)
        self.w.refresh()
        self.assertFalse(self.w.table.isColumnHidden(8))
        self.assertEqual(self.w.table.verticalHeader().defaultSectionSize(), 60)
        self.w.table.sortItems(8, Qt.AscendingOrder)
        self.w.optional_columns.remove(8)
        self.w.compact = True
        self.w.refresh()
        self.assertEqual(self.w.table.verticalHeader().defaultSectionSize(), 40)
        self.assertTrue(self.w.table.isColumnHidden(8))
        self.assertTrue(self.w.current_job())
