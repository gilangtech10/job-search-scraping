import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from cv_match import compare, read_cv
from scrapers import common
from tests import scratch_directory
from workspace_data import Store, job_key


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
