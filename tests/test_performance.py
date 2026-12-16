import argparse
import contextlib
import io
import math
import os
from tests import scratch_directory
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import scraper
import export
from scrapers import common, dealls, glints


class RetryPolicyTests(unittest.TestCase):
    def test_permanent_client_error_is_not_retried(self):
        response = Mock(status_code=404, headers={})
        session = Mock()
        session.get.return_value = response

        with (
            contextlib.redirect_stderr(io.StringIO()),
            patch.object(common.time, "sleep") as sleep,
        ):
            result = common.http_get(session, "https://example.com/jobs")

        self.assertIsNone(result)
        self.assertEqual(session.get.call_count, 1)
        sleep.assert_not_called()

    def test_final_transient_failure_has_no_terminal_sleep(self):
        response = Mock(status_code=503, headers={})
        session = Mock()
        session.get.return_value = response

        with (
            contextlib.redirect_stderr(io.StringIO()),
            patch.object(common, "retry_delay", return_value=0),
            patch.object(common.time, "sleep") as sleep,
        ):
            result = common.http_get(session, "https://example.com/jobs")

        self.assertIsNone(result)
        self.assertEqual(session.get.call_count, common.MAX_RETRIES)
        self.assertEqual(sleep.call_count, common.MAX_RETRIES - 1)

    def test_http_get_penalizes_pacer_on_429(self):
        rate_limited = Mock(status_code=429, headers={})
        ok = Mock(status_code=200, headers={})
        session = Mock()
        session.get.side_effect = [rate_limited, ok]
        pacer = common.Pacer(1.0)

        with (
            contextlib.redirect_stderr(io.StringIO()),
            patch.object(common, "retry_delay", return_value=0),
            patch.object(common.time, "sleep"),
        ):
            resp = common.http_get(session, "https://example.com/jobs", pacer=pacer)

        self.assertIs(resp, ok)
        self.assertEqual(pacer.current, 2.0)

    def test_http_get_relaxes_pacer_on_success(self):
        ok = Mock(status_code=200, headers={})
        session = Mock()
        session.get.return_value = ok
        pacer = common.Pacer(1.0)
        pacer.penalize()

        with contextlib.redirect_stderr(io.StringIO()):
            common.http_get(session, "https://example.com/jobs", pacer=pacer)

        self.assertEqual(pacer._successes, 1)

    def test_human_delay_rejects_unsafe_values(self):
        for value in (-1, math.nan, math.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                common.human_delay(value)


class PacerTests(unittest.TestCase):
    def test_rejects_unsafe_values(self):
        for value in (-1, math.nan, math.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                common.Pacer(value)

    def test_penalize_doubles_and_caps(self):
        pacer = common.Pacer(3.0)
        for _ in range(10):
            pacer.penalize()
        self.assertEqual(pacer.current, common.Pacer.MAX_PACE)

    def test_penalize_floor_is_base_delay(self):
        pacer = common.Pacer(10.0)
        pacer.current = 2.0
        pacer.penalize()
        self.assertEqual(pacer.current, 10.0)

    def test_relax_needs_consecutive_successes(self):
        pacer = common.Pacer(3.0)
        pacer.current = 12.0
        pacer.relax()
        self.assertEqual(pacer.current, 12.0)
        pacer.relax()
        self.assertEqual(pacer.current, 9.0)

    def test_relax_never_below_base(self):
        pacer = common.Pacer(3.0)
        for _ in range(20):
            pacer.relax()
            pacer.relax()
        self.assertEqual(pacer.current, 3.0)

    def test_wait_sleeps_with_jitter(self):
        pacer = common.Pacer(4.0)
        with patch.object(common.time, "sleep") as sleep:
            pacer.wait()
        slept = sleep.call_args.args[0]
        self.assertGreaterEqual(slept, 4.0 * 0.8)
        self.assertLessEqual(slept, 4.0 * 1.3)

    def test_wait_zero_base_is_noop(self):
        pacer = common.Pacer(0)
        with patch.object(common.time, "sleep") as sleep:
            pacer.wait()
        sleep.assert_not_called()

    def test_jobstreet_penalizes_pacer_on_429(self):
        from scrapers import jobstreet
        rate_limited = Mock(status_code=429, headers={})
        ok = Mock(status_code=200, headers={})
        session = Mock()
        session.get.side_effect = [rate_limited, ok]
        pacer = common.Pacer(1.0)

        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(jobstreet, "retry_delay", return_value=0),
        ):
            resp = jobstreet._get(session, "https://example.com", pacer=pacer)

        self.assertIs(resp, ok)
        self.assertEqual(pacer.current, 2.0)


class ImpersonateTests(unittest.TestCase):
    def test_fingerprint_cache_roundtrip(self):
        with scratch_directory() as tmp:
            cache = Path(tmp) / "fp.json"
            with patch.object(common, "FINGERPRINT_CACHE", cache):
                self.assertEqual(common.load_cached_fingerprint("portal"), "")
                common.save_cached_fingerprint("portal", "fp-a")
                common.save_cached_fingerprint("other", "fp-b")
                self.assertEqual(common.load_cached_fingerprint("portal"), "fp-a")
                self.assertEqual(common.load_cached_fingerprint("other"), "fp-b")

    def test_prefers_cached_fingerprint_over_primary(self):
        with (
            patch.object(common, "load_cached_fingerprint", return_value="fp-c"),
            patch.object(common, "save_cached_fingerprint"),
        ):
            session = common.ImpersonatedSession("portal", "fp-a", ["fp-b", "fp-c"])
        self.assertEqual(session.fingerprint, "fp-c")
        self.assertEqual(session._order, ["fp-c", "fp-a", "fp-b"])

    def test_rotates_to_first_working_fingerprint_on_403(self):
        blocked = Mock(status_code=403, headers={})
        ok = Mock(status_code=200, headers={})
        with (
            patch.object(common, "load_cached_fingerprint", return_value=""),
            patch.object(common, "save_cached_fingerprint") as save,
        ):
            session = common.ImpersonatedSession("portal", "fp-a", ["fp-b", "fp-c"])
            old_session = Mock()
            session._session = old_session
            old_session.get.return_value = blocked
            candidate = Mock()
            candidate.get.return_value = ok
            with (
                contextlib.redirect_stdout(io.StringIO()),
                patch.object(session, "_new", return_value=candidate) as new,
            ):
                resp = session.get("https://example.com", params={"p": 1})

        self.assertIs(resp, ok)
        self.assertEqual(session.fingerprint, "fp-b")
        self.assertIs(session._session, candidate)
        new.assert_called_once_with("fp-b")
        save.assert_called_once_with("portal", "fp-b")
        old_session.close.assert_called_once()

    def test_returns_blocked_response_when_all_candidates_fail(self):
        blocked = Mock(status_code=403, headers={})
        with (
            patch.object(common, "load_cached_fingerprint", return_value=""),
            patch.object(common, "save_cached_fingerprint") as save,
        ):
            session = common.ImpersonatedSession("portal", "fp-a", ["fp-b"])
            session._session = Mock()
            session._session.get.return_value = blocked
            candidate = Mock()
            candidate.get.return_value = blocked
            with (
                contextlib.redirect_stdout(io.StringIO()),
                patch.object(session, "_new", return_value=candidate),
            ):
                resp = session.get("https://example.com")

        self.assertIs(resp, blocked)
        self.assertEqual(session.fingerprint, "fp-a")
        save.assert_not_called()
        candidate.close.assert_called_once()

    def test_skips_candidate_whose_session_fails_to_build(self):
        blocked = Mock(status_code=403, headers={})
        ok = Mock(status_code=200, headers={})
        with (
            patch.object(common, "load_cached_fingerprint", return_value=""),
            patch.object(common, "save_cached_fingerprint") as save,
        ):
            session = common.ImpersonatedSession("portal", "fp-a", ["fp-b", "fp-c"])
            session._session = Mock()
            session._session.get.return_value = blocked
            candidate = Mock()
            candidate.get.return_value = ok

            def fake_new(fp):
                if fp == "fp-b":
                    raise RuntimeError("fingerprint tidak dikenal")
                return candidate

            with (
                contextlib.redirect_stdout(io.StringIO()),
                patch.object(session, "_new", side_effect=fake_new),
            ):
                resp = session.get("https://example.com")

        self.assertIs(resp, ok)
        self.assertEqual(session.fingerprint, "fp-c")
        save.assert_called_once_with("portal", "fp-c")


class ExportSafetyTests(unittest.TestCase):
    def test_spreadsheet_values_neutralize_formulas_and_preserve_zero(self):
        self.assertEqual(export._spreadsheet_value("=cmd()"), "'=cmd()")
        self.assertEqual(export._spreadsheet_value("@SUM(A1:A2)"), "'@SUM(A1:A2)")
        self.assertEqual(export._spreadsheet_value(0), "0")


class PortalOptimizationTests(unittest.TestCase):
    def test_dealls_stops_at_reported_total_without_final_delay(self):
        response = Mock(status_code=200, headers={})
        response.json.return_value = {
            "data": {
                "totalDocs": 1,
                "docs": [{"id": "job-1", "role": "Analyst"}],
            }
        }
        session = Mock()
        session.get.return_value = response

        with (
            patch.object(dealls, "make_session", return_value=session),
            patch.object(dealls, "Pacer") as pacer_cls,
        ):
            jobs = dealls.scrape("analyst", pages=3)

        self.assertEqual(len(jobs), 1)
        self.assertEqual(session.get.call_count, 1)
        pacer_cls.return_value.wait.assert_not_called()

    def test_glints_warms_up_once_for_device_cookie(self):
        # Tanpa cookie deviceid API hanya mengembalikan beberapa lowongan.
        response = Mock(status_code=200, headers={})
        response.json.return_value = {
            "data": {"searchJobsV3": {"jobsInPage": []}}
        }
        session = Mock()
        session.post.return_value = response

        with patch.object(glints, "make_session", return_value=session):
            jobs = glints.scrape("analyst", pages=1)

        self.assertEqual(jobs, [])
        session.get.assert_called_once()
        self.assertEqual(session.get.call_args.args[0], glints.WARMUP_URL)
        self.assertEqual(session.post.call_count, 1)


class OrchestratorTests(unittest.TestCase):
    @staticmethod
    def _args(sources: str, workers: int = 3) -> argparse.Namespace:
        return argparse.Namespace(
            keywords="analyst",
            location="Indonesia",
            sources=sources,
            pages=1,
            details=False,
            delay=3.0,
            format="json",
            output="",
            posted_within="week",
            work_type="remote",
            quiet=True,
            workers=workers,
            table_limit=0,
        )

    def test_portals_run_concurrently_but_merge_in_selected_order(self):
        barrier = threading.Barrier(3)

        def fake_source(name, pause):
            def scrape(**kwargs):
                barrier.wait(timeout=2)
                time.sleep(pause)
                return [{
                    "source": name,
                    "job_id": name,
                    "title": f"{name} role",
                    "company": "Company",
                    "location": "Indonesia",
                    "url": f"https://example.com/{name}",
                }]
            return scrape

        funcs = {
            "first": fake_source("first", 0.03),
            "second": fake_source("second", 0.02),
            "third": fake_source("third", 0.01),
        }
        saved_jobs = []

        def fake_save(jobs, *args, **kwargs):
            saved_jobs.extend(jobs)
            return Path("result.json")

        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(scraper, "SCRAPE_FUNCS", funcs),
            patch.object(scraper, "SOURCE_LABELS", {name: name for name in funcs}),
            patch.object(scraper, "save", side_effect=fake_save),
            patch.object(scraper, "print_table"),
        ):
            status = scraper.run(self._args("first,second,third"))

        self.assertEqual(status, 0)
        self.assertEqual([job["source"] for job in saved_jobs],
                         ["first", "second", "third"])

    def test_duplicate_source_is_only_called_once(self):
        source = Mock(return_value=[{
            "source": "one",
            "job_id": "1",
            "title": "Role",
            "company": "Company",
            "location": "Indonesia",
            "url": "https://example.com/1",
        }])

        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(scraper, "SCRAPE_FUNCS", {"one": source}),
            patch.object(scraper, "SOURCE_LABELS", {"one": "one"}),
            patch.object(scraper, "save", return_value=Path("result.json")),
            patch.object(scraper, "print_table"),
        ):
            status = scraper.run(self._args("one,one"))

        self.assertEqual(status, 0)
        source.assert_called_once()

    def test_linkedin_filters_are_forwarded_without_double_mapping(self):
        source = Mock(return_value=[])
        args = self._args("linkedin", workers=1)

        with patch.dict(scraper.SCRAPE_FUNCS, {"linkedin": source}):
            scraper.scrape_source("linkedin", args)

        self.assertEqual(source.call_args.kwargs["posted_within"], "week")
        self.assertEqual(source.call_args.kwargs["work_type"], "remote")


class OutputLocationTests(unittest.TestCase):
    def test_save_without_directory_goes_to_date_folder(self):
        from datetime import datetime
        with scratch_directory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                out = export.save([{"source": "t", "title": "R"}], "json", "cek_folder")
                out_abs = out.resolve()
            finally:
                os.chdir(cwd)
            self.assertEqual(out.parent.name, datetime.now().strftime("%Y-%m-%d"))
            self.assertTrue(out_abs.exists())

    def test_save_with_explicit_directory_is_respected(self):
        with scratch_directory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                out = export.save([{"source": "t", "title": "R"}], "json", "khusus/cek")
                out_abs = out.resolve()
            finally:
                os.chdir(cwd)
            self.assertEqual(out.parent.name, "khusus")
            self.assertTrue(out_abs.exists())


if __name__ == "__main__":
    unittest.main()
