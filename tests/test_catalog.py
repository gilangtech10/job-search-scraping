import os
import json
import sqlite3
import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

from tests import scratch_directory
from scrapers import common, jobstreet
from vacancies import deadline_state
from workspace_data import Store, job_key
import scraper

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from desktop import Window
    from dashboard import metrics
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    Window = None


def listing(jid, **overrides):
    base = dict(title="Programmer", job_id=jid, company="Office", location="Bandung")
    base.update(overrides)
    return common.new_job("jobstreet", **base)


class CatalogTests(unittest.TestCase):
    def test_archive_survives_retention_and_restart(self):
        with scratch_directory() as tmp:
            file = tmp / "jobs.sqlite"
            db = Store(file)
            with patch("workspace_data.MAX_HISTORY", 1):
                db.archive({}, "Selesai", [listing(1)])
                db.archive({}, "Selesai", [listing(2)])
            db.close()
            db = Store(file)
            self.assertEqual(len(db.history()), 1)
            self.assertEqual(len(db.catalog.all()), 2)
            _, jobs, prior = db.capture({}, "Selesai", [listing(1)])
            self.assertEqual(prior, {job_key(jobs[0])})
            self.assertEqual(len(db.catalog.all()), 2)
            db.close()

    def test_legacy_migration_repeatable(self):
        with scratch_directory() as tmp:
            file = tmp / "old.sqlite"
            db = sqlite3.connect(file)
            db.execute("CREATE TABLE searches(id INTEGER PRIMARY KEY, time TEXT, options TEXT, status TEXT, count INTEGER, results TEXT)")
            for i in range(2):
                db.execute("INSERT INTO searches VALUES(?,?,?,?,?,?)",
                           (i, "2026-12-12", "{}", "Selesai", 1, json.dumps([listing(10)])))
            db.commit()
            db.close()
            for _ in range(2):
                db = Store(file)
                self.assertEqual(len(db.catalog.all()), 1)
                self.assertEqual(len(db.history()), 2)
                db.close()

    def test_preserves_enrichment_and_application_when_deadline_changes(self):
        db = Store()
        job = listing(1, deadline="2026-11-23", description="Full")
        job["_detail"] = "Diambil"
        db.archive({}, "Selesai", [job])
        db.record(job, favorite=True, stage="Tes", note="catatan")
        _, matches, prior = db.capture({}, "Selesai", [listing(1, deadline="2026-12-31", description="Excerpt")])
        self.assertEqual(matches[0]["deadline"], "2026-12-31")
        self.assertEqual(matches[0]["description"], "Full")
        self.assertEqual(len(prior), 1)
        record = db.library()[job_key(job)]
        self.assertEqual(record["stage"], "Tes")
        self.assertEqual(record["note"], "catatan")
        self.assertEqual(json.loads(record["job"])["deadline"], "2026-12-31")
        db.close()

    def test_fallback_url_and_cross_portal(self):
        db = Store()
        job = listing("", url="https://example.org/jobs/1?utm_campaign=old")
        db.archive({}, "Selesai", [job])
        db.archive({}, "Selesai", [dict(job, url="https://example.org/jobs/1?trk=new")])
        db.archive({}, "Selesai", [dict(job, source="linkedin", job_id="11", title=" PROGRAMMER ")])
        self.assertEqual(len(db.catalog.all()), 1)
        db.close()

    def test_conflicting_salary_no_longer_resolves_to_old_alias(self):
        db = Store()
        self.addCleanup(db.close)
        primary = listing(1, salary_min=5_000_000, salary_max=6_000_000)
        alternate = dict(primary, source="linkedin", job_id="42")
        db.capture({}, "Selesai", [primary, alternate])
        db.record(primary, favorite=True, stage="Tes", note="catatan")
        self.assertEqual(len(db.catalog.all()), 1)

        alternate.update(salary_min=12_000_000, salary_max=14_000_000)
        _, jobs, known = db.capture({}, "Selesai", [alternate])
        self.assertEqual([job_key(j) for j in jobs], [job_key(alternate)])
        self.assertFalse(known)
        self.assertEqual({job_key(j) for j in db.catalog.all()}, {job_key(primary), job_key(alternate)})
        self.assertEqual(db.library()[job_key(primary)]["note"], "catatan")

        # Pembaruan gaji tidak membuat ID iklan yang sama menjadi iklan baru.
        alternate["salary_min"] = 5_000_000
        alternate["salary_max"] = 6_000_000
        _, _, known = db.capture({}, "Selesai", [alternate])
        self.assertEqual(known, {job_key(alternate)})
        self.assertEqual(len(db.catalog.all()), 2)

    def test_cutoff_uses_local_calendar(self):
        today = date(2026, 12, 15)
        for days, expected in [(-1, "expired"), (0, "today"), (1, "soon"), (6, "soon"), (7, "later")]:
            deadline = (today + timedelta(days=days)).isoformat()
            self.assertEqual(deadline_state({"deadline": deadline}, today), expected)
        self.assertEqual(deadline_state({"deadline":"n/a"}, today), "unknown")


class JobStreetTests(unittest.TestCase):
    def setUp(self):
        self.resume = patch.object(jobstreet, "_resume_at", 0)
        self.resume.start()
        self.addCleanup(self.resume.stop)

    def test_denied_no_repeat_then_cooldown(self):
        session = Mock()
        session.get.return_value = Mock(status_code=403, headers={})
        with common.portal_context() as errors:
            self.assertIsNone(jobstreet._get(session, "https://example.org"))
            self.assertIsNone(jobstreet._get(session, "https://example.org"))
        self.assertEqual(session.get.call_count, 1)
        self.assertIn("403", errors[0])
        self.assertGreater(jobstreet.cooldown(), 0)

    def test_partial_on_repeated_429(self):
        session = Mock()
        html = '<article data-job-id="7"><a data-automation="jobTitle" href="/job/7">IT</a></article>'
        limited = Mock(status_code=429, headers={"Retry-After": "20"})
        session.get.side_effect = [Mock(status_code=200, text=html), limited, limited]
        with patch.object(jobstreet, "_session", return_value=session), \
                patch.object(jobstreet, "pause") as wait, common.portal_context() as issues:
            jobs = jobstreet.scrape("test", pages=4, delay=0)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(session.get.call_count, 3)
        wait.assert_any_call(20)
        self.assertIn("429", issues[0])

    def test_long_retry_after_not_shortened(self):
        session = Mock()
        session.get.return_value = Mock(status_code=429, headers={"Retry-After": "300"})
        self.assertIsNone(jobstreet._get(session, "https://example.org"))
        self.assertGreaterEqual(jobstreet.cooldown(), 299)
        session.get.assert_called_once()


@unittest.skipUnless(Window, "GUI tidak terpasang")
class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()

    def tearDown(self):
        self.w.close()

    def test_dropdown_completion_and_custom_query(self):
        w = self.w
        self.assertTrue(w.keywords_box.isEditable())
        self.assertTrue(w.locations_box.isEditable())
        self.assertEqual(w.location.text(), "Indonesia")
        w.keywords_box.completer().setCompletionPrefix("python")
        self.assertGreater(w.keywords_box.completer().completionCount(), 0)
        w.locations_box.setCurrentText("Lokasi pilihan")
        w.keywords_box.setCurrentText("Teknisi lokal pilihan")
        w.toggle_sources()
        w.checks["linkedin"].setChecked(True)
        fake = Mock(return_value=[])
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": fake}):
            w.start()
            self.assertTrue(w.pool.waitForDone(4000))
            self.app.processEvents()
        self.assertEqual(fake.call_args.kwargs["keywords"], "Teknisi lokal pilihan")
        self.assertEqual(fake.call_args.kwargs["location"], "Lokasi pilihan")

    def test_skip_past_results_and_reopen_all(self):
        w = self.w
        w.keyword.setText("IT")
        w.toggle_sources()
        w.checks["jobstreet"].setChecked(True)
        with patch.dict(scraper.SCRAPE_FUNCS, {"jobstreet": Mock(return_value=[listing(1), listing(2)])}):
            for count in (2, 0):
                w.start()
                self.assertTrue(w.pool.waitForDone(4000))
                self.app.processEvents()
                self.assertEqual(w.table.rowCount(), count)
            self.assertIn("Tidak ada lowongan baru", w.empty_title.text())
            for scope in (1, 2):
                w.scope.setCurrentIndex(scope)
                self.assertEqual(w.table.rowCount(), 2)

    def test_dashboard_drilldown_and_expiry(self):
        today = date.today()
        items = [listing(1, deadline=str(today)), listing(2),
                 listing(3, deadline=str(today-timedelta(days=1)))]
        w = self.w
        w.store.archive({}, "Selesai", items)
        w.navigate(5)
        self.assertEqual(metrics(w.dashboard.jobs, today), (3, 1, 1, 1))
        w.dashboard.deadlines(2)
        self.assertEqual(w.table.rowCount(), 1)
        self.assertEqual(w.table.item(0, 12).text(), "Kedaluwarsa")
        w.reset_filters()
        self.assertEqual(w.table.rowCount(), 3)
        w.filters = {"deadline": "today|soon|later|unknown"}
        w.refresh()
        self.assertEqual(w.table.rowCount(), 2)
        w.navigate(5)
        w.dashboard.portal.setCurrentIndex(w.dashboard.portal.findData("linkedin"))
        self.assertFalse(w.dashboard.jobs)
