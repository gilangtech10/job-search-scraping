"""Uji kontrak backend web (server.py) terhadap web/src/lib/api.ts."""
import io
import json
import threading
import time
import unittest
from datetime import date, timedelta
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient
from openpyxl import load_workbook

import scraper
import server
from scrapers import common, linkedin
from workspace_data import Store


def job(source, jid, **kw):
    base = {"url": f"https://example.com/{source}/{jid}", "title": "Data Analyst",
            "company": "Acme", "location": "Jakarta"}
    return common.new_job(source, job_id=jid, **{**base, **kw})


class ServerTestCase(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.app = server.create_app(self.store, allowed_hosts=["testserver"], static_dir=None, delay=0)
        self.client = TestClient(self.app)
        self.addCleanup(self.store.close)

    def wait(self, run_id, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            run = self.client.get(f"/api/runs/{run_id}").json()
            if run["status"] != "running":
                return run
            time.sleep(0.02)
        self.fail("Proses tidak selesai")

    def search(self, funcs, **options):
        body = {"keywords": "data analyst", "location": "Indonesia", "pages": 1,
                "sources": list(funcs), "posted_within": "", "work_type": "", **options}
        with patch.dict(scraper.SCRAPE_FUNCS, funcs):
            response = self.client.post("/api/search", json=body)
            self.assertEqual(response.status_code, 200, response.text)
            return self.wait(response.json()["runId"])


class HealthMetaTests(ServerTestCase):
    def test_health_identifies_backend(self):
        data = self.client.get("/api/health").json()
        self.assertEqual((data["app"], data["mode"]), ("LokerDesk", "local"))

    def test_meta(self):
        data = self.client.get("/api/meta").json()
        self.assertEqual(data["portals"]["linkedin"], "LinkedIn")
        self.assertIn("Wawancara", data["stages"])
        self.assertIn("Indonesia", data["locations"])
        self.assertEqual(data["labels"]["title"], "Posisi")


class SearchTests(ServerTestCase):
    def test_search_merges_portals_and_archives(self):
        funcs = {"linkedin": lambda **kw: [job("linkedin", "1"), job("linkedin", "2", title="QA")],
                 "glints": lambda **kw: [job("glints", "g1")]}  # duplikat lintas portal dari linkedin/1
        run = self.search(funcs)
        self.assertEqual(run["status"], "done")
        self.assertEqual(run["kind"], "search")
        self.assertEqual(len(run["jobs"]), 2)
        self.assertTrue(all(j["_key"] and j["_state"] for j in run["jobs"]))
        self.assertEqual(run["portals"]["glints"], {"state": "done", "count": 1})
        self.assertEqual(run["known"], [])
        self.assertIsInstance(run["historyId"], int)
        self.assertIn("2 baru", run["message"])
        # Pencarian kedua: lowongan yang sama sudah dikenal.
        again = self.search({"linkedin": lambda **kw: [job("linkedin", "1")]})
        self.assertEqual(again["known"], [again["jobs"][0]["_key"]])
        self.assertEqual(len(self.client.get("/api/archive").json()), 2)
        history = self.client.get("/api/history").json()
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["options"]["known_count"], 1)

    def test_search_keeps_conflicting_salary_in_results_and_archive(self):
        run = self.search({
            "linkedin": lambda **kw: [job("linkedin", "1", salary_min=5_000_000, salary_max=6_000_000)],
            "glints": lambda **kw: [job("glints", "2", salary_min=12_000_000, salary_max=14_000_000)],
            "dealls": lambda **kw: [job("dealls", "3", salary_min=12_000_000, salary_max=14_000_000)],
        })
        salaries = {("linkedin", 5_000_000), ("glints", 12_000_000)}
        archived = self.client.get("/api/archive").json()
        for rows in (run["jobs"], archived):
            self.assertEqual(len(rows), 2)
            self.assertEqual({(j["source"], j["salary_min"]) for j in rows}, salaries)

    def test_options_reach_scraper_and_location_filter(self):
        calls = {}

        def fake(**kw):
            calls.update(kw)
            return [job("loker", "1", location="Bandung"), job("loker", "2", location="Medan")]
        run = self.search({"loker": fake}, location="Bandung", pages=2)
        self.assertEqual((calls["pages"], calls["location"], calls["details"]), (2, "Bandung", False))
        self.assertEqual([j["job_id"] for j in run["jobs"]], ["1"])

    def test_partial_and_failed_portals(self):
        def broken(**kw):
            common.report_issue("HTTP 429")
            return [job("jobstreet", "9")]
        run = self.search({"jobstreet": broken, "dealls": lambda **kw: (_ for _ in ()).throw(RuntimeError("x"))})
        self.assertEqual(run["portals"]["jobstreet"]["state"], "partial")
        self.assertEqual(run["portals"]["jobstreet"]["error"], "HTTP 429")
        self.assertEqual(run["portals"]["dealls"]["state"], "failed")
        self.assertEqual(run["status"], "done")
        self.assertIn("Parsial", run["message"])

    def test_stop(self):
        started = threading.Event()

        def slow(**kw):
            started.set()
            for _ in range(500):
                common.pause(0.01)
            return []
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": slow}):
            run_id = self.client.post("/api/search", json={
                "keywords": "x", "sources": ["linkedin"], "pages": 1}).json()["runId"]
            self.assertTrue(started.wait(5))
            self.assertEqual(self.client.post("/api/runs/{}/stop".format(run_id)).status_code, 204)
            run = self.wait(run_id)
        self.assertEqual(run["status"], "stopped")
        self.assertEqual(run["portals"]["linkedin"]["state"], "stopped")

    def test_only_one_search_at_a_time(self):
        gate = threading.Event()
        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": lambda **kw: gate.wait(5) and []}):
            first = self.client.post("/api/search", json={"keywords": "x", "sources": ["linkedin"]})
            second = self.client.post("/api/search", json={"keywords": "y", "sources": ["linkedin"]})
            gate.set()
            self.wait(first.json()["runId"])
        self.assertEqual(second.status_code, 409)

    def test_validation(self):
        for body in ({"keywords": " ", "sources": ["linkedin"]}, {"keywords": "x", "sources": []},
                     {"keywords": "x", "sources": ["evil"]}, {"keywords": "x", "sources": ["linkedin"], "pages": 0}):
            self.assertEqual(self.client.post("/api/search", json=body).status_code, 422, body)
        self.assertEqual(self.client.get("/api/runs/nope").status_code, 404)


class DetailTests(ServerTestCase):
    def test_details_update_history_archive_and_library(self):
        run = self.search({"linkedin": lambda **kw: [job("linkedin", "5", url="")]})
        target = run["jobs"][0]
        self.assertEqual(target["_state"], "Ringkas")
        self.client.post("/api/library/favorite", json={"jobs": [target], "favorite": True})
        with patch.object(linkedin, "_fetch_detail", return_value={"description": "Lengkap", "education": "S1"}):
            body = {"historyId": run["historyId"], "jobs": [target]}
            detail = self.wait(self.client.post("/api/details", json=body).json()["runId"])
        self.assertEqual(detail["kind"], "details")
        self.assertEqual(detail["progress"], {"done": 1, "total": 1})
        self.assertEqual(detail["jobs"][0]["_state"], "Diambil")
        self.assertIn("1 detail diambil", detail["message"])
        saved = self.client.get(f"/api/history/{run['historyId']}").json()["jobs"][0]
        self.assertEqual((saved["description"], saved["_state"]), ("Lengkap", "Diambil"))
        self.assertEqual(self.client.get("/api/archive").json()[0]["education"], "S1")
        self.assertEqual(self.client.get("/api/library").json()[0]["job"]["description"], "Lengkap")

    def test_detail_without_description_fails(self):
        target = server.public(job("linkedin", "6", url=""))
        with patch.object(linkedin, "_fetch_detail", return_value={"education": "S1"}):
            detail = self.wait(self.client.post("/api/details", json={"historyId": None, "jobs": [target]}).json()["runId"])
        self.assertEqual(detail["jobs"][0]["_state"], "Gagal")
        self.assertIn("1 gagal", detail["message"])


class FileTests(ServerTestCase):
    def test_demo_import_export_roundtrip(self):
        demo = self.client.get("/api/demo").json()
        self.assertEqual(len(demo), 3)
        self.assertTrue(all(j["source"] == "Demo" and j["_key"] for j in demo))
        demo[0]["_detail"] = "Diambil"
        for fmt in ("json", "csv", "xlsx"):
            response = self.client.post("/api/export", json={"jobs": demo, "format": fmt, "cv": "SQL Python"})
            self.assertEqual(response.status_code, 200)
            self.assertIn(f'.{fmt}"', response.headers["content-disposition"])
        exported = json.loads(self.client.post("/api/export", json={"jobs": demo, "format": "json"}).content)
        self.assertEqual(exported[0]["detail_status"], "Diambil")
        self.assertNotIn("_key", exported[0])
        imported = self.client.post("/api/import", files={"file": ("x.json", json.dumps(exported), "application/json")}).json()
        self.assertEqual(imported[0]["_detail"], "Diambil")
        self.assertEqual([j["_key"] for j in imported], [j["_key"] for j in demo])
        sheet = load_workbook(io.BytesIO(self.client.post(
            "/api/export", json={"jobs": demo, "format": "xlsx", "cv": "SQL"}).content)).active
        self.assertIn("Kecocokan CV (%)", [c.value for c in sheet[1]])

    def test_import_rejects_invalid(self):
        for content in ("{}", "not json", json.dumps([{"company": "x"}])):
            r = self.client.post("/api/import", files={"file": ("x.json", content, "application/json")})
            self.assertEqual(r.status_code, 400)

    def test_export_includes_stage(self):
        item = server.public(job("linkedin", "1"))
        self.client.post("/api/library/track", json={"job": item, "stage": "Tes", "note": "rahasia"})
        data = json.loads(self.client.post("/api/export", json={"jobs": [item], "format": "json", "stage": True}).content)
        self.assertEqual(data[0]["application_stage"], "Tes")
        self.assertNotIn("rahasia", json.dumps(data))


class LibraryTests(ServerTestCase):
    def test_favorite_and_track(self):
        item = server.public(job("linkedin", "1"))
        self.assertEqual(self.client.post("/api/library/favorite", json={"jobs": [item], "favorite": True}).status_code, 204)
        record, = self.client.get("/api/library").json()
        self.assertEqual((record["key"], record["favorite"], record["job"]["_key"]), (item["_key"], True, item["_key"]))
        self.client.post("/api/library/track", json={"job": item, "stage": "Wawancara", "note": "Kamis"})
        record, = self.client.get("/api/library").json()
        self.assertEqual((record["stage"], record["note"]), ("Wawancara", "Kamis"))
        self.assertEqual(self.client.post("/api/library/track", json={"job": item, "stage": "Bebas"}).status_code, 422)
        self.client.post("/api/library/favorite", json={"jobs": [item], "favorite": False})
        self.client.post("/api/library/track", json={"job": item, "stage": "", "note": ""})
        self.assertEqual(self.client.get("/api/library").json(), [])
        logs = json.dumps(self.client.get("/api/logs").json())
        self.assertNotIn("Kamis", logs)  # catatan pribadi tidak masuk log

    def test_client_cannot_spoof_key(self):
        item = server.public(job("linkedin", "1"))
        self.client.post("/api/library/favorite", json={"jobs": [{**item, "_key": "palsu"}], "favorite": True})
        self.assertEqual(self.client.get("/api/library").json()[0]["key"], item["_key"])


class HistoryLogTests(ServerTestCase):
    def test_history_delete_and_missing(self):
        run = self.search({"linkedin": lambda **kw: [job("linkedin", "1")]})
        self.assertEqual(self.client.delete(f"/api/history/{run['historyId']}").status_code, 204)
        self.assertEqual(self.client.get(f"/api/history/{run['historyId']}").status_code, 404)
        self.assertEqual(len(self.client.get("/api/archive").json()), 1)  # arsip tetap

    def test_logs_filter_page_export_clear(self):
        self.search({"linkedin": lambda **kw: [job("linkedin", "1")]}, keywords="rahasia sekali")
        data = self.client.get("/api/logs", params={"source": "Pencarian", "limit": 1}).json()
        self.assertGreaterEqual(data["total"], 2)
        self.assertEqual(len(data["items"]), 1)
        self.assertNotIn("rahasia", json.dumps(self.client.get("/api/logs").json()))
        csv_text = self.client.get("/api/logs/export").content.decode("utf-8-sig")
        self.assertTrue(csv_text.startswith("Waktu,Level,Sumber,Sesi,Aktivitas"))
        self.assertEqual(self.client.delete("/api/logs").status_code, 204)
        self.assertEqual(self.client.get("/api/logs").json()["total"], 0)


class CvDashboardResumeTests(ServerTestCase):
    def test_parse_cv_and_score(self):
        r = self.client.post("/api/cv/parse", files={"file": ("cv.txt", "PostgreSQL, TypeScript".encode(), "text/plain")})
        self.assertEqual(r.json()["text"], "PostgreSQL, TypeScript")
        self.assertEqual(self.client.post("/api/cv/parse", files={"file": ("cv.exe", b"x", "x")}).status_code, 400)
        item = server.public(job("linkedin", "1", skills="SQL, JavaScript, Go"))
        scores = self.client.post("/api/score", json={"cv": r.json()["text"], "jobs": [item]}).json()
        self.assertEqual(scores[item["_key"]]["score"], 67)
        self.assertEqual(scores[item["_key"]]["missing"], ["Go"])

    def test_dashboard(self):
        soon = (date.today() + timedelta(days=2)).isoformat()
        self.search({"linkedin": lambda **kw: [
            job("linkedin", "1", deadline=soon, skills="SQL, Python", salary_min=7_000_000,
                currency="IDR", salary_period="MONTH"),
            job("linkedin", "2", title="QA", company="Beta", skills="sql")]})
        data = self.client.get("/api/dashboard", params={"source": "", "days": 30}).json()
        self.assertEqual(data["totals"], {"all": 2, "soon": 1, "expired": 0, "unknown": 1})
        self.assertEqual(data["skills"][0]["label"], "SQL")
        self.assertEqual(data["skills"][0]["count"], 2)
        self.assertEqual(data["salaries"], [{"label": "Rp 5 – < 10 jt", "count": 1, "keys": [data["keys"]["soon"][0]]}])
        self.assertEqual((data["skillJobs"], data["salaryJobs"]), (2, 1))
        self.assertEqual(data["portals"][0]["label"], "LinkedIn")
        self.assertEqual(self.client.get("/api/dashboard", params={"source": "glints"}).json()["totals"]["all"], 0)

    def test_resume_save_export_suggest(self):
        self.assertEqual(self.client.get("/api/resumes").json(), [])
        cv = {"name": "Rina Lestari", "skills": "SQL", "lang": "id", "template": "ats",
              "experience": [{"role": "Analis", "org": "PT A", "place": "", "start": "2022", "end": "", "details": "Laporan"}]}
        first = self.client.post("/api/resumes", json={"label": "  Analis  ", "resume": cv})
        self.assertEqual((first.status_code, first.json()["label"]), (201, "Analis"))
        second = self.client.post("/api/resumes", json={"resume": {"name": "Budi"}}).json()
        url = f"/api/resumes/{first.json()['id']}"
        self.assertEqual(self.client.put(url, json={"label": "Admin", "resume": dict(cv, name="Rina L")}).status_code, 204)
        self.assertEqual([(r["label"], r["resume"]["name"]) for r in self.client.get("/api/resumes").json()],
                         [("Admin", "Rina L"), ("CV saya", "Budi")])
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual([r["id"] for r in self.client.get("/api/resumes").json()], [second["id"]])
        self.assertEqual(self.client.put(url, json={"resume": cv}).status_code, 404)
        with patch("workspace_data.MAX_RESUMES", 1):
            self.assertEqual(self.client.post("/api/resumes", json={"resume": cv}).status_code, 409)
        docx = self.client.post("/api/resume/export", params={"format": "docx"}, json=cv)
        self.assertIn("CV-Rina-Lestari.docx", docx.headers["content-disposition"])
        self.assertIn("word/document.xml", ZipFile(io.BytesIO(docx.content)).namelist())
        pdf = self.client.post("/api/resume/export", params={"format": "pdf"}, json=cv)
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.search({"linkedin": lambda **kw: [job("linkedin", "1", skills="SQL, Tableau")]})
        self.assertEqual(self.client.post("/api/resume/suggestions", json=cv).json(), {"skills": ["Tableau"]})


class SecurityTests(unittest.TestCase):
    def test_cross_site_requests_are_rejected(self):
        client = TestClient(server.create_app(Store(), allowed_hosts=["testserver"], static_dir=None))
        r = client.post("/api/library/favorite", json={"jobs": [], "favorite": True},
                        headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)
        ok = client.post("/api/library/favorite", json={"jobs": [], "favorite": True},
                         headers={"Origin": "http://testserver"})
        self.assertEqual(ok.status_code, 204)

    def test_unknown_host_rejected(self):
        client = TestClient(server.create_app(Store(), static_dir=None), base_url="http://attacker.example")
        self.assertEqual(client.get("/api/health").status_code, 400)

    def test_token_required_when_configured(self):
        client = TestClient(server.create_app(Store(), allowed_hosts=["testserver"], token="s3cret", static_dir=None))
        self.assertEqual(client.get("/api/health").status_code, 200)
        self.assertTrue(client.get("/api/health").json()["auth"])
        self.assertEqual(client.get("/api/meta").status_code, 401)
        self.assertEqual(client.get("/api/meta", headers={"Authorization": "Bearer s3cret"}).status_code, 200)

    def test_network_login_sets_private_session_cookie(self):
        token = "kode-fiktif-untuk-pengujian"
        store = Store()
        self.addCleanup(store.close)
        app = server.create_app(store, mode="server", token=token,
                                allowed_hosts=["desk.test"], static_dir=None)
        client = TestClient(app, base_url="https://desk.test:8765")
        self.assertFalse(client.get("/api/health").json()["authenticated"])
        self.assertEqual(client.get("/api/resumes").status_code, 401)
        self.assertEqual(client.post("/api/auth/login", json={"code": "salah"}).status_code, 401)
        response = client.post("/api/auth/login", json={"code": token},
                               headers={"Origin": "https://desk.test:8765"})
        self.assertEqual(response.status_code, 204)
        cookie = response.headers["set-cookie"]
        for value in ("__Host-lokerdesk_session=", "HttpOnly", "Secure", "SameSite=strict", "Path=/"):
            self.assertIn(value, cookie)
        self.assertNotIn(token, cookie)
        self.assertTrue(client.get("/api/health").json()["authenticated"])
        response = client.post("/api/resumes", json={"resume": {"name": "CV Dummy"}})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["cache-control"], "no-store")

        clock = time.monotonic
        with patch.object(server.time, "monotonic", side_effect=lambda: clock() + server.SESSION_TTL + 1):
            self.assertEqual(client.get("/api/resumes").status_code, 401)

    def test_network_requires_https_and_configured_origin(self):
        store = Store()
        self.addCleanup(store.close)
        app = server.create_app(store, mode="server", token="kode-fiktif",
                                allowed_hosts=["desk.test", "desk-alt.test"], static_dir=None)
        self.assertEqual(TestClient(app, base_url="http://desk.test").get("/api/health").status_code, 400)
        self.assertEqual(TestClient(app, base_url="https://unknown.test").get("/api/health").status_code, 400)
        client = TestClient(app, base_url="https://desk.test")
        for origin in ("https://desk-alt.test", "https://desk.test:8766", "http://desk.test"):
            response = client.post("/api/auth/login", json={"code": "kode-fiktif"}, headers={"Origin": origin})
            self.assertEqual(response.status_code, 403, origin)

    def test_cli_rejects_network_without_tls_before_opening_db(self):
        with patch.object(server, "Store") as store, patch("sys.stderr", new=io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as error:
                server.main(["--host", "0.0.0.0"])
        self.assertEqual(error.exception.code, 2)
        self.assertIn("wajib untuk akses jaringan", stderr.getvalue())
        store.assert_not_called()

    def test_serves_built_frontend(self):
        from tests import scratch_directory
        with scratch_directory() as tmp:
            (tmp / "index.html").write_text("<!doctype html><title>LokerDesk</title>", encoding="utf-8")
            client = TestClient(server.create_app(Store(), allowed_hosts=["testserver"], static_dir=tmp))
            self.assertIn("LokerDesk", client.get("/").text)
            self.assertEqual(client.get("/api/health").json()["app"], "LokerDesk")


if __name__ == "__main__":
    unittest.main()
