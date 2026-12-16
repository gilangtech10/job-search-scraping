"""Regresi untuk dedup, filter lokasi, status detail, Glints, markup portal, dan CV."""
import unittest
from threading import Event
from unittest.mock import Mock, patch

import scraper
from cv_match import compare
from scrapers import common, glints, indeed, linkedin, loker
from scrapers.enrichment import detail_state, eligible, enrich
from scrapers.location import filter_jobs, matches


def response(text="", data=None, status=200):
    result = Mock(text=text, status_code=status, headers={})
    result.json.return_value = data
    return result


def args(location="Indonesia"):
    return scraper.build_parser().parse_args(["-l", location, "-p", "1", "-d", "0"])


class DedupeTests(unittest.TestCase):
    def job(self, source, jid, **kw):
        base = dict(title="Software Engineer", company="Acme", location="Jakarta")
        return common.new_job(source, job_id=jid, **{**base, **kw})

    def test_same_portal_distinct_ids_are_kept(self):
        jobs = [self.job("linkedin", "1"), self.job("linkedin", "2"), self.job("linkedin", "1")]
        self.assertEqual([j["job_id"] for j in scraper.merge_unique([("linkedin", jobs)])], ["1", "2"])

    def test_cross_portal_requires_complete_signature(self):
        merged = scraper.merge_unique([
            ("linkedin", [self.job("linkedin", "1"), self.job("linkedin", "2", company="", location="")]),
            ("glints", [self.job("glints", "g1"), self.job("glints", "g2", company="", location="")]),
        ])
        # Iklan lengkap yang sama disatukan; iklan tanpa perusahaan/lokasi tidak.
        self.assertEqual([j["job_id"] for j in merged], ["1", "2", "g2"])

    def test_cross_portal_conflicting_salary_is_kept(self):
        merged = scraper.merge_unique([
            ("linkedin", [self.job("linkedin", "1", salary_min=5_000_000)]),
            ("glints", [self.job("glints", "g1", salary_min=9_000_000)]),
        ])
        self.assertEqual(len(merged), 2)

    def test_cli_keeps_same_title_different_ids(self):
        jobs = [self.job("loker", "1", url="https://www.loker.id/a.html"),
                self.job("loker", "2", url="https://www.loker.id/b.html")]
        with patch.dict(scraper.SCRAPE_FUNCS, {"loker": lambda **kw: jobs}), \
                patch.object(scraper, "save") as save, patch.object(scraper, "print_table"):
            scraper.run(scraper.build_parser().parse_args(["-s", "loker", "-q", "--workers", "1"]))
        self.assertEqual(len(save.call_args.args[0]), 2)


class LocationTests(unittest.TestCase):
    def test_matcher_aliases_and_regions(self):
        for query, place, expected in [
            ("Jakarta Selatan", "South Jakarta, Jakarta, Indonesia", True),
            ("Jakarta", "Daerah Khusus Ibukota Jakarta", True),
            ("Jawa Barat", "Bandung, Indonesia", True),
            ("Yogyakarta", "Sleman, DI Yogyakarta", True),
            ("Bandung", "Surabaya, Jawa Timur", False),
            ("Medan", "Jakarta Barat", False),
            ("Indonesia", "Surabaya", True),
        ]:
            self.assertEqual(matches({"location": place}, query), expected, (query, place))

    def test_remote_and_unknown_location_are_kept(self):
        jobs = [{"location": "Surabaya"}, {"location": ""},
                {"location": "Surabaya", "work_arrangement": "Remote"}, {"location": "Kota Bandung"}]
        kept, dropped = filter_jobs(jobs, "Bandung")
        self.assertEqual(dropped, 1)
        self.assertNotIn({"location": "Surabaya"}, kept)

    def test_scrape_source_filters_portals_without_server_location(self):
        jobs = lambda **kw: [common.new_job("loker", job_id="1", location="Bandung"),
                             common.new_job("loker", job_id="2", location="Surabaya")]
        audit = Mock()
        with patch.dict(scraper.SCRAPE_FUNCS, {"loker": jobs, "linkedin": jobs}):
            kept, _, error = scraper.scrape_source("loker", args("Bandung"), audit=audit)
            self.assertEqual([j["job_id"] for j in kept], ["1"])
            self.assertFalse(error)
            self.assertIn("Filter lokasi", audit.call_args.args[1])
            # LinkedIn sudah menyaring di server: jangan disaring ulang.
            self.assertEqual(len(scraper.scrape_source("linkedin", args("Bandung"))[0]), 2)
            # Opsi CLI untuk menonaktifkan.
            raw = scraper.build_parser().parse_args(["-l", "Bandung", "--no-location-filter"])
            self.assertEqual(len(scraper.scrape_source("loker", raw)[0]), 2)


class DetailStatusTests(unittest.TestCase):
    def run_enrich(self, extra):
        job = common.new_job("linkedin", job_id="7", description="teaser")
        callback = Mock()
        with patch.object(linkedin, "_fetch_detail", return_value=extra), \
                patch("scrapers.enrichment.make_session"):
            enrich([job], Event(), Mock(), callback, delay=0)
        return callback.call_args.args

    def test_fields_without_description_are_not_complete(self):
        updated, problem = self.run_enrich({"skills": "SQL", "salary": "IDR 1"})
        self.assertEqual(updated["_detail"], "Gagal")
        self.assertIn("Deskripsi", problem)
        self.assertEqual(updated["skills"], "SQL")          # data parsial tetap disimpan
        self.assertEqual(updated["description"], "teaser")  # ringkasan tidak dihapus
        self.assertTrue(eligible(updated))

    def test_blank_description_is_not_complete(self):
        updated, problem = self.run_enrich({"description": "   \n "})
        self.assertEqual(updated["_detail"], "Gagal")
        self.assertTrue(problem)

    def test_description_completes(self):
        updated, problem = self.run_enrich({"description": "Deskripsi lengkap"})
        self.assertEqual((updated["_detail"], problem), ("Diambil", ""))

    def test_inline_benefits_only_is_not_available(self):
        self.assertEqual(detail_state({"source": "kalibrr", "benefits": "BPJS"}), "Tidak tersedia")
        self.assertEqual(detail_state({"source": "kalibrr", "qualifications": "S1"}), "Tersedia")


class GlintsPagingTests(unittest.TestCase):
    def setUp(self):
        glints._paging_denied = False
        self.addCleanup(setattr, glints, "_paging_denied", False)

    @staticmethod
    def page(start, count):
        items = [{"id": f"job-{i}", "title": f"Job {i}"} for i in range(start, start + count)]
        return response(data={"data": {"searchJobsV3": {"jobsInPage": items}}})

    def test_requests_next_page_when_allowed(self):
        session = Mock()
        session.post.side_effect = [self.page(0, 50), self.page(50, 50)]
        with patch.object(glints, "_job_session", return_value=session):
            jobs = glints.scrape("analyst", pages=3, delay=0)
        self.assertEqual(len(jobs), 90)
        pages = [c.kwargs["json"]["variables"]["data"]["page"] for c in session.post.call_args_list]
        self.assertEqual(pages, [1, 2])

    def test_denied_next_page_is_a_notice_not_a_failure(self):
        denied = response(status=403, data={"errors": [{"extensions": {"code": "NO_PERMISSION"}}]})
        session = Mock()
        session.post.side_effect = [self.page(0, 50), denied, self.page(0, 50)]
        audit = Mock()
        with patch.object(glints, "_job_session", return_value=session), \
                common.portal_context(None, audit) as issues:
            jobs = glints.scrape("analyst", pages=3, delay=0)
            self.assertEqual(len(jobs), 50)
            self.assertEqual(issues, [])
            self.assertTrue(any("50 lowongan" in c.args[1] for c in audit.call_args_list))
            # Pencarian berikutnya tidak mengirim permintaan yang pasti ditolak.
            self.assertEqual(len(glints.scrape("analyst", pages=3, delay=0)), 50)
        self.assertEqual(session.post.call_count, 3)

    def test_location_includes_city_and_province(self):
        item = {"location": {"formattedName": "Tanah Abang", "parent": None, "parents": [
            {"name": "Indonesia", "level": 1}, {"name": "DKI Jakarta", "level": 2},
            {"name": "Jakarta Pusat", "level": 3}]}}
        self.assertEqual(glints._location(item), "Tanah Abang, Jakarta Pusat, DKI Jakarta")
        self.assertTrue(matches({"location": glints._location(item)}, "Jakarta"))

    def test_repeated_page_stops(self):
        session = Mock()
        session.post.side_effect = [self.page(0, 50), self.page(0, 50)]
        with patch.object(glints, "_job_session", return_value=session):
            self.assertEqual(len(glints.scrape("analyst", pages=5, delay=0)), 50)


class MarkupChangeTests(unittest.TestCase):
    def test_linkedin_unrecognized_html_is_reported(self):
        html = "<html><body><div class='new-card'><span>Data Analyst</span></div></body></html>"
        with patch.object(linkedin, "http_get", return_value=response(html)):
            jobs, _, error = scraper.scrape_source("linkedin", args())
        self.assertEqual(jobs, [])
        self.assertIn("struktur halaman", error)

    def test_linkedin_empty_body_is_genuine_zero(self):
        with patch.object(linkedin, "http_get", return_value=response("")):
            self.assertEqual(scraper.scrape_source("linkedin", args())[2], "")

    def test_linkedin_fallback_selector(self):
        html = ("<div class='base-card' data-entity-urn='urn:li:jobPosting:42'>"
                "<a href='https://www.linkedin.com/jobs/view/x-42'></a><h3>Analis</h3></div>")
        with patch.object(linkedin, "http_get", return_value=response(html)):
            job, = linkedin.scrape("analis", pages=1, delay=0)
        self.assertEqual((job["job_id"], job["title"]), ("42", "Analis"))

    def test_loker_unrecognized_vs_no_results(self):
        with patch.object(loker, "http_get", return_value=response("<main><p>Menu</p></main>")):
            self.assertIn("struktur halaman", scraper.scrape_source("loker", args())[2])
        with patch.object(loker, "http_get",
                          return_value=response("<main>Tidak ada lowongan yang cocok</main>")):
            self.assertEqual(scraper.scrape_source("loker", args())[2], "")

    def test_cards_present_but_unreadable_is_reported(self):
        html = "<article class='card'><p>Tanpa judul dan tautan</p></article>"
        with patch.object(loker, "http_get", return_value=response(html)):
            self.assertIn("tidak terbaca", scraper.scrape_source("loker", args())[2])

    def test_loker_pagination_uses_path(self):
        card = ("<article class='card'><a href='/it/{0}.html'></a><h3>Job {0}</h3></article>")
        pages = [response(card.format(1)), response(card.format(2)), response(card.format(2))]
        with patch.object(loker, "http_get", side_effect=pages) as get:
            jobs = loker.scrape("admin", pages=3, delay=0)
        urls = [c.args[1] for c in get.call_args_list]
        self.assertEqual(urls, [loker.SEARCH_URL, loker.SEARCH_URL + "/page/2", loker.SEARCH_URL + "/page/3"])
        self.assertTrue(all(c.kwargs["params"] == {"q": "admin"} for c in get.call_args_list))
        self.assertEqual(len(jobs), 2)  # halaman 3 hanya mengulang: berhenti tanpa duplikat

    def test_indeed_fallback_selector(self):
        html = "<ul><li><h2 class='jobTitle'><a data-jk='abc'>QA Engineer</a></h2></li></ul>"
        with patch.object(indeed, "_session"), \
                patch.object(indeed, "_get", return_value=response(html)):
            job, = indeed.scrape("qa", pages=1, delay=0)
        self.assertEqual((job["job_id"], job["title"]), ("abc", "QA Engineer"))


class CvSynonymTests(unittest.TestCase):
    def test_synonyms_and_related_skills(self):
        score, found, missing = compare(
            {"skills": "JavaScript, JS, SQL, Bahasa Inggris, Kubernetes, Golang"},
            "TypeScript, PostgreSQL, fluent English, k8s")
        self.assertEqual(score, 80)  # JS dihitung sekali bersama JavaScript
        self.assertIn("JavaScript (lewat TypeScript)", found)
        self.assertIn("SQL (lewat PostgreSQL)", found)
        self.assertIn("Kubernetes", found)
        self.assertEqual(missing, ["Golang"])

    def test_general_skill_does_not_imply_specific(self):
        self.assertEqual(compare({"skills": "PostgreSQL"}, "SQL")[0], 0)
        self.assertEqual(compare({"skills": "Java"}, "JavaScript")[0], 0)

    def test_vocabulary_scan_uses_aliases(self):
        score, found, _ = compare({"description": "Menguasai ReactJS dan NodeJS"}, "React, Node.js")
        self.assertEqual((score, sorted(found)), (100, ["Node.js", "React"]))


if __name__ == "__main__":
    unittest.main()
