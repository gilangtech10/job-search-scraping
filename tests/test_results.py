from threading import Event
import unittest
from unittest.mock import patch, Mock

from scrapers import common, linkedin, dealls, kalibrr
from scrapers.enrichment import target, enrich, eligible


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
