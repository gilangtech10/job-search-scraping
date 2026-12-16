"""Log debug JSONL, serta regresi Loker.id 404 dan rotasi fingerprint 401."""
import json
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

import debuglog
import scraper
import server
from scrapers import common, loker
from tests import scratch_directory
from workspace_data import Store


def response(text="", status=200, headers=None):
    return Mock(text=text, status_code=status, headers=headers or {}, url="")


class DebugLogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = scratch_directory()
        folder = self.tmp.__enter__()
        self.addCleanup(self.tmp.__exit__, None, None, None)
        self.addCleanup(debuglog.disable)
        debuglog.enable(folder)
        self.folder = folder

    def records(self):
        lines = []
        for path in self.folder.glob("debug-*.jsonl"):
            lines += [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
        return lines

    def test_disabled_writes_nothing(self):
        debuglog.disable()
        debuglog.write("x")
        self.assertEqual(self.records(), [])

    def test_http_issue_parse_and_portal_context(self):
        html = "<html><title>Halaman baru</title><main>Menu saja</main></html>"
        args = scraper.build_parser().parse_args(["-k", "admin", "-p", "1", "-d", "0"])
        session = Mock()
        session.get.return_value = response(html)
        with patch.object(loker, "make_session", return_value=session):
            jobs, _, error = scraper.scrape_source("loker", args)
        self.assertIn("struktur halaman", error)
        rows = self.records()
        events = [r["event"] for r in rows]
        for name in ("portal_start", "http", "parse", "issue", "parse_unrecognized", "portal_end"):
            self.assertIn(name, events)
        self.assertTrue(all(r.get("portal") == "loker" for r in rows))
        http = next(r for r in rows if r["event"] == "http")
        self.assertEqual((http["status"], http["params"]["q"]), (200, "admin"))
        broken = next(r for r in rows if r["event"] == "parse_unrecognized")
        self.assertTrue((self.folder / broken["snapshot"]).read_text(encoding="utf-8").startswith("<html>"))
        end = next(r for r in rows if r["event"] == "portal_end")
        self.assertEqual((end["count"], end["level"]), (0, "warning"))

    def test_failed_response_body_and_headers_logged_without_secrets(self):
        session = Mock()
        session.get.return_value = response("<p>Login required</p>", 401,
                                            {"cf-mitigated": "challenge", "set-cookie": "rahasia"})
        with common.portal_context():
            common.request(session.get, "https://example.com/view?jk=1&token=abc", params={"jk": "1"})
        row = self.records()[-1]
        self.assertEqual(row["status"], 401)
        self.assertIn("Login required", row["body"])
        self.assertEqual(row["headers"], {"cf-mitigated": "challenge"})
        self.assertNotIn("abc", json.dumps(row))
        self.assertNotIn("rahasia", json.dumps(row))

    def test_server_run_lifecycle_and_unhandled_exception(self):
        store = Store()
        app = server.create_app(store, allowed_hosts=["testserver"], static_dir=None, delay=0)
        client = TestClient(app, raise_server_exceptions=False)
        self.assertTrue(client.get("/api/health").json()["debug"])
        fake = lambda **kw: [common.new_job("linkedin", job_id="1", title="A")]
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": fake}):
            run_id = client.post("/api/search", json={"keywords": "x", "sources": ["linkedin"]}).json()["runId"]
            import time
            for _ in range(200):
                if client.get(f"/api/runs/{run_id}").json()["status"] != "running":
                    break
                time.sleep(0.02)
        rows = self.records()
        self.assertIn(("run_start", run_id), [(r["event"], r.get("run")) for r in rows])
        self.assertIn(("run_end", run_id), [(r["event"], r.get("run")) for r in rows])
        end = next(r for r in rows if r["event"] == "portal_end")
        self.assertEqual((end["run"], end["portal"], end["count"]), (run_id, "linkedin", 1))
        with patch.object(server.Backend, "dashboard", side_effect=RuntimeError("rusak")):
            self.assertEqual(client.get("/api/dashboard").status_code, 500)
        crash = [r for r in self.records() if r["event"] == "exception"][-1]
        self.assertIn("RuntimeError: rusak", crash["traceback"])

    def test_cli_summary(self):
        debuglog.write("issue", "warning", portal="indeed", message="HTTP 401")
        with patch("sys.stdout") as out:
            self.assertEqual(debuglog.main(["summary"]), 0)
        self.assertIn("HTTP 401", "".join(c.args[0] for c in out.write.call_args_list))


class RegressionTests(unittest.TestCase):
    def test_loker_404_after_last_page_is_end_not_failure(self):
        card = "<article class='card'><a href='/it/{0}.html'></a><h3>Job {0}</h3></article>"
        args = scraper.build_parser().parse_args(["-p", "3", "-d", "0"])
        session = Mock()
        session.get.side_effect = [response(card.format(1)), response("Not found", 404)]
        with patch.object(loker, "make_session", return_value=session):
            jobs, _, error = scraper.scrape_source("loker", args)
        self.assertEqual((len(jobs), error), (1, ""))

    def test_loker_stops_at_last_page(self):
        page = "<article class='card'><a href='/it/1.html'></a><h3>Job</h3></article>" \
               '<script>{"current_page":1,"last_page":1}</script>'
        with patch.object(loker, "http_get", return_value=response(page)) as get:
            loker.scrape("admin", pages=5, delay=0)
        self.assertEqual(get.call_count, 1)

    def test_rotation_does_not_accept_or_cache_401(self):
        blocked, unauthorized = response(status=403), response(status=401)
        first, second = Mock(), Mock()
        first.get.return_value, second.get.return_value = blocked, unauthorized
        with patch.object(common, "load_cached_fingerprint", return_value=""), \
                patch.object(common, "save_cached_fingerprint") as save:
            session = common.ImpersonatedSession("indeed", "fp-a", ["fp-b"])
            with patch.object(session, "_new", side_effect=[first, second]):
                result = session.get("https://example.com")
        self.assertEqual(result.status_code, 403)
        self.assertEqual(session.fingerprint, "fp-a")
        save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
